from unittest.mock import patch

from rest_framework import status
from rest_framework.test import APITestCase

from django.core.cache import cache
from django.test import override_settings

from apps.auths.models import User
from apps.blog.models import Category, Post

TEST_PASSWORD = "River!Mountain82-Alpine"

TEST_CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}


@override_settings(CACHES=TEST_CACHES)
class Homework4APITests(APITestCase):
    def setUp(self) -> None:
        cache.clear()

        self.author = User.objects.create_user(
            email="author@example.com",
            password=TEST_PASSWORD,
            first_name="First",
            last_name="Author",
        )
        self.other = User.objects.create_user(
            email="other@example.com",
            password=TEST_PASSWORD,
            first_name="Other",
            last_name="User",
        )
        self.category = Category.objects.create(
            name="Django",
            slug="django",
        )
        self.post = Post.objects.create(
            author=self.author,
            title="Published",
            slug="published",
            body="Body",
            status=Post.Status.PUBLISHED,
            category=self.category,
        )
        self.draft = Post.objects.create(
            author=self.author,
            title="Private",
            slug="private",
            body="Draft body",
        )

    def test_login_headers_and_case_insensitive_email(self) -> None:
        response = self.client.post(
            "/api/auths/v1/users/login",
            {
                "email": "AUTHOR@EXAMPLE.COM",
                "password": TEST_PASSWORD,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertIn("X-Access-Token", response)
        self.assertIn("X-Refresh-Token", response)
        self.assertNotIn("access", response.data)
        self.assertNotIn("password", response.data)

    def test_public_list_is_nested_and_excludes_drafts(self) -> None:
        response = self.client.get("/api/blog/v1/posts")

        self.assertEqual(response.data["count"], 1)
        post = response.data["results"][0]
        self.assertEqual(post["author"]["id"], self.author.pk)
        self.assertEqual(post["category"]["slug"], "django")
        self.assertEqual(post["comments_count"], 0)

    def test_draft_privacy_and_update_permission(self) -> None:
        self.client.force_authenticate(self.other)

        response = self.client.get(f"/api/blog/v1/posts/{self.draft.pk}")
        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        response = self.client.patch(
            f"/api/blog/v1/posts/{self.post.pk}",
            {"title": "Hijacked"},
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_comment_queues_email_with_id(self) -> None:
        self.client.force_authenticate(self.other)

        with patch("apps.blog.views.send_new_comment_email.delay") as delay:
            response = self.client.post(
                f"/api/blog/v1/posts/{self.post.pk}/comments",
                {"body": "Great post!"},
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        delay.assert_called_once_with(response.data["id"])

    def test_own_comment_does_not_queue_email(self) -> None:
        self.client.force_authenticate(self.author)

        with patch("apps.blog.views.send_new_comment_email.delay") as delay:
            self.client.post(
                f"/api/blog/v1/posts/{self.post.pk}/comments",
                {"body": "My own comment"},
            )

        delay.assert_not_called()

    def test_categories_are_cached(self) -> None:
        with self.assertNumQueries(1):
            self.client.get("/api/blog/v1/categories")

        with self.assertNumQueries(0):
            self.client.get("/api/blog/v1/categories")

    def test_profile_patch_ignores_email_and_requires_authentication(self) -> None:
        url = "/api/auths/v1/users/me"
        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.force_authenticate(self.author)
        response = self.client.patch(
            url, {"first_name": "Updated", "email": "ignore@example.com"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["first_name"], "Updated")
        self.assertEqual(response.data["email"], self.author.email)

    def test_create_slug_collision_update_and_author_spoofing(self) -> None:
        self.client.force_authenticate(self.other)
        payload = {
            "title": "Same title",
            "body": "Body",
            "author": self.author.pk,
            "slug": "ignored",
        }
        first = self.client.post("/api/blog/v1/posts", payload)
        second = self.client.post("/api/blog/v1/posts", payload)
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first.data["author"]["id"], self.other.pk)
        self.assertEqual(first.data["slug"], "same-title")
        self.assertEqual(second.data["slug"], "same-title-2")
        url = f"/api/blog/v1/posts/{first.data['id']}"
        response = self.client.patch(url, {"title": "Changed"})
        self.assertEqual(response.data["slug"], "same-title")
        self.assertEqual(
            self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT
        )

    def test_staff_can_only_delete_published_posts_of_others(self) -> None:
        self.other.is_staff = True
        self.other.save()
        self.client.force_authenticate(self.other)
        public = f"/api/blog/v1/posts/{self.post.pk}"
        draft = f"/api/blog/v1/posts/{self.draft.pk}"
        self.assertEqual(
            self.client.patch(public, {"title": "No"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(draft).status_code, status.HTTP_404_NOT_FOUND
        )
        self.assertEqual(
            self.client.delete(public).status_code, status.HTTP_204_NO_CONTENT
        )

    def test_comments_only_on_published_posts_and_validate_body(self) -> None:
        url = f"/api/blog/v1/posts/{self.draft.pk}/comments"
        self.client.force_authenticate(self.author)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.post(url, {"body": "No"}).status_code, status.HTTP_404_NOT_FOUND
        )
        public = f"/api/blog/v1/posts/{self.post.pk}/comments"
        self.assertEqual(
            self.client.post(public, {"body": " "}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.client.force_authenticate(None)
        self.assertEqual(
            self.client.post(public, {"body": "No"}).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_invalid_ids_data_and_missing_category(self) -> None:
        for pk in ("abc", "99999999999999999999999", "0", "999999"):
            self.assertEqual(
                self.client.get(f"/api/blog/v1/posts/{pk}").status_code,
                status.HTTP_404_NOT_FOUND,
            )
        self.assertEqual(
            self.client.get("/api/blog/v1/posts?category=missing").data["count"], 0
        )
        self.client.force_authenticate(self.author)
        for invalid in (
            {"title": ""},
            {"status": "bad"},
            {"category": 999999},
            {"tags": [999999]},
        ):
            payload = {"title": "Valid", "body": "Body", **invalid}
            self.assertEqual(
                self.client.post(
                    "/api/blog/v1/posts", payload, format="json"
                ).status_code,
                status.HTTP_400_BAD_REQUEST,
            )

    def test_cache_reloads_queryset_after_expiration(self) -> None:
        self.client.get("/api/blog/v1/categories")
        Category.objects.create(name="New", slug="new")
        self.assertEqual(len(self.client.get("/api/blog/v1/categories").data), 1)
        cache.clear()
        with self.assertNumQueries(1):
            self.assertEqual(len(self.client.get("/api/blog/v1/categories").data), 2)

    def test_post_list_query_count_is_constant(self) -> None:
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        from apps.blog.pagination import PostPagination

        Post.objects.bulk_create(
            [
                Post(
                    author=self.author,
                    title=f"Extra {index}",
                    slug=f"extra-{index}",
                    body="Body",
                    status=Post.Status.PUBLISHED,
                )
                for index in range(12)
            ]
        )
        counts = []
        for page_size in (2, 10):
            with patch.object(PostPagination, "page_size", page_size):
                with CaptureQueriesContext(connection) as captured:
                    response = self.client.get("/api/blog/v1/posts")
                self.assertEqual(len(response.data["results"]), page_size)
                counts.append(len(captured))
        self.assertEqual(counts, [3, 3])

    def test_email_task_recipient_subject_and_self_comment(self) -> None:
        from apps.blog.models import Comment
        from apps.blog.tasks import send_new_comment_email

        comment = Comment.objects.create(
            author=self.other, post=self.post, body="Email text"
        )
        with patch("apps.blog.tasks.send_mail") as send:
            with self.assertNumQueries(1):
                send_new_comment_email.run(comment.pk)
        send.assert_called_once()
        self.assertEqual(send.call_args.kwargs["recipient_list"], [self.author.email])
        self.assertEqual(send.call_args.kwargs["subject"], 'New comment on "Published"')
        self.assertIn(self.other.get_full_name(), send.call_args.kwargs["message"])
        self.assertIn(comment.body, send.call_args.kwargs["message"])
        own = Comment.objects.create(author=self.author, post=self.post, body="Own")
        with patch("apps.blog.tasks.send_mail") as send:
            send_new_comment_email.run(own.pk)
            send_new_comment_email.run(999999)
        send.assert_not_called()
