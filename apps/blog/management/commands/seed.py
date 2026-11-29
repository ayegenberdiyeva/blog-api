"""Generate repeatable, relational demo data without per-row inserts."""

import random
from datetime import timedelta
from time import perf_counter
from typing import Any

from faker import Faker

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.auths.models import User
from apps.blog.models import Category, Comment, Post, Tag

HISTORY_DAYS = 365
EDITED_SHARE = 0.30
MIN_EDIT_DAYS = 1
MAX_EDIT_DAYS = 30

DEFAULT_USERS = 20
DEFAULT_POSTS = 100
DEFAULT_COMMENTS = 500
SEED_PASSWORD = "Demo!Blog2026-Seed"
PUBLISHED_SHARE = 0.7
UNCATEGORIZED_SHARE = 0.1
INACTIVE_SHARE = 0.15
STAFF_SHARE = 0.1
MAX_TAGS = 5
BODY_PARAGRAPHS = 3
MIN_SENTENCES = 1
MAX_SENTENCES = 3
FIRST_SUFFIX = 2
CATEGORIES = (
    "Python",
    "Django",
    "DevOps",
    "Databases",
    "Web",
    "Testing",
    "Security",
    "Career",
)
TAGS = (
    "Python",
    "Django",
    "REST",
    "API",
    "PostgreSQL",
    "SQLite",
    "Docker",
    "Git",
    "Linux",
    "JavaScript",
    "HTML",
    "CSS",
    "Testing",
    "CI/CD",
    "Deployment",
    "Performance",
    "Authentication",
    "Tutorial",
    "Beginner",
    "Architecture",
)


def unique_value(base: str, used: set[str], separator: str = "-") -> str:
    candidate = base
    suffix = FIRST_SUFFIX
    while candidate in used:
        candidate = f"{base}{separator}{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


class Command(BaseCommand):
    help = "Fill the database with fake data."

    def add_arguments(self, parser: CommandParser) -> None:
        for name, default in (
            ("users", DEFAULT_USERS),
            ("posts", DEFAULT_POSTS),
            ("comments", DEFAULT_COMMENTS),
        ):
            parser.add_argument(
                f"--{name}",
                type=int,
                default=default,
                help=f"Number of {name} to create",
            )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing data except superusers before seeding",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        started = perf_counter()
        for name in ("users", "posts", "comments"):
            if options[name] < 0:
                raise CommandError(f"--{name} must not be negative.")
        if options["clear"]:
            Comment.objects.all().delete()
            Post.objects.all().delete()
            Tag.objects.all().delete()
            Category.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()
        fake = Faker()
        emails = set(User.objects.values_list("email", flat=True))
        used_local = {email.split("@")[0] for email in emails}
        password = make_password(SEED_PASSWORD)
        users = []
        for index in range(options["users"]):
            first, last = fake.first_name(), fake.last_name()
            local = unique_value(slugify(f"{first}.{last}") or "user", used_local)
            users.append(
                User(
                    email=f"{local}@example.com",
                    first_name=first,
                    last_name=last,
                    password=password,
                    is_active=index >= round(options["users"] * INACTIVE_SHARE),
                    is_staff=index < round(options["users"] * STAFF_SHARE),
                )
            )
        User.objects.bulk_create(users)
        authors = list(User.objects.all())
        if (options["posts"] or options["comments"]) and not authors:
            raise CommandError("Posts and comments require at least one user.")
        counts = {"Users": len(users)}
        for model, names in ((Category, CATEGORIES), (Tag, TAGS)):
            existing = set(model.objects.values_list("slug", flat=True))
            existing_names = set(model.objects.values_list("name", flat=True))
            objects = [
                model(name=name, slug=slugify(name))
                for name in names
                if slugify(name) not in existing and name not in existing_names
            ]
            model.objects.bulk_create(objects)
            counts[model._meta.verbose_name_plural.title()] = len(objects)
        categories, tags = list(Category.objects.all()), list(Tag.objects.all())
        slugs = set(Post.objects.values_list("slug", flat=True))
        posts = []
        published_count = round(options["posts"] * PUBLISHED_SHARE)
        for index in range(options["posts"]):
            title = fake.sentence()
            posts.append(
                Post(
                    author=random.choice(authors),
                    title=title,
                    slug=unique_value(slugify(title) or "post", slugs),
                    body="\n\n".join(fake.paragraphs(nb=BODY_PARAGRAPHS)),
                    status=Post.Status.PUBLISHED
                    if index < published_count
                    else Post.Status.DRAFT,
                    category=None
                    if random.random() < UNCATEGORIZED_SHARE
                    else random.choice(categories),
                )
            )
        published = list(Post.objects.filter(status=Post.Status.PUBLISHED))
        Post.objects.bulk_create(posts)
        now = timezone.now()
        for post in posts:
            post.created_at = now - timedelta(
                seconds=random.uniform(0, timedelta(days=HISTORY_DAYS).total_seconds())
            )
            post.updated_at = post.created_at
            if random.random() < EDITED_SHARE:
                post.updated_at = min(
                    now,
                    post.created_at
                    + timedelta(days=random.randint(MIN_EDIT_DAYS, MAX_EDIT_DAYS)),
                )
        Post.objects.bulk_update(posts, ("created_at", "updated_at"))
        published.extend(post for post in posts if post.status == Post.Status.PUBLISHED)
        for post in posts:
            post.tags.set(
                random.sample(tags, random.randint(0, min(MAX_TAGS, len(tags))))
            )
        if options["comments"] and not published:
            raise CommandError("Comments require at least one published post.")
        comments = [
            Comment(
                post=random.choice(published),
                author=random.choice(authors),
                body=" ".join(
                    fake.sentences(nb=random.randint(MIN_SENTENCES, MAX_SENTENCES))
                ),
            )
            for _ in range(options["comments"])
        ]
        Comment.objects.bulk_create(comments)
        for comment in comments:
            elapsed = (now - comment.post.created_at).total_seconds()
            comment.created_at = comment.post.created_at + timedelta(
                seconds=random.uniform(0, elapsed)
            )
        Comment.objects.bulk_update(comments, ("created_at",))
        counts.update(Posts=len(posts), Comments=options["comments"])
        for label, count in counts.items():
            self.stdout.write(f"{label + ':':<12} {count:>5} created")
        self.stdout.write(
            self.style.SUCCESS(f"Done in {perf_counter() - started:.2f} seconds")
        )
