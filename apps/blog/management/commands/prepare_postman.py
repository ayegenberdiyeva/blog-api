"""Create fake local-only accounts and content for the Postman collection."""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.auths.models import User
from apps.blog.management.commands.seed import SEED_PASSWORD
from apps.blog.models import Category, Post, Tag

DEMO_POSTS = 12


class Command(BaseCommand):
    help = "Prepare demo fixtures for the Homework 4 Postman collection."

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("Postman fixtures are only allowed with DEBUG=True.")
        for email, staff, active in (
            ("postman-staff@example.com", True, True),
            ("postman-inactive@example.com", False, False),
        ):
            user = User.objects.filter(email=email).first()
            if user is None:
                user = User.objects.create_user(
                    email=email,
                    password=SEED_PASSWORD,
                    first_name="Postman",
                    last_name="Fixture",
                    is_staff=staff,
                    is_active=active,
                )
            elif user.is_superuser:
                raise CommandError("Refusing to modify a superuser fixture address.")
            else:
                user.is_staff, user.is_active = staff, active
                user.set_password(SEED_PASSWORD)
                user.save()
        category, _ = Category.objects.get_or_create(
            slug="postman-checks", defaults={"name": "Postman Checks"}
        )
        Tag.objects.get_or_create(
            slug="postman-checks", defaults={"name": "Postman Checks"}
        )
        author = User.objects.get(email="postman-staff@example.com")
        for index in range(DEMO_POSTS):
            Post.objects.get_or_create(
                slug=f"postman-fixture-{index}",
                defaults={
                    "title": f"Postman fixture {index}",
                    "body": "Local API test fixture.",
                    "author": author,
                    "category": category,
                    "status": Post.Status.PUBLISHED,
                },
            )
        self.stdout.write(
            self.style.SUCCESS(
                "Postman demo fixtures ready; existing user content preserved."
            )
        )
