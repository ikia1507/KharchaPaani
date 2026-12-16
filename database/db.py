import os
import sqlite3
from datetime import date

from flask import g
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "expense_tracker.db")

CATEGORIES = [
    ("Food", "#d97706", "utensils"),
    ("Transport", "#2563eb", "car"),
    ("Rent", "#7c3aed", "home"),
    ("Shopping", "#db2777", "bag"),
    ("Bills", "#0891b2", "receipt"),
    ("Health", "#16a34a", "heart"),
    ("Entertainment", "#9333ea", "ticket"),
    ("Other", "#64748b", "dots"),
]

PAYMENT_METHODS = ("cash", "card", "online", "unspecified")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db():
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                color TEXT,
                icon TEXT
            )
        """)

        expense_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(expenses)").fetchall()
        }
        if expense_columns and "category_id" not in expense_columns:
            conn.execute("ALTER TABLE expenses RENAME TO expenses_legacy")
            expense_columns = set()

        conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                category_id INTEGER NOT NULL REFERENCES categories(id),
                amount INTEGER NOT NULL CHECK(amount > 0),
                payment_method TEXT NOT NULL DEFAULT 'unspecified'
                    CHECK(payment_method IN ('cash', 'card', 'online', 'unspecified')),
                description TEXT,
                expense_date TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        expense_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(expenses)").fetchall()
        }
        if "payment_method" not in expense_columns:
            conn.execute("""
                ALTER TABLE expenses ADD COLUMN payment_method TEXT NOT NULL
                    DEFAULT 'unspecified'
                    CHECK(payment_method IN ('cash', 'card', 'online', 'unspecified'))
            """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                category_id INTEGER NOT NULL REFERENCES categories(id),
                monthly_limit INTEGER NOT NULL CHECK(monthly_limit > 0),
                UNIQUE(user_id, category_id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS recurring_expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                category_id INTEGER NOT NULL REFERENCES categories(id),
                amount INTEGER NOT NULL CHECK(amount > 0),
                description TEXT NOT NULL,
                day_of_month INTEGER NOT NULL CHECK(day_of_month BETWEEN 1 AND 28),
                active INTEGER NOT NULL DEFAULT 1
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_expenses_user_date
            ON expenses(user_id, expense_date)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_expenses_category
            ON expenses(category_id)
        """)

        for name, color, icon in CATEGORIES:
            exists = conn.execute(
                "SELECT 1 FROM categories WHERE user_id IS NULL AND name = ?",
                (name,),
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO categories (user_id, name, color, icon) VALUES (NULL, ?, ?, ?)",
                    (name, color, icon),
                )

        if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='expenses_legacy'"
        ).fetchone():
            legacy_rows = conn.execute("SELECT * FROM expenses_legacy").fetchall()
            for row in legacy_rows:
                category = conn.execute(
                    "SELECT id FROM categories WHERE user_id IS NULL AND name = ?",
                    (row["category"],),
                ).fetchone()
                if category:
                    conn.execute(
                        """
                        INSERT INTO expenses
                        (id, user_id, category_id, amount, description, expense_date, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, COALESCE(?, datetime('now')))
                        """,
                        (
                            row["id"],
                            row["user_id"],
                            category["id"],
                            int(round(row["amount"] * 100)),
                            row["description"],
                            row["date"],
                            row["created_at"] if "created_at" in row.keys() else None,
                        ),
                    )
            conn.execute("DROP TABLE expenses_legacy")

        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    # The connection is stored on Flask's application context and closed by
    # close_db in the teardown handler.


