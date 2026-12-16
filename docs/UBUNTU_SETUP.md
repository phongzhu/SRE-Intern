# Ubuntu laptop setup

1. Check `git --version`, `python3 --version`, `docker --version`, `docker compose version`, and `docker info`.
2. If Git or Python 3 is missing, install them with `sudo apt update` followed by `sudo apt install git python3`. On a company laptop, use the approved installation process.
3. If Docker is missing, use the [official Docker Engine instructions for Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Install Engine plus the Compose plugin. You do not need both Docker Desktop and Docker Engine for this project.
4. Obtain access to the GitHub repository. For a private repository, authenticate with your approved Git client. GitHub account passwords are not used as HTTPS Git passwords. A browser login through Git Credential Manager or GitHub CLI avoids placing a token in the clone URL. See [GitHub authentication guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/about-authentication-to-github).
5. Copy the HTTPS URL from the repository's **Code** menu. Run `git clone COPIED-URL` in `~/Projects`, then `cd` into the cloned folder.
6. Run `python3 scripts/create_local_env.py`, set `PORTAL_PORT` in `.env` to an available port, then run `bash scripts/start.sh`. The first build takes longer because it downloads images, Python packages and frontend tools.
7. Run `bash scripts/manage.sh createsuperuser` and provide your own username, email, name and password. This is the initial technical administrator for local use.
8. Open the URL printed by the start script, sign in, open the dashboard and test logout. Append `/health/` to the URL for `{"status":"ok"}`.
9. Run `bash scripts/test.sh` to check the access boundaries and PDF libraries on your laptop.

## Common issues

| Message or symptom | Action |
| --- | --- |
| `docker: command not found` | Install Docker Engine using the official instructions above. |
| `docker compose` is unavailable | Install the Docker Compose plugin for your Docker installation. |
| Cannot connect to the Docker daemon | Check `sudo systemctl status docker`; start it through the approved workstation process. |
| Docker permission denied | Follow Docker's post-install guide, then sign out/in if your group membership changed. |
| Repository not found | Check the copied URL, correct GitHub account and private repository access. |
| Portal port is already allocated | Set `PORTAL_PORT` to another available port in `.env`, then rerun the start script and open its printed URL. |
| PostgreSQL authentication fails after editing `.env` | Existing volumes keep the original credentials. Restore the original local value or deliberately update the database role password. |
| Template changes are missing | Start through `scripts/start.sh`, which enables the development template mounts. |
| CSS or vendor changes are missing | Run `bash scripts/start.sh` to build assets and recollect static files. |
| WeasyPrint cannot load Pango | Use the Docker app, which installs the required system libraries. |
| Page cannot connect | Check `docker compose -f compose.yaml -f compose.dev.yaml ps` and service logs. Wait for app/database health checks to pass. |

## Private GitHub authentication with CLI

If you choose GitHub CLI, install it through [the official Linux installation instructions](https://github.com/cli/cli/blob/trunk/docs/install_linux.md), then:

```bash
gh auth login
gh auth setup-git
```

Choose GitHub.com, HTTPS, and browser login. Never commit credentials or put them into a repository URL.
