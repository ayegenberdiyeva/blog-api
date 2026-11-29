"""Fifty ORM exercises; database work stays inside database expressions."""

from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.db.models import (
    Avg,
    Case,
    Count,
    Exists,
    F,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Coalesce, Concat, TruncMonth
from django.utils import timezone
from django.utils.text import slugify

from apps.auths.models import User
from apps.blog.models import Category, Comment, Post, Tag

NEWEST_LIMIT = 5
PAGE_SIZE = 10
TOP_AUTHORS_LIMIT = 5
EDIT_DELAY = timedelta(hours=1)
ROUND_DIGITS = 2
HOT_COMMENTS = 10
NORMAL_COMMENTS = 3
HOT = "hot"
NORMAL = "normal"
QUIET = "quiet"
UNCATEGORIZED = "Uncategorized"
FEED_LIMIT = 50
TAGGED_LIMIT = 20


def categories_by_name() -> QuerySet[Category]:
    """1. Categories alphabetically."""
    return Category.objects.order_by("name")


def published_posts() -> QuerySet[Post]:
    """2. Published posts, newest first."""
    return Post.objects.filter(status=Post.Status.PUBLISHED).order_by(
        "-created_at", "-pk"
    )


def newest_published_posts() -> QuerySet[Post]:
    """3. The five newest published posts."""
    return published_posts()[:NEWEST_LIMIT]


def post_by_slug(slug: str) -> Post | None:
    """4. Find a post without raising for a missing slug."""
    return Post.objects.filter(slug=slug).first()


def active_users_count() -> int:
    """5. Count active non-staff users."""
    return User.objects.filter(is_active=True, is_staff=False).count()


def has_drafts() -> bool:
    """6. Check whether any drafts exist."""
    return Post.objects.filter(status=Post.Status.DRAFT).exists()


def published_posts_page(page: int) -> QuerySet[Post]:
    """7. One one-based page of published posts."""
    if page < 1:
        raise ValueError("page must be at least 1")
    start = (page - 1) * PAGE_SIZE
    return published_posts()[start : start + PAGE_SIZE]


def posts_with_word_in_title(word: str) -> QuerySet[Post]:
    """8. Case-insensitive title search."""
    return Post.objects.filter(title__icontains=word)


def users_with_email_domain(domain: str) -> QuerySet[User]:
    """9. Match the complete email domain, ignoring case."""
    return User.objects.filter(email__iendswith=f"@{domain}")


def posts_without_category() -> QuerySet[Post]:
    """10. Posts with no category."""
    return Post.objects.filter(category__isnull=True)


def categories_by_slugs(slugs: list[str]) -> QuerySet[Category]:
    """11. Match any requested category slug."""
    return Category.objects.filter(slug__in=slugs)


def posts_in_month(year: int, month: int) -> QuerySet[Post]:
    """12. Posts created in a particular calendar month."""
    return Post.objects.filter(created_at__year=year, created_at__month=month)


def posts_last_days(days: int) -> QuerySet[Post]:
    """13. Posts created during the last given number of days."""
    return Post.objects.filter(created_at__gte=timezone.now() - timedelta(days=days))


def posts_between(start: date, end: date) -> QuerySet[Post]:
    """14. Include both boundary dates, including the whole final day."""
    return Post.objects.filter(created_at__date__range=(start, end))


def author_published_posts(email: str) -> QuerySet[Post]:
    """15. Published posts for a case-insensitive author email."""
    return published_posts().filter(author__email__iexact=email)


def posts_with_tag(tag_slug: str) -> QuerySet[Post]:
    """16. Posts bearing a particular tag."""
    return Post.objects.filter(tags__slug=tag_slug)


def comments_in_category(category_slug: str) -> QuerySet[Comment]:
    """17. Comments under posts in a category."""
    return Comment.objects.filter(post__category__slug=category_slug)


def users_with_published_posts() -> QuerySet[User]:
    """18. Each author with published content once."""
    return User.objects.filter(posts__status=Post.Status.PUBLISHED).distinct()


def posts_without_tags() -> QuerySet[Post]:
    """19. Posts with no tag relation."""
    return Post.objects.filter(tags__isnull=True)


def users_without_comments() -> QuerySet[User]:
    """20. Users who never wrote a comment."""
    return User.objects.filter(comments__isnull=True)


def posts_with_both_tags(first_slug: str, second_slug: str) -> QuerySet[Post]:
    """21. Require both tags, using separate joins."""
    return (
        Post.objects.filter(tags__slug=first_slug)
        .filter(tags__slug=second_slug)
        .distinct()
    )


def search_posts(text: str) -> QuerySet[Post]:
    """22. Case-insensitive search in title or body."""
    return Post.objects.filter(Q(title__icontains=text) | Q(body__icontains=text))


def published_posts_missing_info() -> QuerySet[Post]:
    """23. Unique published posts missing category or tags."""
    return (
        published_posts()
        .filter(Q(category__isnull=True) | Q(tags__isnull=True))
        .distinct()
    )


def edited_posts() -> QuerySet[Post]:
    """24. Posts edited more than an hour after creation."""
    return Post.objects.filter(updated_at__gt=F("created_at") + EDIT_DELAY)


def comments_by_post_author() -> QuerySet[Comment]:
    """25. Comments written by the post's own author."""
    return Comment.objects.filter(author=F("post__author"))


def comments_before_post() -> QuerySet[Comment]:
    """26. Comments with impossible pre-publication creation dates."""
    return Comment.objects.filter(created_at__lt=F("post__created_at"))


def published_authors_emails() -> list[str]:
    """27. Unique published authors' emails alphabetically."""
    return list(
        published_posts()
        .order_by("author__email")
        .values_list("author__email", flat=True)
        .distinct()
    )


def published_posts_overview() -> list[dict[str, Any]]:
    """28. Exactly three projected fields, with a null-category fallback."""
    return list(
        published_posts().values(
            "title",
            author_email=F("author__email"),
            category_name=Coalesce("category__name", Value(UNCATEGORIZED)),
        )
    )


def posts_stats() -> dict[str, Any]:
    """29. Counts and creation-date bounds in one aggregate."""
    return Post.objects.aggregate(
        total=Count("pk"),
        published=Count("pk", filter=Q(status=Post.Status.PUBLISHED)),
        drafts=Count("pk", filter=Q(status=Post.Status.DRAFT)),
        first_post_at=Min("created_at"),
        last_post_at=Max("created_at"),
    )


def average_comments_per_post() -> float:
    """30. Average across all published posts, including those with no comments."""
    result = (
        published_posts()
        .annotate(comment_count=Count("comments"))
        .aggregate(average=Avg("comment_count", default=0.0))
    )
    return round(float(result["average"]), ROUND_DIGITS)


def categories_with_post_count() -> QuerySet[Category]:
    """31. Categories by descending total posts, then name."""
    return Category.objects.annotate(post_count=Count("posts")).order_by(
        "-post_count", "name"
    )


def categories_with_published_count() -> QuerySet[Category]:
    """32. Include categories with zero published posts."""
    return Category.objects.annotate(
        published_count=Count("posts", filter=Q(posts__status=Post.Status.PUBLISHED))
    )


def top_authors() -> QuerySet[User]:
    """33. Top five users by published post count."""
    return User.objects.annotate(
        published_count=Count("posts", filter=Q(posts__status=Post.Status.PUBLISHED))
    ).order_by("-published_count", "email")[:TOP_AUTHORS_LIMIT]


def popular_tags(min_posts: int) -> QuerySet[Tag]:
    """34. Tags meeting a minimum usage count."""
    return Tag.objects.annotate(post_count=Count("posts")).filter(
        post_count__gte=min_posts
    )


def posts_per_status() -> list[dict[str, Any]]:
    """35. Group post counts by status."""
    return list(
        Post.objects.values("status").annotate(count=Count("pk")).order_by("status")
    )


def users_activity() -> QuerySet[User]:
    """36. Independent post/comment counts without join multiplication."""
    return User.objects.annotate(
        post_count=Count("posts", distinct=True),
        comment_count=Count("comments", distinct=True),
    )


def search_users_by_full_name(text: str) -> QuerySet[User]:
    """37. Search across the concatenated first and last name."""
    return User.objects.annotate(
        full_name=Concat("first_name", Value(" "), "last_name")
    ).filter(full_name__icontains=text)


def published_posts_per_month() -> list[dict[str, Any]]:
    """38. Published counts by calendar month, oldest first."""
    return list(
        published_posts()
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(count=Count("pk"))
        .order_by("month")
    )


def posts_with_popularity() -> QuerySet[Post]:
    """39. Classify posts using database-side comment thresholds."""
    return Post.objects.annotate(comment_count=Count("comments")).annotate(
        popularity=Case(
            When(comment_count__gte=HOT_COMMENTS, then=Value(HOT)),
            When(comment_count__gte=NORMAL_COMMENTS, then=Value(NORMAL)),
            default=Value(QUIET),
        )
    )


def get_or_create_tag(name: str) -> tuple[Tag, bool]:
    """40. Reuse a unique slug even when capitalization differs."""
    return Tag.objects.get_or_create(slug=slugify(name), defaults={"name": name})


def publish_old_drafts(days: int) -> int:
    """41. Publish old drafts and refresh updated_at in one UPDATE."""
    now = timezone.now()
    return Post.objects.filter(
        status=Post.Status.DRAFT, created_at__lt=now - timedelta(days=days)
    ).update(status=Post.Status.PUBLISHED, updated_at=now)


@transaction.atomic
def tag_category_posts(category_slug: str, tag_slug: str) -> int:
    """42. Add a tag to every category post without duplicating relations."""
    tag = Tag.objects.get(slug=tag_slug)
    posts = Post.objects.filter(category__slug=category_slug)
    count = posts.count()
    tag.posts.add(*posts)
    return count


@transaction.atomic
def merge_categories(source_slug: str, target_slug: str) -> int:
    """43. Move posts before deleting their original category."""
    if source_slug == target_slug:
        raise ValueError("Source and target categories must differ.")
    source = Category.objects.get(slug=source_slug)
    target = Category.objects.get(slug=target_slug)
    count = Post.objects.filter(category=source).update(category=target)
    source.delete()
    return count


def delete_inactive_users_comments() -> int:
    """44. Delete comments by inactive users and report comment rows."""
    _, details = Comment.objects.filter(author__is_active=False).delete()
    return details.get(Comment._meta.label, 0)


def published_feed() -> list[str]:
    """45. Format the newest fifty posts with one joined query."""
    posts = published_posts().select_related("author", "category")[:FEED_LIMIT]
    return [
        f"{p.title} | {p.author.email} | "
        f"{p.category.name if p.category else UNCATEGORIZED}"
        for p in posts
    ]


def newest_posts_with_tags() -> list[str]:
    """46. Format twenty posts using one additional tag query."""
    posts = Post.objects.prefetch_related("tags").order_by("-created_at", "-pk")[
        :TAGGED_LIMIT
    ]
    return [f"{p.title}: {', '.join(t.name for t in p.tags.all())}" for p in posts]


def categories_with_published_posts() -> dict[str, list[str]]:
    """47. Prefetch only published posts, retaining empty categories."""
    categories = Category.objects.prefetch_related(
        Prefetch("posts", queryset=published_posts(), to_attr="published_items")
    )
    return {c.name: [p.title for p in c.published_items] for c in categories}


def posts_with_last_comment() -> QuerySet[Post]:
    """48. Annotate each published post with its newest comment body."""
    comments = Comment.objects.filter(post=OuterRef("pk")).order_by(
        "-created_at", "-pk"
    )
    return published_posts().annotate(
        last_comment=Subquery(comments.values("body")[:1])
    )


def posts_with_staff_comments() -> QuerySet[Post]:
    """49. Find staff-commented posts with a correlated EXISTS."""
    return Post.objects.filter(
        Exists(Comment.objects.filter(post=OuterRef("pk"), author__is_staff=True))
    )


def users_with_draft_as_latest_post() -> QuerySet[User]:
    """50. Inspect each user's newest post before filtering its status."""
    latest = Post.objects.filter(author=OuterRef("pk")).order_by("-created_at", "-pk")
    return User.objects.annotate(
        latest_post_status=Subquery(latest.values("status")[:1])
    ).filter(latest_post_status=Post.Status.DRAFT)


QUERIES = {
    1: categories_by_name,
    2: published_posts,
    3: newest_published_posts,
    4: post_by_slug,
    5: active_users_count,
    6: has_drafts,
    7: published_posts_page,
    8: posts_with_word_in_title,
    9: users_with_email_domain,
    10: posts_without_category,
    11: categories_by_slugs,
    12: posts_in_month,
    13: posts_last_days,
    14: posts_between,
    15: author_published_posts,
    16: posts_with_tag,
    17: comments_in_category,
    18: users_with_published_posts,
    19: posts_without_tags,
    20: users_without_comments,
    21: posts_with_both_tags,
    22: search_posts,
    23: published_posts_missing_info,
    24: edited_posts,
    25: comments_by_post_author,
    26: comments_before_post,
    27: published_authors_emails,
    28: published_posts_overview,
    29: posts_stats,
    30: average_comments_per_post,
    31: categories_with_post_count,
    32: categories_with_published_count,
    33: top_authors,
    34: popular_tags,
    35: posts_per_status,
    36: users_activity,
    37: search_users_by_full_name,
    38: published_posts_per_month,
    39: posts_with_popularity,
    40: get_or_create_tag,
    41: publish_old_drafts,
    42: tag_category_posts,
    43: merge_categories,
    44: delete_inactive_users_comments,
    45: published_feed,
    46: newest_posts_with_tags,
    47: categories_with_published_posts,
    48: posts_with_last_comment,
    49: posts_with_staff_comments,
    50: users_with_draft_as_latest_post,
}
