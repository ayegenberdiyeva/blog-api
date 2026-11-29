"""Editorial administration with searchable relations and bounded query counts."""

from typing import Any

from unfold.admin import ModelAdmin, TabularInline
from unfold.contrib.filters.admin import (
    AutocompleteSelectFilter,
    ChoicesDropdownFilter,
    MultipleRelatedDropdownFilter,
    RangeDateTimeFilter,
    RelatedDropdownFilter,
)
from unfold.contrib.forms.widgets import WysiwygWidget
from unfold.decorators import action, display
from unfold.sections import TableSection

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db import models
from django.db.models import Count, Prefetch, QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.text import Truncator

from apps.blog.models import Category, Comment, Post, Tag

COMMENT_PREVIEW_LENGTH = 80
INLINE_PAGE_SIZE = 10


class CategoryPostsSection(TableSection):
    verbose_name = "Posts"
    related_name = "posts"
    fields = ("title", "status", "created_at")


class PostCommentsSection(TableSection):
    verbose_name = "Comments"
    related_name = "comments"
    fields = ("author", "body", "created_at")


class TaxonomyAdmin(ModelAdmin):
    list_display = ("name", "slug", "post_count")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return super().get_queryset(request).annotate(total_posts=Count("posts"))

    @display(description="Posts", ordering="total_posts")
    def post_count(self, obj: Category | Tag) -> int:
        return obj.total_posts


@admin.register(Category)
class CategoryAdmin(TaxonomyAdmin):
    list_sections = (CategoryPostsSection,)

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return super().get_queryset(request).prefetch_related("posts")


@admin.register(Tag)
class TagAdmin(TaxonomyAdmin):
    pass


class CommentInline(TabularInline):
    model = Comment
    tab = True
    per_page = INLINE_PAGE_SIZE
    extra = 0
    autocomplete_fields = ("author",)
    readonly_fields = ("created_at",)
    fields = ("author", "body", "created_at")


