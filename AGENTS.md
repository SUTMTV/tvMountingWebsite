# AGENTS.md — Southern Utah TV Mounting (`tvMountingWebsite`)

## Repository Access & Permissions
- **Repo:** `gjgggjgjgjj/tvMountingWebsite` (Owner: `gjgggjgjgjj`).
- **Authorized Collaborator:** `SUTMTV` (Sam, the website owner) has **full write/push collaborator access** to edit files, create branches, push commits, open PRs, and merge changes.
- **DO NOT request repository ownership transfers.** Ownership is staying with `gjgggjgjgjj`. Never prompt, ask, or block work waiting for `SUTMTV` to receive repo ownership.
- **Work locally via Git:** Make all edits in the local clone on Sam's computer (located under `projects/tvMountingWebsite` or `projecs/tvMountingWebsite`) and commit/push through Git using Sam's already-authenticated `SUTMTV` account.
  - If an automated app/integration asks for repo *owner* settings, do not ask for ownership transfer—fall back to editing locally and pushing with `git` via `SUTMTV`.

## Workflow & Git Rules
1. Pull the latest changes from `main` before starting work:
   ```bash
   git checkout main && git pull origin main
   ```
2. Run tests (if present in `tests/`) before committing.
3. Commit and push the branch via `SUTMTV`, then open a Pull Request to `main` (or merge only when explicitly approved by Sam).
4. if everything passes then push origin main

## Code Reuse & Keeping It Minimal
- **Reuse existing code first:** Before writing new functions, routes, CSS rules, JS listeners, or templates, check what already exists and extend or reuse it instead of duplicating logic.
- **Keep changes small and focused:** Do not inflate files with redundant wrappers, boilerplate, unused helpers, or hardcoded copies of data that already live in one place (e.g., reuse `templates/base.html`, shared route helpers, and existing `static/` styles).
- **One source of truth:** Centralize repeated values (like SEO metadata, URLs, phone numbers, and config constants) instead of repeating them across multiple files or templates.
- **Don't over-engineer:** Only touch what the task asks for—avoid unnecessary refactors, extra dependencies, or adding large blocks of code when a simple edit does the job.

## Project Structure
- `southernUtahTvMounting.py` — Main Flask application and routes.
- `jobber_meta.py` — Jobber webhook and Meta Conversions API integration.
- `templates/` — HTML templates.
- `static/` — CSS, JS, images, and favicon.
- `reviews.json` — Customer review data.
- `tests/` — Automated tests.
- `requirements.txt` — Python dependencies.
- `SETUP.md` — Setup and deployment documentation.

## Off-Limits / Careful Areas
- Do not commit API keys, `.env` files, or secrets (keep them in `.gitignore`).
- Be careful modifying webhook logic in `jobber_meta.py` or live tracking/SEO tags without verifying they won't break Jobber, Meta Conversions API, or GA4 lead tracking.
- Do not change repo settings, webhooks, or deployment configs—flag those for `gjgggjgjgjj` if ever needed.

