"""Lazy navigation links and database-aggregated dashboard data."""

import json
from typing import Any

from django.db.models import Count, Q
from django.http import HttpRequest
from django.urls import reverse

from apps.auths.models import User
from apps.blog.models import Category, Comment, Post
from settings.conf import BLOG_ENV_ID

TOP_AUTHORS = 5
PERCENT = 100


def environment(request: HttpRequest) -> tuple[str, str]:
    return ("Production", "danger") if BLOG_ENV_ID == "prod" else ("Local", "warning")


def drafts_badge(request: HttpRequest) -> str:
    return str(Post.objects.filter(status=Post.Status.DRAFT).count())


def superuser_only(request: HttpRequest) -> bool:
    return request.user.is_superuser


def published_link(request: HttpRequest) -> str:
    return f"{reverse('admin:blog_post_changelist')}?status__exact=published"


def drafts_link(request: HttpRequest) -> str:
    return f"{reverse('admin:blog_post_changelist')}?status__exact=draft"


def dashboard(request: HttpRequest, context: dict[str, Any]) -> dict[str, Any]:
    counts = Post.objects.aggregate(
        published=Count("pk", filter=Q(status=Post.Status.PUBLISHED)),
        drafts=Count("pk", filter=Q(status=Post.Status.DRAFT)),
    )
    categories = list(Category.objects.annotate(total=Count("posts")))
    authors = User.objects.annotate(total=Count("posts")).order_by("-total", "email")[
        :TOP_AUTHORS
    ]
    total = counts["published"] + counts["drafts"]
    context.update(
        cards=[
            {"title": title, "value": value}
            for title, value in (
                ("Total users", User.objects.count()),
                ("Published posts", counts["published"]),
                ("Drafts", counts["drafts"]),
                ("Comments", Comment.objects.count()),
            )
        ],
        category_chart=json.dumps(
            {
                "labels": [c.name for c in categories],
                "datasets": [
                    {
                        "label": "Posts",
                        "data": [c.total for c in categories],
                        "backgroundColor": "#0d9488",
                        "borderRadius": 6,
                    }
                ],
            }
        ),
        authors_table={
            "headers": ["Author", "Email", "Posts"],
            "rows": [[u.get_full_name(), u.email, u.total] for u in authors],
        },
        publication_progress=[
            {
                "title": label,
                "value": round(counts[key] / total * PERCENT, 1) if total else 0,
                "description": f"{counts[key]} of {total} posts",
            }
            for label, key in (("Published", "published"), ("Drafts", "drafts"))
        ],
    )
    return context
