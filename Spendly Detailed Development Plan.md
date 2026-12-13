# Spendly: Detailed Development Plan

This plan follows the CLAUDE.md rules: Flask only, SQLite only, vanilla JS, no new pip packages, all routes in `app.py`, all DB logic in `database/db.py`, and `url_for()` everywhere. Nothing is built ahead of its step, and each stub route is only implemented in its own step.

The file doesn't define Steps 1, 2, 5 and 6, so they are inferred from the route table: DB foundation, auth, and the profile/dashboard work. Adjust if your numbering differs.

## Phase 0: Current state (done)

- `GET /`, `/register` and `/login` render templates.
- `database/db.py` is empty, so nothing below can assume helpers exist.
- Stubs remain for `/logout`, `/profile`, `/expenses/add`, `/expenses/<id>/edit` and `/expenses/<id>/delete`.

## Phase 1: Database foundation (`database/db.py`)

**Goal:** a reliable data layer before any feature touches it.

1. **`get_db()`**
   - Open the SQLite connection and set `row_factory = sqlite3.Row`.
   - Run `PRAGMA foreign_keys = ON` on every connection (required by the warnings in CLAUDE.md).
   - Store the connection on Flask's `g` and close it in a `teardown_appcontext` handler.
2. **`init_db()`** creates the tables:
   - `users`: `id`, `name`, `email` (UNIQUE), `password_hash`, `created_at`
   - `categories`: `id`, `user_id` (FK, nullable for defaults), `name`, `color`, `icon`
   - `expenses`: `id`, `user_id` (FK, ON DELETE CASCADE), `category_id` (FK), `amount` (store as integer paise/cents to avoid float errors), `description`, `expense_date`, `created_at`
   - `budgets` (optional, for the budget feature): `id`, `user_id`, `category_id`, `monthly_limit`
   - Indexes on `expenses(user_id, expense_date)` and `expenses(category_id)`.
3. **`seed_db()`** inserts default categories (Food, Transport, Rent, Shopping, Bills, Health, Entertainment, Other) and optionally a demo user with sample expenses.
4. **Query helpers**, all parameterized with `?`:
   - `create_user`, `get_user_by_email`, `get_user_by_id`
   - `add_expense`, `get_expense`, `update_expense`, `delete_expense`
   - `list_expenses(user_id, filters)`, `sum_by_category`, `sum_by_month`
5. **Tests** in `tests/test_db.py` use a temporary DB file and cover schema creation, FK enforcement (inserting an expense with a bad user fails), and each helper.

## Phase 2: Authentication (register, login, logout)

**Goal:** real accounts and a protected app.

- **Register `POST`:** validate name, email format and password length. Hash with `werkzeug.security.generate_password_hash` (ships with Flask, so no new package). A duplicate email re-renders the form with an error.
- **Login `POST`:** verify with `check_password_hash`, set `session['user_id']`, and redirect to `url_for('profile')`.
- **Logout (Step 3):** clear the session, flash a message, redirect to the landing page.
- **Auth guard:** a small `login_required` decorator in `app.py`, with `abort(401)` or a redirect to login.
- **Config:** `SECRET_KEY` from an environment variable. The app stays on port 5001.
- **Templates:** flash messages in `base.html`, and nav links that change based on login state.
- **Tests:** register, duplicate email, wrong password, protected route redirects when logged out.

## Phase 3: Profile and dashboard (Step 4, plus the inferred Steps 5 and 6)

**Goal:** the page users land on after logging in.

- **Step 4, `GET /profile`:** renders `profile.html`, extending `base.html`.
  - User info, plus summary cards: total this month, total last month (with % change), top category, and average daily spend.
  - A recent-transactions list (last 10).
- **Step 5, expense list with filters and search:**
  - Filter by date range, category and amount range, with text search on the description. These are GET query params, so filtered views are bookmarkable.
  - Sorting by date or amount, and pagination (simple `LIMIT/OFFSET`).
- **Step 6, insights:** category breakdown and monthly trend, with data prepared in `db.py` and passed to the template as JSON for the vanilla JS charts.
- **Tests:** profile requires login, and the totals are correct against seeded data.

## Phase 4: Expense CRUD (Steps 7, 8, 9)

**Step 7, add (`/expenses/add`):**

