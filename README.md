# eTap SRE Intern Portal

An Ubuntu-friendly Django starter for the SRE Intern Portal proposal. This repository provides a working project foundation. The complete six-module system is still to be developed.

## What works now

- Custom user model created before the first migration, with separate middle name and suffix fields.
- Session login, POST logout, password change, protected dashboard, and portal-native user management.
- Admin, Intern, and Mentor roles, with administrator-only access to User Management and Audit Trail. Administrators assign mentors on intern accounts, and mentors see their assigned interns on Home. `/admin/` opens the portal UI; advanced Django administration is available at `/technical-admin/`.
- Administrator-managed resource library with guides, protected document downloads, and links for interns.
- Daily, weekly and technical reports saved per intern, with drafts, attachments, mentor and administrator review, revision history, and PDF or Excel export.
- Feature folders for accounts, resources, reporting, sandbox, audit, and notifications.
- Docker Compose with PostgreSQL 18, Django, Nginx, persistent database/media storage, and a configurable loopback port.
- Tailwind CSS, locally served HTMX and Chart.js, and installed WeasyPrint/Matplotlib libraries.
- Access tests, a PDF installation check, and a GitHub Actions workflow for the complete local stack.

## First run on Ubuntu

Install Git, Python 3, Docker Engine, and the Docker Compose plugin. Follow [Docker's official Ubuntu installation guide](https://docs.docker.com/engine/install/ubuntu/). If Docker is already installed, verify it first instead of reinstalling it:

```bash
git --version
python3 --version
docker --version
docker compose version
docker info
```

If `docker info` fails with a permission error, follow the [official Linux post-install guide](https://docs.docker.com/engine/install/linux-postinstall/) or ask your workstation administrator to configure Docker access. Membership in the Docker group gives root-level access. Do not change the socket to world-writable.

Clone the project and generate your local configuration.

```bash
git clone https://github.com/phongzhu/SRE-Intern.git
cd SRE-Intern
python3 scripts/create_local_env.py
```

Open the generated `.env` and set `PORTAL_PORT` to a free port on your machine. For example, use `PORTAL_PORT=8091` if that port is available. Then start the stack and create your first account.

```bash
bash scripts/start.sh
bash scripts/manage.sh createsuperuser
```

Open the URL printed by the start script and sign in with the account you created. To change the host port later, update `PORTAL_PORT` and rerun the start script.

Docker Compose builds the Django backend and frontend assets using [the Dockerfile](infrastructure/docker/Dockerfile), starts a fresh PostgreSQL database, and applies the repository's migrations. It also creates the role groups and collects static assets. The first build requires internet access. Docker supplies Node, the application runtime, PostgreSQL, and Nginx.

Compose creates its own containers, networks, and named volumes. Django reaches PostgreSQL at `db:5432` on the internal database network, and Nginx reaches Django at `app:8000` on the web network. The [Nginx configuration](infrastructure/nginx/local.conf) serves static assets and proxies requests from the chosen loopback port. Each installation generates its own credentials and starts with an empty database. To run multiple copies on one machine, give each copy a distinct `COMPOSE_PROJECT_NAME` and `PORTAL_PORT` in its own `.env`.

## Daily commands

Run these commands inside the project folder:

```bash
# Start after a reboot, or rebuild after pulling changes.
bash scripts/start.sh

# Check application status and logs.
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=100 app nginx

# Run Django commands inside the running app.
bash scripts/manage.sh check
bash scripts/manage.sh makemigrations
bash scripts/manage.sh migrate
bash scripts/manage.sh check_pdf

# Run access tests and installation checks.
bash scripts/test.sh

# Stop services while preserving database and uploaded files.
bash scripts/stop.sh
```

Python and template changes reload through the development mount. After changing CSS, vendor packages, or dependencies, run `bash scripts/start.sh` to rebuild and recollect static files.

## Account protection

Only a superuser can edit a superuser's account. After 5 failed sign-ins from one address, or 20 from any address, an account cannot sign in for up to 15 minutes. The first limit applies only to the address that failed, so the account's owner can still sign in from elsewhere. Adjust the `LOGIN_FAILURE_*` values in `backend/config/settings/base.py`.

To unblock everyone at once:

```bash
bash scripts/manage.sh shell -c "from apps.accounts.models import LoginFailure; LoginFailure.objects.all().delete()"
```

## Notification email queue

Administrators can queue emails from **Notifications → Compose** by selecting **Also send through email**. Set `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL` in the app container's environment to use Mailcow SMTP. The default port is 587 with STARTTLS. For implicit TLS, set `EMAIL_PORT=465` and `EMAIL_USE_SSL=true`. Recreate the app container after changing its environment.

Run this command once to process due deliveries, or schedule it on the Docker host for recurring processing.

```bash
bash scripts/manage.sh process_email_queue --limit 50
```

The worker retries failed attempts and marks the delivery failed after the third attempt. The Email Delivery tab shows the outcome. **Sent** means the SMTP server accepted the message. If a worker stops after SMTP accepts a message but before the database records it, a later run can deliver a duplicate.

Run `bash scripts/manage.sh remind_weekly_reports` to remind active interns who have yet to submit this week. It sends at most one reminder per intern per week, so it can be run on the team's preferred reporting schedule.

## Get updates from GitHub

Start with a clean working tree. Commit your changes on a feature branch first if needed:

```bash
git status
git pull --ff-only
bash scripts/start.sh
```

Use `git clone` once to get the repository. Use `git pull` inside the existing project folder to get later updates. Pulling source code does not copy another developer's `.env`, database, or uploaded files.

## Folder responsibilities

| Path | Responsibility |
| --- | --- |
| `backend/config/` | Root URLs, WSGI/ASGI, local and production settings |
| `backend/apps/accounts/` | Identity, login/logout, profiles; future batches and enrollments |
| `backend/apps/resources/` | Guide, document, and link management, publication, and protected downloads |
| `backend/apps/reporting/` | Daily, weekly and technical reports, reviews, attachments and PDF/Excel export; monitoring observations (no pages yet) |
| `backend/apps/sandbox/` | Future environment descriptions, assignments and manual status |
| `backend/apps/audit/` | Future selected event recording and administrative event views |
| `backend/apps/notifications/` | Future recipient messages and queued email delivery |
| `backend/apps/common/` | Shared dashboard, health check and basic role helper |
| `frontend/templates/` | Shared layout, dashboard and reusable components |
| `frontend/styles/` | Tailwind source and shared styling |
| `frontend/static/` | Images plus generated CSS and local vendor assets |
| `infrastructure/` | App Dockerfile and local Nginx configuration |
| `scripts/` | Local setup, Django commands and asset build helpers |
| `docs/` | Ubuntu setup, GitHub publishing and implementation notes |
| `backend/tests/integration/` | Cross-feature access checks |

Each feature separates `models/`, `forms/`, `views/`, `services/`, `selectors/`, `templates/`, `migrations/`, and `tests/`. Use models for stored data, forms for validation, views for request handling, services for transactions/workflows, selectors for authorized read queries, and permissions for role/ownership/assignment rules.

## Scope and local configuration

The resources page supports drafting and publishing guides, documents, and links. Reports are stored in the database. Monitoring observations have no pages yet, and the Sandbox pages keep their content in the browser only. Verified email onboarding, password recovery, batch/enrollment models, scheduled delivery, and backup/restore procedures remain on the implementation list.

Local development uses HTTP on the configured loopback port and console email. The company VPN, Mailcow, EC2, EBS and production TLS are not needed for this laptop setup. They belong to the future company deployment. See [the production notes](docs/PRODUCTION_CHECKLIST.md) before using this project beyond local development.

PostgreSQL and app ports are not published to the host. Database and media use named volumes. Stop commands keep them. Do not use `docker compose down --volumes` unless you intend to delete your local data. Changing `POSTGRES_PASSWORD` in `.env` after initialization does not change the existing database user's password.

Top-level dependencies are in `requirements.txt`; the Docker build installs exact resolved versions from `requirements.lock`. Frontend packages use `package-lock.json` and `npm ci`. Runtime base-image tags track their stated release lines and should be pinned to approved digests before deployment.

See [Ubuntu setup](docs/UBUNTU_SETUP.md), [GitHub publishing](docs/GITHUB_SETUP.md), [implementation order](docs/IMPLEMENTATION.md), and [verification results](docs/VERIFICATION.md).
