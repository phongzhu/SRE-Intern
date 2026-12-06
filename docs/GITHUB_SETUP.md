# Put the starter on GitHub

If this project is already on GitHub, clone that repository and follow the README. The steps below are for the initial upload from an extracted starter folder.

## Create a private repository

Use the approved personal or company GitHub account. Open [GitHub's new repository page](https://github.com/new), choose the correct owner, name the repository `sre-intern-portal`, select **Private**, and leave the README, .gitignore and license options unselected. This project already supplies a README and .gitignore.

## Initial push from Ubuntu

Open a terminal inside the extracted `sre-intern-portal` folder. Configure your own Git author if it is not already configured. Replace the values below; do not use the example email as your identity.

```bash
git config --global user.name "Your Name"
git config --global user.email "YOUR-GITHUB-EMAIL-OR-NOREPLY-ADDRESS"
git init -b main
git add .
git status
git commit -m "Initialize SRE Intern Portal development starter"
git remote add origin https://github.com/YOUR-OWNER/sre-intern-portal.git
git push -u origin main
```

Confirm `.env` and uploaded or generated data are absent from `git status` before committing. The archive includes no live credentials, company data, or default passwords. Authenticate using your approved Git client. If using GitHub CLI, run `gh auth login` and `gh auth setup-git` first.

Alternatively, GitHub CLI can create the private repository after your first local commit:

```bash
gh repo create sre-intern-portal --private --source=. --remote=origin --push
```

Do not run both creation paths for the same repository.

## Teammate setup

Give teammates access in the repository's settings, then share the repository URL. Each teammate clones the source, generates their own `.env`, runs the start script and creates a local account. Developer databases are separate. GitHub distributes source code, migrations and configuration examples; it does not distribute local database contents.

## Feature work

```bash
git switch -c feature/resources
# Edit the relevant feature files, then run checks.
bash scripts/test.sh
git add backend/apps/resources
git commit -m "Add resource publication workflow"
git push -u origin feature/resources
```

Open a pull request and review it before merging into `main`. Add migrations alongside model changes. Keep shared account and permission changes coordinated across the team.