- `GET` shows the form. Add `POST` to the route to save.
- Fields: amount, category, date (defaults to today), description.
- Server-side validation: positive amount, valid category, valid date. On failure, re-render with errors and the entered values.

**Step 8, edit (`/expenses/<id>/edit`):**

- Pre-fill the form. The query must check `user_id`, so another user's expense gives `abort(404)`, not a leak.

**Step 9, delete (`/expenses/<id>/delete`):**

- The stub is `GET`, but deleting on GET is unsafe (link prefetchers, CSRF). Recommendation: a confirmation page on GET and the actual delete on POST. This is a deviation that needs your confirmation.
- Use `abort()` for missing or forbidden records, never bare strings.

**Tests:** ownership checks (user A can't edit or delete user B's expense), validation errors, and a successful round trip.

## Phase 5: Interactive elements (vanilla JS in `static/js/main.js`)

Ordered by value for effort.

### High value

1. **Live dashboard charts:** a donut chart for spend by category and a bar or line chart for monthly trend. These are drawn with inline SVG or `<canvas>` in plain JS, with hover tooltips and click-to-filter (clicking a donut slice filters the expense list).
2. **Instant filtering and search:** type in the search box and the table filters as you type (debounced `fetch` to a JSON endpoint, or client-side filtering on the loaded rows). Category chips toggle on and off.
3. **Quick-add modal:** a floating "+" button opens a form without leaving the page, submitted with `fetch` and the new row animated into the list.
4. **Inline edit and undo-delete:** double-click a row to edit in place. On delete, a toast appears with "Undo" for 5 seconds before the request is committed.
5. **Budget progress bars:** a per-category monthly limit with a bar that turns green, amber and red as you approach it, plus a warning toast when you cross 80%.

### Nice to have

6. **Date-range quick picks:** buttons for Today, This Week, This Month, Last 3 Months and Custom, which update both the list and the charts.
7. **Dark/light theme toggle,** stored in `localStorage` and driven by CSS variables.
8. **Form UX:** live validation, a smart amount field with a calculator-style input (e.g. type `250+80`), and category auto-suggest from the description (type "uber" and it suggests Transport).
9. **Sortable table columns** with arrow indicators, plus keyboard shortcuts (`N` to add an expense, `/` to focus search).
10. **Export:** a "Download CSV" button, built with Python's built-in `csv` module so no new packages are needed.
11. **Animated count-up** on the summary cards, and a spending heatmap calendar (GitHub-style, colored by daily total).
12. **Recurring expenses:** mark rent or subscriptions as monthly and auto-suggest them each month.

**Constraint note:** Chart.js would make charts easier, but CLAUDE.md says no JS frameworks and no npm packages. This plan assumes hand-rolled SVG/canvas charts. If a CDN library is acceptable, the plan can be revised.

## Phase 6: Polish and quality

- **Styling:** `style.css` for global styles, `landing.css` for the landing page only, and one new CSS file per new page (no inline `<style>` tags). Make it responsive and mobile-first, with accessible contrast and focus states.
- **Error pages:** `404.html` and `403.html` extending `base.html`, via `@app.errorhandler`.
- **Security checklist:**
  - Parameterized SQL everywhere.
  - Jinja autoescape stays on.
  - Session cookie flags (`HttpOnly`, `SameSite=Lax`).
  - A simple CSRF token for POST forms, written by hand since Flask-WTF would be a new package.
- **Test run:** `pytest` across all files, and the subagent verification the Subagent Policy requires.

## Suggested build order

| Order | Work | Deliverable |
| --- | --- | --- |
| 1 | Phase 1 | DB helpers and tests |
| 2 | Phase 2 | Working signup, login and logout |
| 3 | Phase 3 | Profile with stats and filters |
| 4 | Phase 4 | Add, edit and delete expenses |
| 5 | Phase 5 (1–5) | Charts, instant search, modal, undo, budgets |
| 6 | Phase 5 (6–12) and Phase 6 | Extras, polish, security pass |

## Open questions

- Should amounts be in ₹ with Indian number formatting (e.g. ₹1,00,000)?
- Should the budget feature and recurring expenses be included, or should the scope stay on core tracking?
- Is the confirmation-page-plus-POST approach for delete acceptable?
