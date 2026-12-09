# WuChem
![Django](https://img.shields.io/badge/django-%23092E20.svg?style=for-the-badge&logo=django&logoColor=white)
![Postgres](https://img.shields.io/badge/postgres-%23316192.svg?style=for-the-badge&logo=postgresql&logoColor=white)
![Kubernetes](https://img.shields.io/badge/kubernetes-%23326ce5.svg?style=for-the-badge&logo=kubernetes&logoColor=white)
![Bootstrap](https://img.shields.io/badge/bootstrap-%238511FA.svg?style=for-the-badge&logo=bootstrap&logoColor=white)
![Alpine.js](https://img.shields.io/badge/alpinejs-white.svg?style=for-the-badge&logo=alpinedotjs&logoColor=%238BC0D0)
![uv](https://img.shields.io/badge/uv-%23DE5FE9.svg?style=for-the-badge&logo=uv&logoColor=white)
![Argo CD](https://img.shields.io/badge/Argo%20CD-1e0b3e?style=for-the-badge&logo=argo&logoColor=#d16044)

[![CI](https://github.com/Walsh-University/WuChem/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/Walsh-University/WuChem/actions/workflows/test.yml)
[![Code coverage](https://coveralls.io/repos/github/Walsh-University/WuChem/badge.svg?branch=main)](https://coveralls.io/github/Walsh-University/WuChem?branch=main)

WuChem is a mobile-first inventory and chemical safety reference for Walsh University chemistry labs. Students and faculty can search for chemicals, follow Safety Data Sheet (SDS) links, and scan a printed QR label with their phone camera. Administrators can print labels for containers and storage locations.

## Tech Stack

- Python 3.14+
- Django 6.0+
- HTMX
- Alpine.js
- Bootstrap 5.3
- PostgreSQL
- uv for Python environment and dependency management
- ty, ruff, bandit

## Student Contributors

Dev Team:

| Contributor      | GitHub                                                     | Notes                       |
|------------------|------------------------------------------------------------|-----------------------------|
| David Good       | [@davidgood](https://github.com/davidgood)                 | Faculty Advisor / Developer |
| Demario McCarthy | [@demariomccarthytech-jam](https://github.com/demariomccarthytech-jam) | Core app development        |


## What works today

- **Chemical search.** Search by chemical name, synonym, CAS number, formula, manufacturer, product name, or catalog number. Chemical records can show associated products, SDS links, storage locations, and storage instructions.
- **Container and location lookup.** Each container has a unique inventory UUID. Its QR label opens the container record and links to the associated chemical. A location label opens the location record. Both require sign-in.
- **Role-aware access.** Students, faculty, and administrators share the same dashboard. Administrators have Django admin access to manage accounts and view and print container and location labels. A Django superuser or an account with the relevant model permissions can edit inventory records.
- **Health checks.** `/healthz/` reports liveness and `/readyz/` checks readiness.

Manufacturer barcode lookup, in-app camera scanning, stock alerts, and disposal workflows are planned. See [user stories](docs/UserStories.md) for the project scope.

## Local setup

You’ll need Python 3.14, [uv](https://docs.astral.sh/uv/), and PostgreSQL.

There is a docker-compose file in the docker directory to bring up a PostgreSQL container suitable for development if you don't already have one.

```bash
docker compose -f docker/docker-compose.yml --env-file .env config -d
```

Create a local database and a user that can run Django migrations, then configure the connection:

```bash
uv sync --frozen --group dev
pre-commit install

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
Development checks are generally performed by the pre-commit hooks.  The pre-commit hooks include ruff, ty, and bandit checks.  It's also possible to run all of them manually:
```bash
pre-commit run --all-files # runs all pre-commit hooks manually for all files
bandit -c pyproject.toml -r . # run bandit checks
uv run ruff check .
uv run ruff check . --fix # specify --fix to have ruff fix any issues it's able to resolve
uv run ruff format --check .
uv run ty check .
uv run pytest
```

Tests use SQLite and enforce an 80% coverage minimum by default. GitHub Actions publishes the coverage report to Coveralls and retains XML and HTML coverage artifacts. To generate both reports locally, run `uv run pytest --cov-report=xml --cov-report=html`.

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
