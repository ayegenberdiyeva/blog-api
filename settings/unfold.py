"""Blog Studio branding and navigation (imported by shared settings)."""

from django.urls import reverse, reverse_lazy

PRIMARY_COLORS = {
    "50": "#f0fdfa",
    "100": "#ccfbf1",
    "200": "#99f6e4",
    "300": "#5eead4",
    "400": "#2dd4bf",
    "500": "#14b8a6",
    "600": "#0d9488",
    "700": "#0f766e",
    "800": "#115e59",
    "900": "#134e4a",
    "950": "#042f2e",
}

UNFOLD = {
    "SITE_TITLE": "Blog Studio",
    "SITE_HEADER": "Blog Studio",
    "SITE_SUBHEADER": "Stories, people & ideas",
    "SITE_SYMBOL": "edit_square",
    "COLORS": {"primary": PRIMARY_COLORS},
    "ENVIRONMENT": "apps.blog.callbacks.environment",
    "DASHBOARD_CALLBACK": "apps.blog.callbacks.dashboard",
    "SITE_DROPDOWN": [
        {
            "title": "GitHub repository",
            "icon": "code",
            "link": "https://github.com/ayegenberdiyeva/blog-api",
        },
        {
            "title": "Unfold documentation",
            "icon": "menu_book",
            "link": "https://unfoldadmin.com/docs/",
        },
    ],
    "COMMAND": {"search_models": True},
    "SIDEBAR": {
        "show_search": True,
        "navigation": [
            {
                "title": "Overview",
                "items": [
                    {
                        "title": "Dashboard",
                        "icon": "dashboard",
                        "link": reverse_lazy("admin:index"),
                    },
                ],
            },
            {
                "title": "Content",
                "separator": True,
                "items": [
                    {
                        "title": "Posts",
                        "icon": "article",
                        "link": reverse_lazy("admin:blog_post_changelist"),
                        "badge": "apps.blog.callbacks.drafts_badge",
                    },
                    {
                        "title": "Comments",
                        "icon": "chat",
                        "link": reverse_lazy("admin:blog_comment_changelist"),
                    },
                    {
                        "title": "Categories",
                        "icon": "folder",
                        "link": reverse_lazy("admin:blog_category_changelist"),
                    },
                    {
                        "title": "Tags",
                        "icon": "sell",
                        "link": reverse_lazy("admin:blog_tag_changelist"),
                    },
                ],
            },
            {
                "title": "Users & Access",
                "separator": True,
                "items": [
                    {
                        "title": "Users",
                        "icon": "people",
                        "link": reverse_lazy("admin:auths_user_changelist"),
                        "permission": "apps.blog.callbacks.superuser_only",
                    },
                    {
                        "title": "Groups",
                        "icon": "shield",
                        "link": reverse_lazy("admin:auth_group_changelist"),
                        "permission": "apps.blog.callbacks.superuser_only",
                    },
                ],
            },
        ],
    },
    "TABS": [
        {
            "models": ["blog.post"],
            "items": [
                {"title": "All", "link": reverse_lazy("admin:blog_post_changelist")},
                {
                    "title": "Published",
                    "link": lambda request: (
                        f"{reverse('admin:blog_post_changelist')}?status__exact=published"
                    ),
                },
                {
                    "title": "Drafts",
                    "link": lambda request: (
                        f"{reverse('admin:blog_post_changelist')}?status__exact=draft"
                    ),
                },
            ],
        }
    ],
}
