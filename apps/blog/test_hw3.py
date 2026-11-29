"""Check ORM results, query budgets, dates and command side effects."""

from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.db.models import Model, QuerySet
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.auths.models import User
from apps.blog import queries as q
from apps.blog.management.commands.queries import sample_arguments
from apps.blog.models import Category, Comment, Post, Tag


class QueryTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.now = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        cls.john = User.objects.create_user(
            email="john@example.com", first_name="John", last_name="Smith"
        )
        cls.jane = User.objects.create_user(
            email="jane@example.com",
            first_name="Jane",
            last_name="Stone",
            is_active=False,
        )
        cls.staff = User.objects.create_user(
            email="staff@example.com",
            first_name="Staff",
            last_name="Writer",
            is_staff=True,
        )
        cls.silent = User.objects.create_user(
            email="silent@example.com", first_name="Silent", last_name="User"
        )
        cls.python = Category.objects.create(name="Python", slug="python")
        cls.django = Category.objects.create(name="Django", slug="django")
        cls.empty = Category.objects.create(name="Empty", slug="empty")
        cls.py = Tag.objects.create(name="Python", slug="python")
        cls.dj = Tag.objects.create(name="Django", slug="django")
        cls.rest = Tag.objects.create(name="REST", slug="rest")
        cls.posts = []
        specs = [
            (cls.john, cls.python, Post.Status.PUBLISHED, 60),
            (cls.john, None, Post.Status.PUBLISHED, 1),
            (cls.john, cls.django, Post.Status.DRAFT, 2),
            (cls.jane, cls.django, Post.Status.PUBLISHED, 30),
            (cls.staff, cls.python, Post.Status.DRAFT, 90),
            (cls.staff, cls.python, Post.Status.PUBLISHED, 3),
            (cls.jane, None, Post.Status.DRAFT, 4),
        ]
        for index, (author, category, status, age) in enumerate(specs):
            post = Post.objects.create(
                author=author,
                category=category,
                status=status,
                title=f"Django story {index}",
                slug=f"post-{index}",
                body="Python tutorial",
            )
            post.created_at = cls.now - timedelta(days=age)
            post.updated_at = post.created_at + (
                timedelta(days=2) if index == 0 else timedelta()
            )
            cls.posts.append(post)
        Post.objects.bulk_update(cls.posts, ("created_at", "updated_at"))
        cls.posts[0].tags.set([cls.py, cls.dj])
        cls.posts[2].tags.set([cls.rest])
        cls.posts[3].tags.set([cls.py])
        comments = [
            Comment(post=cls.posts[0], author=cls.jane, body=f"Reply {i}")
            for i in range(8)
        ]
        comments += [
            Comment(post=cls.posts[0], author=cls.john, body="Own reply"),
            Comment(post=cls.posts[0], author=cls.staff, body="Newest staff reply"),
        ]
        comments += [
            Comment(post=cls.posts[3], author=cls.jane, body="Own comment")
            for _ in range(3)
        ]
        Comment.objects.bulk_create(comments)
        for index, comment in enumerate(comments):
            comment.created_at = cls.now - timedelta(hours=20 - index)
        Comment.objects.bulk_update(comments, ("created_at",))

    def ids(self, rows: QuerySet[Model]) -> list[int]:
        return [row.pk for row in rows]

    def test_every_read_query_meets_its_budget(self) -> None:
        samples = sample_arguments()
        for number, function in q.QUERIES.items():
            if number in range(40, 45):
                continue
            with (
                self.subTest(number=number),
                CaptureQueriesContext(connection) as captured,
            ):
                result = function(**samples.get(number, {}))
                if isinstance(result, QuerySet):
                    list(result)
            if number in (46, 47):
                self.assertLessEqual(len(captured), 2)
            else:
                self.assertEqual(len(captured), 1)

    def test_basic_filters_sorting_and_paging(self) -> None:
        p = self.posts
        self.assertEqual(
            list(q.categories_by_name().values_list("name", flat=True)),
            ["Django", "Empty", "Python"],
        )
        self.assertEqual(self.ids(q.published_posts()), [p[i].pk for i in (1, 5, 3, 0)])
        self.assertEqual(
            self.ids(q.newest_published_posts()), self.ids(q.published_posts())
        )
        self.assertEqual(q.post_by_slug(p[0].slug).pk, p[0].pk)
        self.assertIsNone(q.post_by_slug("missing"))
        self.assertEqual(q.active_users_count(), 2)
        self.assertTrue(q.has_drafts())
        self.assertEqual(len(q.published_posts_page(1)), 4)
        self.assertEqual(len(q.published_posts_page(2)), 0)
        self.assertEqual(q.posts_with_word_in_title("DJANGO").count(), 7)
        self.assertEqual(q.users_with_email_domain("EXAMPLE.COM").count(), 4)
        self.assertEqual(q.users_with_email_domain("ample.com").count(), 0)
        self.assertEqual(set(self.ids(q.posts_without_category())), {p[1].pk, p[6].pk})
        self.assertEqual(q.categories_by_slugs(["python"]).get(), self.python)
        self.assertEqual(q.posts_last_days(5).count(), 4)
        day = p[1].created_at.date()
        self.assertEqual(q.posts_between(day, day).get().pk, p[1].pk)
        self.assertIn(p[1].pk, self.ids(q.posts_in_month(day.year, day.month)))

    def test_relationships_q_and_f_expressions(self) -> None:
        p = self.posts
        self.assertEqual(
            set(self.ids(q.author_published_posts("JOHN@EXAMPLE.COM"))),
            {p[0].pk, p[1].pk},
        )
        self.assertEqual(set(self.ids(q.posts_with_tag("python"))), {p[0].pk, p[3].pk})
        self.assertEqual(q.comments_in_category("python").count(), 10)
        self.assertEqual(q.users_with_published_posts().count(), 3)
        self.assertEqual(q.posts_without_tags().count(), 4)
        self.assertEqual(q.users_without_comments().get(), self.silent)
        self.assertEqual(q.posts_with_both_tags("python", "django").get().pk, p[0].pk)
        self.assertEqual(q.search_posts("TUTORIAL").count(), 7)
        self.assertEqual(
            set(self.ids(q.published_posts_missing_info())), {p[1].pk, p[5].pk}
        )
        self.assertEqual(q.edited_posts().get().pk, p[0].pk)
        self.assertEqual(q.comments_by_post_author().count(), 4)
        self.assertFalse(q.comments_before_post().exists())

    def test_projections_aggregations_and_annotations(self) -> None:
        self.assertEqual(
            q.published_authors_emails(),
            ["jane@example.com", "john@example.com", "staff@example.com"],
        )
        overview = q.published_posts_overview()
        self.assertEqual(set(overview[0]), {"title", "author_email", "category_name"})
        self.assertEqual(overview[0]["category_name"], q.UNCATEGORIZED)
        stats = q.posts_stats()
        self.assertEqual(
            (stats["total"], stats["published"], stats["drafts"]), (7, 4, 3)
        )
        self.assertEqual(stats["first_post_at"], self.posts[4].created_at)
        self.assertEqual(stats["last_post_at"], self.posts[1].created_at)
        self.assertEqual(q.average_comments_per_post(), 3.25)
        categories = list(q.categories_with_post_count())
        self.assertEqual(
            [(c.name, c.post_count) for c in categories],
            [("Python", 3), ("Django", 2), ("Empty", 0)],
        )
        self.assertEqual(
            {c.name: c.published_count for c in q.categories_with_published_count()},
            {"Python": 2, "Django": 1, "Empty": 0},
        )
        self.assertEqual(q.top_authors()[0].pk, self.john.pk)
        self.assertEqual(q.popular_tags(2).get().pk, self.py.pk)
        self.assertEqual(
            q.posts_per_status(),
            [
                {"status": Post.Status.DRAFT, "count": 3},
                {"status": Post.Status.PUBLISHED, "count": 4},
            ],
        )
        john = q.users_activity().get(pk=self.john.pk)
        self.assertEqual((john.post_count, john.comment_count), (3, 1))
        self.assertEqual(
            q.search_users_by_full_name("john smi").get().full_name, "John Smith"
        )
        months = q.published_posts_per_month()
        self.assertEqual(sum(row["count"] for row in months), 4)
        self.assertEqual(
            [row["month"] for row in months], sorted(row["month"] for row in months)
        )
        popularity = {p.pk: p.popularity for p in q.posts_with_popularity()}
        self.assertEqual(
            [popularity[self.posts[i].pk] for i in (0, 3, 1)],
            [q.HOT, q.NORMAL, q.QUIET],
        )

    def test_changing_queries_are_idempotent_and_atomic(self) -> None:
        tag, created = q.get_or_create_tag("Django ORM")
        self.assertTrue(created)
        self.assertEqual(q.get_or_create_tag("django orm"), (tag, False))
        with self.assertNumQueries(1):
            self.assertEqual(q.publish_old_drafts(30), 1)
        self.posts[4].refresh_from_db()
        self.assertEqual(self.posts[4].status, Post.Status.PUBLISHED)
        self.assertGreater(self.posts[4].updated_at, self.posts[4].created_at)
        self.assertEqual(q.tag_category_posts("python", "python"), 3)
        self.assertEqual(q.tag_category_posts("python", "python"), 3)
        self.assertEqual(self.py.posts.filter(category=self.python).count(), 3)
        with self.assertRaises(ValueError):
            q.merge_categories("python", "python")
        with self.assertRaises(Category.DoesNotExist):
            q.merge_categories("python", "missing")
        self.assertEqual(Post.objects.filter(category=self.python).count(), 3)
        self.assertEqual(q.merge_categories("django", "python"), 2)
        self.assertFalse(Category.objects.filter(slug="django").exists())
        self.assertEqual(Post.objects.filter(category=self.python).count(), 5)
        self.assertEqual(q.delete_inactive_users_comments(), 11)
        self.assertEqual(q.delete_inactive_users_comments(), 0)
        self.assertEqual(Comment.objects.count(), 2)

    def test_feeds_and_subqueries(self) -> None:
        self.assertEqual(
            q.published_feed()[0],
            f"{self.posts[1].title} | john@example.com | Uncategorized",
        )
        self.assertIn(
            f"{self.posts[0].title}: Django, Python", q.newest_posts_with_tags()
        )
        grouped = q.categories_with_published_posts()
        self.assertEqual(grouped["Empty"], [])
        self.assertEqual(grouped["Python"], [self.posts[5].title, self.posts[0].title])
        annotated = {p.pk: p.last_comment for p in q.posts_with_last_comment()}
        self.assertEqual(annotated[self.posts[0].pk], "Newest staff reply")
        self.assertIsNone(annotated[self.posts[1].pk])
        self.assertEqual(q.posts_with_staff_comments().get().pk, self.posts[0].pk)
        self.assertEqual(q.users_with_draft_as_latest_post().get().pk, self.jane.pk)

    def test_command_preview_sql_annotations_and_mutation_opt_in(self) -> None:
        output = StringIO()
        call_command("queries", stdout=output)
        text = output.getvalue()
        self.assertEqual(text.count(" SQL quer"), 45)
        self.assertNotIn("#40 ", text)
        self.assertEqual(Post.objects.filter(status=Post.Status.DRAFT).count(), 3)
        output = StringIO()
        call_command("queries", number=31, sql=True, stdout=output)
        self.assertIn("1 SQL query", output.getvalue())
        self.assertIn("SELECT", output.getvalue())
        self.assertIn("post_count", output.getvalue())
        self.assertIn("(3 rows)", output.getvalue())
        call_command("queries", number=41, stdout=StringIO())
        self.assertEqual(Post.objects.filter(status=Post.Status.DRAFT).count(), 2)
        with self.assertRaises(CommandError):
            call_command("queries", number=51, stdout=StringIO())

    def test_empty_database_results_and_budgets(self) -> None:
        Post.objects.all().delete()
        Category.objects.all().delete()
        Tag.objects.all().delete()
        User.objects.all().delete()
        self.assertEqual(q.average_comments_per_post(), 0.0)
        self.assertEqual(q.posts_stats()["total"], 0)
        call_command("queries", stdout=StringIO())
        with self.assertNumQueries(1):
            self.assertEqual(q.published_feed(), [])
        self.assertEqual(q.categories_with_published_posts(), {})


