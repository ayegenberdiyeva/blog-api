"""Homework 2 regression coverage: real command, admin pages and query growth."""

from io import StringIO
from unittest.mock import patch

from django.contrib import admin
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.auths.models import User
from apps.blog.callbacks import dashboard
from apps.blog.management.commands.seed import SEED_PASSWORD
from apps.blog.models import Category, Comment, Post, Tag


class SeedTests(TestCase):
    def seed(self, **options: int | bool) -> str:
        output = StringIO()
        call_command("seed", stdout=output, **options)
        return output.getvalue()

    def test_defaults_and_repeat_run(self) -> None:
        self.assertIn("Done in", self.seed())
        self.assertEqual(User.objects.count(), 20)
        self.assertEqual(Post.objects.count(), 100)
        self.assertEqual(Comment.objects.count(), 500)
        self.assertEqual(Category.objects.count(), 8)
        self.assertEqual(Tag.objects.count(), 20)
        self.assertEqual(Post.objects.filter(status="published").count(), 70)
        self.assertFalse(Comment.objects.exclude(post__status="published").exists())
        self.assertTrue(User.objects.first().check_password(SEED_PASSWORD))
        self.assertTrue(all(post.tags.count() <= 5 for post in Post.objects.all()))
        self.seed()
        self.assertEqual(User.objects.count(), 40)
        self.assertEqual(Post.objects.count(), 200)
        self.assertEqual(Comment.objects.count(), 1000)
        self.assertEqual(Category.objects.count(), 8)
        self.assertEqual(Tag.objects.count(), 20)

    def test_colliding_names_and_titles(self) -> None:
        with (
            patch("faker.Faker.first_name", return_value="Alex", create=True),
            patch("faker.Faker.last_name", return_value="Smith", create=True),
            patch("faker.Faker.sentence", return_value="Same title", create=True),
        ):
            self.seed(users=3, posts=3, comments=0)
            self.seed(users=3, posts=3, comments=0)
        self.assertEqual(User.objects.values("email").distinct().count(), 6)
        self.assertTrue(Post.objects.filter(slug="same-title-2").exists())
        self.assertEqual(Post.objects.values("slug").distinct().count(), 6)

    def test_clear_preserves_superuser(self) -> None:
        root = User.objects.create_superuser(
            email="root@example.com",
            password=SEED_PASSWORD,
            first_name="Root",
            last_name="Admin",
        )
        self.seed(users=2, posts=4, comments=3)
        self.seed(clear=True, users=0, posts=0, comments=0)
        self.assertEqual(list(User.objects.values_list("pk", flat=True)), [root.pk])
        self.assertTrue(User.objects.get(pk=root.pk).check_password(SEED_PASSWORD))
        self.assertFalse(Post.objects.exists())
        self.assertFalse(Comment.objects.exists())

    def test_negative_counts_and_missing_relations_roll_back(self) -> None:
        for name in ("users", "posts", "comments"):
            with (
                self.subTest(name=name),
                self.assertRaisesMessage(CommandError, "negative"),
            ):
                self.seed(**{name: -1})
        with self.assertRaisesMessage(CommandError, "at least one user"):
            self.seed(users=0, posts=1, comments=0)
        with self.assertRaisesMessage(CommandError, "published post"):
            self.seed(users=1, posts=0, comments=1)
        self.assertFalse(User.objects.exists())
        self.assertFalse(Category.objects.exists())

    def test_failed_clear_is_atomic(self) -> None:
        self.seed(users=1, posts=1, comments=0)
        old_id = Post.objects.get().pk
        with self.assertRaises(CommandError):
            self.seed(clear=True, users=0, posts=0, comments=1)
        self.assertTrue(Post.objects.filter(pk=old_id).exists())


class UnfoldAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command("seed", users=10, posts=100, comments=100, stdout=StringIO())
        cls.root = User.objects.create_superuser(
            email="admin@example.com",
            password=SEED_PASSWORD,
            first_name="Admin",
            last_name="User",
        )

    def setUp(self) -> None:
        self.client.force_login(self.root)
        self.request = RequestFactory().get("/admin/")
        self.request.user = self.root

    def test_admin_pages_render(self) -> None:
        post = Post.objects.first()
        urls = [
            reverse("admin:index"),
            reverse("admin:auths_user_add"),
            reverse("admin:auths_user_change", args=[self.root.pk]),
            reverse("admin:auth_user_password_change", args=[self.root.pk]),
            reverse("admin:blog_post_add"),
            reverse("admin:blog_post_change", args=[post.pk]),
        ]
        urls.extend(
            reverse(f"admin:{name}_changelist")
            for name in (
                "blog_post",
                "blog_comment",
                "blog_category",
                "blog_tag",
                "auths_user",
                "auth_group",
            )
        )
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_dashboard_empty_and_populated(self) -> None:
        context = dashboard(self.request, {})
        self.assertEqual(context["cards"][1]["value"], 70)
        Post.objects.all().delete()
        context = dashboard(self.request, {})
        self.assertTrue(
            all(item["value"] == 0 for item in context["publication_progress"])
        )

    def test_post_and_comment_queries_do_not_grow_with_rows(self) -> None:
        for model in (Post, Comment):
            model_admin = admin.site._registry[model]
            counts = []
            for size in (10, 100):
                with CaptureQueriesContext(connection) as queries:
                    for obj in model_admin.get_queryset(self.request)[:size]:
                        str(obj.author)
                        if model is Post:
                            str(obj.category)
                            model_admin.tag_dropdown(obj)
                            model_admin.comment_count(obj)
                            for comment in obj.comments.all():
                                str(comment.author)
                        else:
                            str(obj.post)
                counts.append(len(queries))
            self.assertEqual(counts[0], counts[1])

    def test_bulk_and_submit_actions(self) -> None:
        model_admin = admin.site._registry[Post]
        # Use client requests so message storage and CSRF middleware are present.
        url = reverse("admin:blog_post_changelist")
        post = Post.objects.first()
        response = self.client.post(
            url,
            {
                "action": "move_to_drafts",
                "_selected_action": [post.pk],
            },
        )
        self.assertEqual(response.status_code, 302)
        post.refresh_from_db()
        self.assertEqual(post.status, Post.Status.DRAFT)
        self.assertIn("save_and_publish", model_admin.actions_submit_line)

    def test_publication_endpoints_confirm_then_mutate(self) -> None:
        post = Post.objects.first()
        toggle = reverse("admin:blog_post_toggle_publication", args=[post.pk])
        original = post.status
        self.assertEqual(self.client.get(toggle).status_code, 200)
        post.refresh_from_db()
        self.assertEqual(post.status, original)
        self.assertEqual(self.client.post(toggle).status_code, 302)
        post.refresh_from_db()
        self.assertNotEqual(post.status, original)
        publish_all = reverse("admin:blog_post_publish_all_drafts")
        self.assertEqual(self.client.get(publish_all).status_code, 200)
        self.assertEqual(self.client.post(publish_all).status_code, 302)
        self.assertFalse(Post.objects.filter(status=Post.Status.DRAFT).exists())
        comments = reverse("admin:blog_post_open_comments", args=[post.pk])
        self.assertRedirects(
            self.client.get(comments),
            f"{reverse('admin:blog_comment_changelist')}?post__id__exact={post.pk}",
        )