def seed_db():
    conn = get_db()
    try:
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return

        password_hash = generate_password_hash("demo123")
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", password_hash),
        )
        user_id = cursor.lastrowid

        sample_expenses = [
            ("Food", 5430, "Groceries"),
            ("Transport", 1875, "Bus and metro"),
            ("Rent", 120000, "Monthly rent"),
            ("Health", 3250, "Pharmacy"),
            ("Entertainment", 2800, "Movie tickets"),
            ("Shopping", 6599, "New shoes"),
            ("Bills", 15000, "Electricity bill"),
            ("Other", 4260, "Miscellaneous purchase"),
        ]
        today = date.today()
        for index, (category_name, amount, description) in enumerate(sample_expenses, 1):
            category = conn.execute(
                "SELECT id FROM categories WHERE user_id IS NULL AND name = ?",
                (category_name,),
            ).fetchone()
            day = max(1, today.day - (index % 7))
            expense_date = today.replace(day=day).isoformat()
            conn.execute(
                """
                INSERT INTO expenses
                (user_id, category_id, amount, description, expense_date)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, category["id"], amount, description, expense_date),
            )
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    # The connection is stored on Flask's application context and closed by
    # close_db in the teardown handler.


def get_user_by_email(email):
    conn = get_db()
    return conn.execute(
        "SELECT * FROM users WHERE email = ? COLLATE NOCASE",
        (email,),
    ).fetchone()


def get_user_by_id(user_id):
    conn = get_db()
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def verify_user(email, password):
    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        return None
    return user


def create_user(name, email, password):
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        (name, email, generate_password_hash(password)),
    )
    conn.commit()
    return cursor.lastrowid


def get_categories(user_id=None):
    conn = get_db()
    if user_id:
        return conn.execute(
            """
            SELECT * FROM categories
            WHERE user_id IS NULL OR user_id = ?
            ORDER BY name
            """,
            (user_id,),
        ).fetchall()
    return conn.execute(
        "SELECT * FROM categories WHERE user_id IS NULL ORDER BY name"
    ).fetchall()


def add_expense(
    user_id,
    category_id,
    amount,
    description,
    expense_date,
    payment_method="unspecified",
):
    conn = get_db()
    cursor = conn.execute(
        """
        INSERT INTO expenses
        (user_id, category_id, amount, payment_method, description, expense_date)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, category_id, amount, payment_method, description, expense_date),
    )
    conn.commit()
    return cursor.lastrowid


def get_expense(expense_id, user_id):
    conn = get_db()
    return conn.execute(
        """
        SELECT e.*, c.name AS category_name
        FROM expenses e
        JOIN categories c ON c.id = e.category_id
        WHERE e.id = ? AND e.user_id = ?
        """,
        (expense_id, user_id),
    ).fetchone()


def update_expense(
    expense_id,
    user_id,
    category_id,
    amount,
    description,
    expense_date,
    payment_method="unspecified",
):
    conn = get_db()
    cursor = conn.execute(
        """
        UPDATE expenses
        SET category_id = ?, amount = ?, payment_method = ?,
            description = ?, expense_date = ?
        WHERE id = ? AND user_id = ?
        """,
        (
            category_id,
            amount,
            payment_method,
            description,
            expense_date,
            expense_id,
            user_id,
        ),
    )
    conn.commit()
    return cursor.rowcount > 0


def delete_expense(expense_id, user_id):
    conn = get_db()
    cursor = conn.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, user_id),
    )
    conn.commit()
    return cursor.rowcount > 0