@admin.register(Post)
class PostAdmin(ModelAdmin):
    list_display = (
        "heading",
        "status_label",
        "category",
        "tag_dropdown",
        "comment_count",
        "created_at",
    )
    list_select_related = ("author", "category")
    list_sections = (PostCommentsSection,)
    list_filter = (
        ("status", ChoicesDropdownFilter),
        ("category", RelatedDropdownFilter),
        ("tags", MultipleRelatedDropdownFilter),
        ("author", AutocompleteSelectFilter),
        ("created_at", RangeDateTimeFilter),
    )
    list_filter_submit = True
    search_fields = ("title", "body", "author__email")
    prepopulated_fields = {"slug": ("title",)}
    autocomplete_fields = ("author", "category", "tags")
    readonly_fields = ("created_at", "updated_at")
    formfield_overrides = {models.TextField: {"widget": WysiwygWidget}}
    warn_unsaved_form = True
    inlines = (CommentInline,)
    fieldsets = (
        ("Content", {"classes": ("tab",), "fields": ("title", "slug", "body")}),
        (
            "Classification",
            {"classes": ("tab",), "fields": ("category", "tags", "status")},
        ),
        (
            "Meta",
            {"classes": ("tab",), "fields": ("author", "created_at", "updated_at")},
        ),
    )
    actions = ("publish_selected", "move_to_drafts")
    actions_row = ("toggle_publication",)
    actions_list = ("publish_all_drafts",)
    actions_detail = ("open_comments",)
    actions_submit_line = ("save_and_publish",)

    def get_queryset(self, request: HttpRequest) -> QuerySet[Post]:
        return (
            super()
            .get_queryset(request)
            .select_related("author", "category")
            .annotate(total_comments=Count("comments", distinct=True))
            .prefetch_related(
                "tags",
                Prefetch("comments", queryset=Comment.objects.select_related("author")),
            )
        )

    @display(description="Post", header=True, ordering="title")
    def heading(self, obj: Post) -> tuple[str, str]:
        return obj.title, obj.author.get_full_name() or obj.author.email

    @display(
        description="Status",
        ordering="status",
        label={"published": "success", "draft": "warning"},
    )
    def status_label(self, obj: Post) -> tuple[str, str]:
        return obj.status, obj.get_status_display()

    @display(description="Tags", dropdown=True)
    def tag_dropdown(self, obj: Post) -> dict[str, Any]:
        tags = list(obj.tags.all())
        return {
            "title": f"{len(tags)} tags",
            "items": [
                {
                    "title": tag.name,
                    "link": reverse("admin:blog_tag_change", args=[tag.pk]),
                }
                for tag in tags
            ],
        }

    @display(description="Comments", ordering="total_comments")
    def comment_count(self, obj: Post) -> int:
        return obj.total_comments

    @action(description="Publish selected", permissions=["change"])
    def publish_selected(self, request: HttpRequest, queryset: QuerySet[Post]) -> None:
        count = queryset.update(status=Post.Status.PUBLISHED)
        self.message_user(request, f"Published {count} posts.")

    @action(description="Move to drafts", permissions=["change"])
    def move_to_drafts(self, request: HttpRequest, queryset: QuerySet[Post]) -> None:
        count = queryset.update(status=Post.Status.DRAFT)
        self.message_user(request, f"Moved {count} posts to drafts.")

    @action(description="Publish / unpublish", permissions=["change"])
    def toggle_publication(
        self, request: HttpRequest, object_id: str
    ) -> HttpResponseRedirect:
        post = get_object_or_404(self.get_queryset(request), pk=object_id)
        if not self.has_change_permission(request, post):
            raise PermissionDenied
        if request.method == "POST":
            post.status = (
                Post.Status.DRAFT
                if post.status == Post.Status.PUBLISHED
                else Post.Status.PUBLISHED
            )
            post.save(update_fields=("status", "updated_at"))
            self.message_user(
                request, f"Post is now {post.get_status_display().lower()}."
            )
            return redirect("admin:blog_post_changelist")
        return self.confirm_action(request, "Publish / unpublish this post?")

    @action(description="Publish all drafts", permissions=["change"])
    def publish_all_drafts(self, request: HttpRequest) -> HttpResponseRedirect:
        if not self.has_change_permission(request):
            raise PermissionDenied
        if request.method == "POST":
            self.publish_selected(
                request, self.get_queryset(request).filter(status=Post.Status.DRAFT)
            )
            return redirect("admin:blog_post_changelist")
        return self.confirm_action(request, "Publish all drafts?")

    def confirm_action(self, request: HttpRequest, title: str) -> Any:
        from django.template.response import TemplateResponse

        return TemplateResponse(
            request,
            "admin/confirm_action.html",
            {
                **self.admin_site.each_context(request),
                "title": title,
                "opts": self.model._meta,
            },
        )

    @action(description="Open this post’s comments", permissions=["view"])
    def open_comments(
        self, request: HttpRequest, object_id: str
    ) -> HttpResponseRedirect:
        return redirect(
            f"{reverse('admin:blog_comment_changelist')}?post__id__exact={object_id}"
        )

    @action(description="Save & publish", permissions=["change"])
    def save_and_publish(self, request: HttpRequest, obj: Post) -> None:
        obj.status = Post.Status.PUBLISHED
        obj.save(update_fields=("status", "updated_at"))
        self.message_user(request, "Post saved and published.")


@admin.register(Comment)
class CommentAdmin(ModelAdmin):
    list_display = ("post", "author", "body_preview", "created_at")
    list_filter = (
        ("post", AutocompleteSelectFilter),
        ("author", AutocompleteSelectFilter),
        ("created_at", RangeDateTimeFilter),
    )
    list_filter_submit = True
    list_select_related = ("post", "author")
    search_fields = ("body", "author__email", "post__title")
    autocomplete_fields = ("post", "author")
    readonly_fields = ("created_at",)

    def get_queryset(self, request: HttpRequest) -> QuerySet[Comment]:
        return super().get_queryset(request).select_related("post", "author")

    @display(description="Body")
    def body_preview(self, obj: Comment) -> str:
        return Truncator(obj.body).chars(COMMENT_PREVIEW_LENGTH)
