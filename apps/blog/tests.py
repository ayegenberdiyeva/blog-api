from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.auths.models import User
from apps.blog.models import Category, Comment, Post, Tag

TEST_PASSWORD = "Lake!Forest91-Glacier"


def make_user(email: str, **extra: Any) -> User:
    return User.objects.create_user(
        email=email,
        password=TEST_PASSWORD,
        first_name="Test",
        last_name="Author",
        **extra,
    )


class BlogModelTests(TestCase):
    def setUp(self) -> None:
        self.author = make_user("author@example.com")
        self.category = Category.objects.create(name="Django", slug="django")
        self.post = Post.objects.create(
            author=self.author,
            title="First post",
            slug="first-post",
            body="Hello",
            category=self.category,
        )

    def test_optional_category_tags_defaults_and_timestamps(self) -> None:
        post = Post.objects.create(
            author=self.author, title="Optional", slug="optional", body="Body"
        )
        post.full_clean()
        self.assertIsNone(post.category)
        self.assertFalse(post.tags.exists())
        self.assertEqual(post.status, Post.Status.DRAFT)
        first = Tag.objects.create(name="Python", slug="python")
        second = Tag.objects.create(name="Web", slug="web")
        post.tags.add(first, second)
        self.assertEqual(post.tags.count(), 2)
        created, updated = post.created_at, post.updated_at
        post.body = "Updated"
        post.save()
        post.refresh_from_db()
        self.assertEqual(post.created_at, created)
        self.assertGreater(post.updated_at, updated)

    def test_category_deletion_sets_null_and_tag_deletion_keeps_post(self) -> None:
        tag = Tag.objects.create(name="Tag", slug="tag")
        self.post.tags.add(tag)
        self.category.delete()
        tag.delete()
        self.post.refresh_from_db()
        self.assertIsNone(self.post.category)
        self.assertFalse(self.post.tags.exists())

    def test_post_deletion_cascades_to_comments(self) -> None:
        comment = Comment.objects.create(
            post=self.post, author=self.author, body="Reply"
        )
        self.post.delete()
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.author.pk).exists())

    def test_user_deletion_cascades_to_posts_and_comments(self) -> None:
        other = make_user("other@example.com")
        other_post = Post.objects.create(
            author=other, title="Other", slug="other", body="B"
        )
        Comment.objects.create(post=other_post, author=self.author, body="Reply")
        Comment.objects.create(post=self.post, author=other, body="Reply")
        self.author.delete()
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())
        self.assertFalse(Comment.objects.exists())
        self.assertTrue(Post.objects.filter(pk=other_post.pk).exists())

    def test_unique_fields_and_status_constraint(self) -> None:
        with self.assertRaises(IntegrityError), transaction.atomic():
            Category.objects.create(name="Django", slug="different")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Category.objects.create(name="Different", slug="django")
        tag = Tag.objects.create(name="Python", slug="python")
        for values in (
            {"name": tag.name, "slug": "other"},
            {"name": "Other", "slug": tag.slug},
        ):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Tag.objects.create(**values)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Post.objects.create(
                author=self.author, title="Duplicate", slug=self.post.slug, body="Body"
            )
        self.post.status = "unknown"
        with self.assertRaises(ValidationError):
            self.post.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.post.save()
