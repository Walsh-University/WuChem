# WuChem

[![CI](https://github.com/Walsh-University/WuChem/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/Walsh-University/WuChem/actions/workflows/test.yml)
[![Code coverage](https://coveralls.io/repos/github/Walsh-University/WuChem/badge.svg?branch=main)](https://coveralls.io/github/Walsh-University/WuChem?branch=main)

WuChem is a mobile-first inventory and chemical safety reference for Walsh University chemistry labs. Students and faculty can search for chemicals, follow Safety Data Sheet (SDS) links, and scan a printed QR label with their phone camera. Administrators can print labels for containers and storage locations.

## What works today

- **Chemical search.** Search by chemical name, synonym, CAS number, formula, manufacturer, product name, or catalog number. Chemical records can show associated products, SDS links, storage locations, and storage instructions.
- **Container and location lookup.** Each container has a unique inventory UUID. Its QR label opens the container record and links to the associated chemical. A location label opens the location record. Both require sign-in.
- **Role-aware access.** Students, faculty, and administrators share the same dashboard. Administrators have Django admin access to manage accounts and view and print container and location labels. A Django superuser or an account with the relevant model permissions can edit inventory records.
- **Health checks.** `/healthz/` reports liveness and `/readyz/` checks readiness.

Manufacturer barcode lookup, in-app camera scanning, stock alerts, and disposal workflows are planned. See [user stories](docs/UserStories.md) for the project scope.

## Local setup

You’ll need Python 3.14, [uv](https://docs.astral.sh/uv/), and PostgreSQL. Create a local database and a user that can run Django migrations, then configure the connection:

```bash
uv sync --frozen --group dev
export DATABASE_URL="postgresql://wuchem:password@localhost:5432/wuchem"
export DJANGO_SECRET_KEY="replace-this-for-local-development"

uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Open <http://127.0.0.1:8000/> and sign in. You can use the individual `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` settings in place of `DATABASE_URL`. The development settings load `.env` and let it override exported values. See [Django settings](config/settings/base.py) for configuration details.

Local sign-in uses Django usernames and passwords. The project has SAML configuration for Microsoft Entra, with `SAML_ENABLED` off by default.

### Load test inventory

After running migrations, load the test records into your development database:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f scripts/seed_inventory.sql
```

The seed creates chemicals, manufacturer products, sample SDS links, three containers, and four storage locations. You can run it again without duplicating containers or changing their inventory UUIDs. The sample SDS URLs are placeholders.

### Print QR labels

1. From the Admin dashboard, open **Print inventory labels** and choose **Select containers** or **Select storage locations**. You can also open either list from Django admin.
2. Select one or more rows and click **Print labels**. On an existing container’s edit page, use **Print label** beside the Save buttons.
3. Click **Print labels** in the preview to open your browser’s print dialog.

The preview uses a generic 60 mm-wide label layout. Set `DJANGO_PUBLIC_URL` to the address that phones can reach before printing labels for use outside your development machine. When that setting is empty, labels use the origin of the admin request.

## Development checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run ty check .
uv run pytest
```

Tests use SQLite and enforce an 80% coverage minimum by default. GitHub Actions publishes the Cobertura report to Coveralls and retains XML and HTML coverage artifacts. To generate both reports locally, run `uv run pytest --cov-report=xml --cov-report=html`.

```bash
DJANGO_SETTINGS_MODULE=config.settings.test uv run python manage.py check
DJANGO_SETTINGS_MODULE=config.settings.test uv run python manage.py makemigrations --check --dry-run
uv run mkdocs build --strict
```

Run `make css` after changing the Bootstrap theme or Django admin styles. That target requires Sass.

## Project layout

| Path | What you’ll find |
| --- | --- |
| `accounts/` | User model, roles, and Django group permissions |
| `chem_core/` | Dashboard, status checks, and shared templates |
| `inventory/` | Chemical search and records, inventory models, and QR label printing |
| `config/` | Django settings, routes, logging, and observability |
| `assets/scss/`, `static/`, `templates/` | Theme sources, browser assets, and shared template overrides |
| `scripts/`, `tests/`, `docs/` | Test seed SQL, automated tests, and project documentation |

## Laboratory safety

Use the applicable SDS and follow Walsh University’s chemical hygiene plan, emergency procedures, training, and Environmental Health and Safety guidance.
