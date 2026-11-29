# Blog API — Homework 2

Django REST API with email/JWT authentication and a Django Unfold editorial admin.

## Setup

Use Python 3.12 or newer, from this directory:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements/dev.txt
cp settings/.env.example settings/.env
```

Set `BLOG_SECRET_KEY` in `settings/.env` to your own random value and use
`BLOG_ENV_ID=local` for SQLite. Then start with an empty database:

```bash
python manage.py migrate
python manage.py seed
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/admin/ and sign in with your superuser's email.
Production uses PostgreSQL and the `BLOG_DB_*` variables in the example environment.

## Seeding

```bash
python manage.py seed
python manage.py seed --users 50 --posts 300 --comments 1500
python manage.py seed --clear --users 20 --posts 100 --comments 500
python manage.py seed --help
```

| Argument | Default | Effect |
| --- | --- | --- |
| `--users` | 20 | New fake users |
| `--posts` | 100 | New posts, approximately 70% published |
| `--comments` | 500 | New comments on published posts only |
| `--clear` | Off | Delete existing content and non-superusers before seeding |

Each run adds data; existing category/tag names and slugs are reused. Emails and
post slugs stay unique across runs. All generated accounts use the demo password
`Demo!Blog2026-Seed`, stored as a password hash. Some accounts are inactive and a
few are staff. Create a separate superuser to manage the admin.

Invalid input or missing users/published posts raises a clear error. The entire
command is atomic: failures roll back the seed, including `--clear` deletions.
A successful run prints created counts and elapsed time.

## Admin

Blog Studio uses a teal palette and an environment badge. Cmd+K / Ctrl+K searches
models. The sidebar groups content and shows a draft count; Users & Access links
are visible only to superusers.

- Dashboard: four live count cards, posts by category chart, top five authors,
  published/draft progress bars.
- Posts: status tabs, filters, tag dropdown, comment counts, expandable comments,
  bulk publishing, row toggle, publish-all confirmation, comments link, and
  Save & publish. Editing includes tabs, WYSIWYG, autocomplete, unsaved-change
  warnings and a comments tab paginated at 10 rows.
- Categories/tags: automatic slugs and sortable annotated post counts; categories
  expand to reveal posts.
- Comments: previews, related search, autocomplete and date-range filters.
- Users: initials/name/email headers, colored status labels, radio filters,
  post counts, tabbed forms, password changes and activate/deactivate actions.

### Submission screenshots

The four required screenshots belong in `docs/screenshots/`:
`dashboard.png`, `post-list.png` (filters open), `post-edit.png`, `user-list.png`.
To capture them from the running, seeded admin:

```bash
python -m pip install -r requirements/screenshots.txt
python -m playwright install chromium
python scripts/capture_admin.py --email YOUR_SUPERUSER_EMAIL
```

The helper prompts for your password; it does not store it. Inspect the screenshots
before submission. Screenshots have not been captured in this checkout yet.

## Checks

```bash
ruff check .
ruff format --check .
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Tests cover seed repeat runs/collisions, hashed passwords, published-only comments,
validation and transactional rollback, superuser preservation, admin page rendering,
dashboard empty states, publishing and bounded relation-query counts for 10 vs 100
rows. Set `BLOG_SQL_DEBUG=True` locally to log SQL while inspecting the admin.

## ERD from Homework 1

![ERD](docs/erd.svg)