def list_expenses(
    user_id,
    date_from=None,
    date_to=None,
    category_id=None,
    min_amount=None,
    max_amount=None,
    search=None,
    sort="date_desc",
    limit=20,
    offset=0,
):
    conn = get_db()
    conditions = ["e.user_id = ?"]
    params = [user_id]

    if date_from:
        conditions.append("e.expense_date >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("e.expense_date <= ?")
        params.append(date_to)
    if category_id:
        conditions.append("e.category_id = ?")
        params.append(category_id)
    if min_amount is not None:
        conditions.append("e.amount >= ?")
        params.append(min_amount)
    if max_amount is not None:
        conditions.append("e.amount <= ?")
        params.append(max_amount)
    if search:
        conditions.append("LOWER(e.description) LIKE LOWER(?)")
        params.append(f"%{search}%")

    order_by = "e.expense_date DESC, e.id DESC"
    if sort == "date_asc":
        order_by = "e.expense_date ASC, e.id ASC"
    elif sort == "amount_desc":
        order_by = "e.amount DESC"
    elif sort == "amount_asc":
        order_by = "e.amount ASC"

    count_row = conn.execute(
        f"""
        SELECT COUNT(*) AS count
        FROM expenses e
        WHERE {' AND '.join(conditions)}
        """,
        params,
    ).fetchone()

    rows = conn.execute(
        f"""
        SELECT e.*, c.name AS category_name, c.color AS category_color
        FROM expenses e
        JOIN categories c ON c.id = e.category_id
        WHERE {' AND '.join(conditions)}
        ORDER BY {order_by}
        LIMIT ? OFFSET ?
        """,
        params + [limit, offset],
    ).fetchall()
    return rows, count_row["count"]


def sum_by_category(user_id, date_from=None, date_to=None):
    conn = get_db()
    conditions = ["e.user_id = ?"]
    params = [user_id]
    if date_from:
        conditions.append("e.expense_date >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("e.expense_date <= ?")
        params.append(date_to)
    return conn.execute(
        f"""
        SELECT c.name, c.color, SUM(e.amount) AS total
        FROM expenses e
        JOIN categories c ON c.id = e.category_id
        WHERE {' AND '.join(conditions)}
        GROUP BY c.id
        ORDER BY total DESC
        """,
        params,
    ).fetchall()


def sum_by_month(user_id, months=6):
    conn = get_db()
    return conn.execute(
        """
        SELECT substr(expense_date, 1, 7) AS month, SUM(amount) AS total
        FROM expenses
        WHERE user_id = ?
        GROUP BY substr(expense_date, 1, 7)
        ORDER BY month DESC
        LIMIT ?
        """,
        (user_id, months),
    ).fetchall()


def get_dashboard_stats(user_id):
    conn = get_db()
    today = date.today()
    current_month = today.strftime("%Y-%m")
    previous = today.replace(day=1)
    if previous.month == 1:
        previous_month = previous.replace(year=previous.year - 1, month=12).strftime("%Y-%m")
    else:
        previous_month = previous.replace(month=previous.month - 1).strftime("%Y-%m")

    current = conn.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ? AND substr(expense_date, 1, 7) = ?
        """,
        (user_id, current_month),
    ).fetchone()["total"]
    previous_total = conn.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ? AND substr(expense_date, 1, 7) = ?
        """,
        (user_id, previous_month),
    ).fetchone()["total"]
    category = conn.execute(
        """
        SELECT c.name, SUM(e.amount) AS total
        FROM expenses e JOIN categories c ON c.id = e.category_id
        WHERE e.user_id = ? AND substr(e.expense_date, 1, 7) = ?
        GROUP BY c.id
        ORDER BY total DESC
        LIMIT 1
        """,
        (user_id, current_month),
    ).fetchone()
    day_count = today.day
    return {
        "current": current,
        "previous": previous_total,
        "change": (
            round(((current - previous_total) / previous_total) * 100, 1)
            if previous_total
            else None
        ),
        "top_category": category["name"] if category else "None",
        "average_daily": round(current / day_count) if day_count else 0,
    }


def list_budgets(user_id):
    conn = get_db()
    return conn.execute(
        """
        SELECT b.*, c.name AS category_name, c.color AS category_color
        FROM budgets b
        JOIN categories c ON c.id = b.category_id
        WHERE b.user_id = ?
        ORDER BY c.name
        """,
        (user_id,),
    ).fetchall()


def upsert_budget(user_id, category_id, monthly_limit):
    conn = get_db()
    conn.execute(
        """
        INSERT INTO budgets (user_id, category_id, monthly_limit)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, category_id)
        DO UPDATE SET monthly_limit = excluded.monthly_limit
        """,
        (user_id, category_id, monthly_limit),
    )
    conn.commit()


def list_recurring_expenses(user_id):
    conn = get_db()
    return conn.execute(
        """
        SELECT r.*, c.name AS category_name
        FROM recurring_expenses r
        JOIN categories c ON c.id = r.category_id
        WHERE r.user_id = ?
        ORDER BY r.day_of_month
        """,
        (user_id,),
    ).fetchall()


def add_recurring_expense(user_id, category_id, amount, description, day):
    conn = get_db()
    conn.execute(
        """
        INSERT INTO recurring_expenses
        (user_id, category_id, amount, description, day_of_month)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, category_id, amount, description, day),
    )
    conn.commit()
