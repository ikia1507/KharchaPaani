# Spec: Login And Logout

## Overview

This step implements authentication for KharchaPaani: signing in with an
existing account and signing out. Step 2 (registration) already creates
`users` rows with hashed passwords; this step verifies those credentials on
`POST /login`, establishes a signed Flask session identifying the logged-in
user, and clears that session on `GET /logout`. It does not protect any
routes (e.g. requiring login for `/profile` or `/expenses/*`) — route
protection is out of scope and belongs to the steps that implement those
pages (Step 4 onward), since `CLAUDE.md` marks those as stubs not yet
targeted by this task.

## Depends on

- Step 1 — Database setup (`users` table, `get_db()`)
- Step 2 — Registration (`get_user_by_email()`, hashed passwords via
  `generate_password_hash`)

## Routes

- `POST /login` — verify email/password, start session, redirect to
  `/` (landing) on success — public
- `GET /logout` — clear session, redirect to `/login` — public (safe no-op
  if no one is logged in)

`GET /login` already exists and is unchanged.

## Database changes

No database changes. The `users` table already stores everything needed
(`email`, `password_hash`).

## Templates

- **Create:** none
- **Modify:** `templates/login.html`
  - Change `<form method="POST" action="/login">` to
    `<form method="POST" action="{{ url_for('login') }}">` (no hardcoded
    URLs)
  - Repopulate the `email` field value on validation failure (same pattern
    already used in `register.html`)
- **Modify:** `templates/base.html`
  - Nav bar: show a "Sign out" link (`url_for('logout')`) when
    `session.user_id` is set; otherwise keep the existing "Sign in" /
    "Get started" links

## Files to change

- `app.py`
  - Set `app.secret_key` (required for Flask's signed session cookie to
    work at all) — a fixed dev-only constant, since there is no
    config/secrets mechanism in this project yet
  - Replace the `login()` stub with a view handling `GET` (render form) and
    `POST` (verify credentials, set session, redirect)
  - Replace the `logout()` stub: clear the session, `redirect(url_for("login"))`
    instead of the current placeholder string return
- `database/db.py`
  - Add a `verify_user(email, password)` helper: looks up the user by
    email, checks the password with `check_password_hash`, returns the
    user row on success or `None` on failure. Route functions must not run
    SQL or call `check_password_hash` directly.
  - Import `check_password_hash` from `werkzeug.security` (currently only
    `generate_password_hash` is imported)
- `templates/login.html` — fix hardcoded form action, repopulate email
  field
- `templates/base.html` — nav bar shows "Sign out" when logged in

## Files to create

None.

## New dependencies

No new dependencies. `flask.session` is part of Flask core; werkzeug's
`check_password_hash` is already available alongside `generate_password_hash`.

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug — verify with `check_password_hash`, never
  compare plaintext
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No DB logic inside `app.py` — all queries and hash checks live in
  `database/db.py`
- Never hardcode URLs in templates — always use `url_for()`
- On invalid credentials, re-render `login.html` with an `error` message
  and HTTP 200 — do not reveal whether the email or the password was wrong
  (single generic message, e.g. "Invalid email or password.")
- Store only `user_id` (and optionally `name`) in the session — never store
  the password or password hash in the session
- Do not add `@login_required`-style protection to `/profile` or any other
  route in this step — that belongs to the step that implements each
  protected page
- `GET`/`POST /register` and `GET`/`POST /login` must redirect an
  already-logged-in user (`session.user_id` set) to `/` instead of showing
  the form again

## Definition of done

- [ ] Logging in with the seeded demo account (`demo@spendly.com` /
      `demo123`) succeeds and redirects to `/` (landing page)
- [ ] After login, the navbar on any page shows "Sign out" instead of
      "Sign in" / "Get started"
- [ ] While logged in, visiting `/login` or `/register` redirects to `/`
      instead of showing the form
- [ ] Logging in with a correct email but wrong password re-renders
      `login.html` with a generic invalid-credentials error, HTTP 200, no
      crash
- [ ] Logging in with an email that doesn't exist shows the same generic
      error (does not leak whether the account exists)
- [ ] After a successful login, the session contains the user's id
- [ ] Visiting `/logout` clears the session and redirects to `/login`
- [ ] Visiting `/logout` when not logged in does not error — it simply
      redirects to `/login`
- [ ] `templates/login.html` has no hardcoded `/login` URL
- [ ] App starts and `GET /login` still renders correctly with no errors
