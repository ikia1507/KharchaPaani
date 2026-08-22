# Spec: Registration

## Overview

This step implements account creation for KharchaPaani. The `GET /register` route
and `register.html` template already exist and render a form, but submitting it
does nothing yet — there is no `POST /register` handler. This step wires that form
up to the `users` table created in Step 1: validating input, hashing the password
with werkzeug, enforcing a unique email, and persisting the new account. It does
not implement sessions/login — that is a separate, later step — so a successful
registration redirects the user to `/login` to sign in.

## Depends on

- Step 1 — Database setup (`database/db.py`: `get_db()`, `users` table with
  `UNIQUE` email constraint). Required and already complete.

## Routes

- `POST /register` — validate and create a new user account — public

`GET /register` already exists and is unchanged.

## Database changes

No database changes. The `users` table (`id`, `name`, `email`, `password_hash`,
`created_at`) already supports this feature as defined in `database/db.py`.

## Templates

- **Create:** none
- **Modify:** `templates/register.html`
  - Change `<form method="POST" action="/register">` to
    `<form method="POST" action="{{ url_for('register') }}">` (no hardcoded URLs)
  - Repopulate `name`/`email` field values on validation failure so the user
    doesn't retype everything after an error

## Files to change

- `app.py` — replace the `register()` stub with a view that handles `GET` (render
  form) and `POST` (validate, call `db.py` helper, redirect or re-render with
  `error`)
- `database/db.py` — add a `create_user(name, email, password)` helper that
  hashes the password and inserts the row; add a `get_user_by_email(email)`
  helper used for the duplicate-email check. Route functions must not run SQL
  directly.
- `templates/register.html` — fix hardcoded form action, repopulate fields

## Files to create

None.

## New dependencies

No new dependencies.

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No DB logic inside `app.py` — all queries live in `database/db.py`
- Never hardcode URLs in templates — always use `url_for()`
- Server-side validation required even though the form has HTML5 `required`
  attributes (name non-empty, valid-looking email, password length >= 8)
- On duplicate email, re-render `register.html` with an `error` message and
  HTTP 200 — do not raise an unhandled `IntegrityError`
- Do not implement `/login` POST handling, sessions, or `/logout` — out of
  scope for this step

## Definition of done

- [ ] Submitting the register form with valid, unique data creates a row in
      `users` with a hashed (not plaintext) password
- [ ] Submitting with an email that already exists re-renders `register.html`
      with a visible error and does not create a duplicate row
- [ ] Submitting with an empty name, invalid email, or password under 8
      characters re-renders the form with an error instead of crashing
- [ ] After a successful registration, the browser is redirected to `/login`
- [ ] `templates/register.html` has no hardcoded `/register` URL
- [ ] App starts and `GET /register` still renders correctly with no errors
