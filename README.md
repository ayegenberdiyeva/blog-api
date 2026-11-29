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

## Homework 3 — ORM queries

The seed now spreads post creation dates over the last 365 days. Approximately
30% are edited 1–30 days later (capped at the current time); all others have
identical creation/update times. Comments fall between their post's creation
and the current time. Dates are assigned with bulk updates after bulk inserts.
Existing data is not automatically redated; use a fresh database or reseed when
appropriate. `seed --clear` deletes existing content and non-superusers.

```bash
python manage.py queries
python manage.py queries --number 31
python manage.py queries --number 6 --sql
```

The default command runs all read examples and **skips 40–44**, which modify data.
An explicit `--number` can run any example, including those five:

```bash
python manage.py queries --number 41
```

Query 41 publishes drafts older than 30 days. Other modifying examples create a
tag, tag category posts, merge Django into Python, or delete inactive users'
comments. They affect the current database; reseed demo data if needed.

Example (counts depend on your seeded data):

```text
#31 categories_with_post_count — 1 SQL query
  Python {'post_count': 16}
  Databases {'post_count': 13}
  Web {'post_count': 13}
  Career {'post_count': 12}
  Django {'post_count': 11}
  (8 rows)
```

All 50 functions live in `apps/blog/queries.py`, mapped by `QUERIES`. Parameters
for command examples are in `SAMPLE_ARGUMENTS`; real slugs, author emails and
dates are selected from existing data before measuring each numbered function.
`--sql` prints the statements actually executed. QuerySets are evaluated inside
`CaptureQueriesContext`, so the reported count includes their SQL. Results show
up to five rows, annotation values, and the total row count.

Read examples 1–39 and 48–50 use one SQL query. Feed example 45 uses one joined
query; examples 46–47 use at most two with prefetching. No raw SQL is used.
Tests verify result semantics, SQL budgets, repeat-safe writes, date ordering,
empty databases, pagination/feed limits and the command's mutation opt-in.
