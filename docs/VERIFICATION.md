# Starter verification

Verified on December 6, 2026.

| Check | Result |
| --- | --- |
| Django 5.2.20 settings check | Passed |
| Initial custom-user migration | Generated and applied in the test database |
| Migration drift check | No changes detected |
| Nine access tests | Passed using isolated SQLite test settings |
| Matplotlib chart and WeasyPrint PDF check | Passed; valid PDF generated from internal sample data |
| Tailwind build and local HTMX/Chart.js assets | Passed |
| Bash script syntax and Python compilation | Passed |
| Compose service/network/volume structure | Checked with a YAML parser |
| Local credential generation | Confirmed unique creation, private permissions, and preservation on the second run |
| Full Docker/PostgreSQL/Nginx runtime | Not run in the preparation workspace because Docker is unavailable there |

The access tests cover anonymous access, valid login, rejection of an external redirect destination, Admin/Intern page boundaries, account deactivation during an existing session, POST/CSRF logout, absence of a direct private-media route, and the health-check database query.

The GitHub Actions workflow builds the actual Docker image and runs checks against PostgreSQL before testing the Nginx entry point and static assets. That workflow is included for execution after the project is uploaded to GitHub; its result must be checked separately. On the Ubuntu laptop, run `bash scripts/start.sh` and `bash scripts/test.sh` for the actual container verification.
