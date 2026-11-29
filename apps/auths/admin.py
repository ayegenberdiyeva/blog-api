"""Email-based user administration, styled with Unfold."""

from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import BooleanRadioFilter
from unfold.decorators import action, display
from unfold.forms import AdminPasswordChangeForm

from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group
from django.db.models import Count, QuerySet
from django.http import HttpRequest

from apps.auths.forms import AdminUserChangeForm, AdminUserCreationForm
from apps.auths.models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin, ModelAdmin):
    form = AdminUserChangeForm
    add_form = AdminUserCreationForm
    change_password_form = AdminPasswordChangeForm
    ordering = ("email",)
    list_display = ("heading", "active_label", "staff_label", "post_count")
    list_filter = (("is_active", BooleanRadioFilter), ("is_staff", BooleanRadioFilter))
    list_filter_submit = True
    search_fields = ("email", "first_name", "last_name")
    readonly_fields = ("last_login",)
    fieldsets = (
        (
            "Personal info",
            {
                "classes": ("tab",),
                "fields": ("email", "password", "first_name", "last_name"),
            },
        ),
        (
            "Permissions",
            {
                "classes": ("tab",),
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        ("Important dates", {"classes": ("tab",), "fields": ("last_login",)}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "first_name",
                    "last_name",
                    "password1",
                    "password2",
                ),
            },
        ),
    )
    actions = ("activate", "deactivate")

    def get_queryset(self, request: HttpRequest) -> QuerySet[User]:
        return super().get_queryset(request).annotate(total_posts=Count("posts"))

    @display(description="User", header=True, ordering="email")
    def heading(self, obj: User) -> tuple[str, str, str]:
        return (
            obj.get_full_name(),
            obj.email,
            f"{obj.first_name[:1]}{obj.last_name[:1]}".upper(),
        )

    @display(
        description="Active",
        label={True: "success", False: "danger"},
        ordering="is_active",
    )
    def active_label(self, obj: User) -> tuple[bool, str]:
        return obj.is_active, "Active" if obj.is_active else "Inactive"

    @display(
        description="Staff", label={True: "info", False: "warning"}, ordering="is_staff"
    )
    def staff_label(self, obj: User) -> tuple[bool, str]:
        return obj.is_staff, "Staff" if obj.is_staff else "Member"

    @display(description="Posts", ordering="total_posts")
    def post_count(self, obj: User) -> int:
        return obj.total_posts

    @action(description="Activate selected users", permissions=["change"])
    def activate(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        count = queryset.update(is_active=True)
        self.message_user(request, f"Activated {count} users.")

    @action(description="Deactivate selected users", permissions=["change"])
    def deactivate(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        count = queryset.update(is_active=False)
        self.message_user(request, f"Deactivated {count} users.")


admin.site.unregister(Group)


@admin.register(Group)
class CustomGroupAdmin(GroupAdmin, ModelAdmin):
    pass
