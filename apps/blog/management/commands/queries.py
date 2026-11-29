"""Run numbered ORM examples while measuring their evaluated SQL."""

from datetime import timedelta
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connection
from django.db.models import Count, Model, QuerySet
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.auths.models import User
from apps.blog.models import Post
from apps.blog.queries import QUERIES

PREVIEW_ROWS = 5
SAMPLE_DAYS = 30
MUTATING_QUERIES = frozenset(range(40, 45))
# Dynamic values are resolved once before measuring the numbered query.
SAMPLE_ARGUMENTS: dict[int, dict[str, Any]] = {
    4: {"slug": "sample-post"},
    7: {"page": 1},
    8: {"word": "the"},
    9: {"domain": "example.com"},
    11: {"slugs": ["python", "django"]},
    13: {"days": SAMPLE_DAYS},
    15: {"email": "sample@example.com"},
    16: {"tag_slug": "python"},
    17: {"category_slug": "python"},
    21: {"first_slug": "python", "second_slug": "django"},
    22: {"text": "the"},
    34: {"min_posts": 1},
    37: {"text": "a"},
    40: {"name": "Django ORM"},
    41: {"days": SAMPLE_DAYS},
    42: {"category_slug": "python", "tag_slug": "python"},
    43: {"source_slug": "django", "target_slug": "python"},
}


def sample_arguments() -> dict[int, dict[str, Any]]:
    """Choose reproducible samples and real data for parameterized examples."""
    samples = {number: values.copy() for number, values in SAMPLE_ARGUMENTS.items()}
    post = (
        Post.objects.filter(status=Post.Status.PUBLISHED)
        .select_related("author", "category")
        .first()
    )
    now = timezone.now()
    created = timezone.localtime(post.created_at) if post else now
    samples[12] = {"year": created.year, "month": created.month}
    samples[14] = {
        "start": (now - timedelta(days=SAMPLE_DAYS)).date(),
        "end": now.date(),
    }
    if post:
        samples[4] = {"slug": post.slug}
        samples[8] = {"word": post.title.split()[0]}
        samples[22] = {"text": post.title.split()[0]}
        samples[15] = {"email": post.author.email}
        if post.category:
            samples[17] = {"category_slug": post.category.slug}
    author = User.objects.filter(posts__isnull=False).order_by("email").first()
    if author:
        samples[37] = {"text": author.get_full_name()}
    tagged = (
        Post.objects.annotate(tag_total=Count("tags")).filter(tag_total__gte=2).first()
    )
    if tagged:
        slugs = list(tagged.tags.values_list("slug", flat=True)[:2])
        samples[16] = {"tag_slug": slugs[0]}
        samples[21] = {"first_slug": slugs[0], "second_slug": slugs[1]}
    return samples


def format_row(row: Any, annotations: tuple[str, ...]) -> str:
    """Show only already-loaded model values, including query annotations."""
    if isinstance(row, Model):
        values = {name: getattr(row, name) for name in annotations}
        return f"{row} {values}" if values else str(row)
    return str(row)


class Command(BaseCommand):
    help = "Run the 50 ORM exercises (data-changing queries require --number)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--number", type=int, help="Run a single query, 1–50")
        parser.add_argument("--sql", action="store_true", help="Show executed SQL")

    def handle(self, *args: Any, **options: Any) -> None:
        number = options["number"]
        if number is not None and number not in QUERIES:
            raise CommandError("Query number must be between 1 and 50.")
        numbers = (
            [number]
            if number is not None
            else [n for n in QUERIES if n not in MUTATING_QUERIES]
        )
        samples = sample_arguments()
        for index in numbers:
            function = QUERIES[index]
            annotations: tuple[str, ...] = ()
            with CaptureQueriesContext(connection) as captured:
                result = function(**samples.get(index, {}))
                if isinstance(result, QuerySet):
                    annotations = tuple(result.query.annotations)
                    result = list(result)
                if isinstance(result, list):
                    preview = [
                        format_row(row, annotations) for row in result[:PREVIEW_ROWS]
                    ]
                    total = len(result)
                else:
                    preview = [format_row(result, annotations)]
                    total = None
            count = len(captured)
            self.stdout.write(
                self.style.SUCCESS(
                    f"#{index} {function.__name__} — {count} SQL "
                    f"{'query' if count == 1 else 'queries'}"
                )
            )
            if options["sql"]:
                for query in captured.captured_queries:
                    self.stdout.write(query["sql"])
            for line in preview:
                self.stdout.write(f"  {line}")
            if total is not None:
                self.stdout.write(f"  ({total} rows)")
