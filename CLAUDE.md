# CLAUDE.md

## Project overview

Spendly is a lightweight personal expense tracker built with Flask and SQLite.

---

## Architecture
```
spendly/
├── app.py              # All routes — single file, no blueprints
├── database/
│   └── db.py           # SQLite helpers: get_db(), init_db(), seed_db()
├── templates/
│   ├── base.html       # Shared layout — all templates must extend this
│   └── *.html          # One template per page
├── static/
│   ├── css/
│   │   ├── style.css       # Global styles
│   │   └── landing.css     # Landing-page-only styles
│   │   └── app.css         # Dashboard and application pages
│   └── js/
│       └── main.js         # Vanilla JS only
└── requirements.txt
```

**Where things belong:**
- New routes → `app.py` only, no blueprints
- DB logic → `database/db.py` only, never inline in routes
- New pages → new `.html` file extending `base.html`
- Page-specific styles → new `.css` file, not inline `<style>` tags

---

## Code style

- Python: PEP 8, snake_case for all variables and functions
- Templates: Jinja2 with `url_for()` for every internal link — never hardcode URLs
- Route functions: one responsibility only — fetch data, render template, done
- DB queries: always use parameterized queries (`?` placeholders) — never f-strings in SQL
- Error handling: use `abort()` for HTTP errors, not bare `return "error string"`

---

## Tech constraints

- **Flask only** — no FastAPI, no Django, no other web frameworks
- **SQLite only** — no PostgreSQL, no SQLAlchemy ORM, no external DB
- **Vanilla JS only** — no React, no jQuery, no npm packages
- **No new pip packages** — work within `requirements.txt` as-is unless explicitly told otherwise
- Python 3.10+ assumed — f-strings and `match` statements are fine

---

## Subagent Policy
- Always use a builtin explore subagent for codebase exploration 
  before implementing any new feature
- Always use a subagent to verify test results 
  after any implementation
- When asked to plan, delegate codebase research 
  to a subagent before presenting the plan
- always use a builtin plan subagent in plan mode

---

## Commands
```bash
# Setup
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Run dev server (port 5001)
python app.py

# Run all tests
pytest

# Run a specific test file
pytest tests/test_foo.py

# Run a specific test by name
pytest -k "test_name"

# Run tests with output visible
pytest -s
```

---

## Implemented vs stub routes

| Route | Status |
|---|---|
| `GET /` | Implemented — renders `landing.html` |
| `GET /register` | Implemented — renders `register.html` |
| `GET /login` | Implemented — renders `login.html` |
| `/logout` | Implemented — clears the session |
| `/profile` | Implemented — protected dashboard |
| `/expenses/add` | Implemented — GET form and POST create |
| `/expenses/<id>/edit` | Implemented — ownership-checked GET and POST |
| `/expenses/<id>/delete` | Implemented — confirmation GET and POST delete |
| `/budgets` | Implemented — manage monthly category limits |
| `/recurring` | Implemented — manage recurring expense suggestions |
| `/expenses/export` | Implemented — CSV export |

---

## Warnings and things to avoid

- **Avoid raw string error returns** — use templates or structured JSON responses
- **Never hardcode URLs** in templates — always use `url_for()`
- **Never put DB logic in route functions** — it belongs in `database/db.py`
- **Never install new packages** mid-feature without flagging it — keep `requirements.txt` in sync
- **Never use JS frameworks** — the frontend is intentionally vanilla
- **All expense amounts are stored as integer paise** — convert only at UI boundaries
- **Historical payment methods may be `unspecified`** because they cannot be inferred safely
- **FK enforcement is manual** — SQLite foreign keys are off by default; `get_db()` must run `PRAGMA foreign_keys = ON` on every connection
- The app runs on **port 5001**, not the Flask default 5000 — don't change this

---

## Implementation status

- Database foundation: implemented with SQLite foreign-key enforcement, paise-based expense amounts, default categories, budgets, recurring expenses, payment methods, and migration support.
- Authentication: implemented with Werkzeug password hashing, Flask sessions, login-required guards, logout flash messaging, and CSRF checks.
- Dashboard: implemented with monthly and category summaries, filters, sorting, pagination, and theme-aware vanilla-JS charts.
- Expense CRUD: implemented with add, edit, ownership checks, payment methods (cash, card, online), and confirmation-page POST deletion.
- Interactions: implemented quick-add, inline edit navigation, CSV export, dark/light theme, keyboard shortcuts, live filtering controls, and recurring/budget pages.
- Security: parameterized SQL, Jinja escaping, HttpOnly/SameSite session cookies, custom 403/404 handlers, and handwritten CSRF tokens.