class SeedDateTests(TestCase):
    def test_realistic_dates_repeat_runs_and_existing_posts(self) -> None:
        before = timezone.now()
        call_command("seed", stdout=StringIO())
        now = timezone.now()
        posts = list(Post.objects.all())
        self.assertTrue(
            all(
                before - timedelta(days=365) <= p.created_at <= p.updated_at <= now
                for p in posts
            )
        )
        self.assertGreater(len({p.created_at.month for p in posts}), 1)
        edited = q.edited_posts().count()
        self.assertGreater(edited, 10)
        self.assertLess(edited, 50)
        self.assertTrue(any(p.created_at == p.updated_at for p in posts))
        self.assertFalse(q.comments_before_post().exists())
        call_command("seed", users=0, posts=0, comments=10, stdout=StringIO())
        self.assertFalse(q.comments_before_post().exists())
        self.assertEqual(Comment.objects.count(), 510)


class QueryLimitTests(TestCase):
    def test_feed_preview_and_page_limits_on_larger_dataset(self) -> None:
        call_command("seed", users=2, posts=100, comments=0, stdout=StringIO())
        self.assertEqual(len(q.newest_published_posts()), 5)
        first = list(q.published_posts_page(1))
        second = list(q.published_posts_page(2))
        self.assertEqual(len(first), 10)
        self.assertEqual(len(second), 10)
        self.assertFalse({p.pk for p in first} & {p.pk for p in second})
        self.assertEqual(first + second, list(q.published_posts()[:20]))
        with self.assertNumQueries(1):
            self.assertEqual(len(q.published_feed()), 50)
        with self.assertNumQueries(2):
            self.assertEqual(len(q.newest_posts_with_tags()), 20)
        output = StringIO()
        call_command("queries", number=2, stdout=output)
        rows = output.getvalue().splitlines()
        self.assertEqual(len(rows), 7)  # Header, five previews, total.
        self.assertIn("(70 rows)", rows[-1])
