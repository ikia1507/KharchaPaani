import sqlite3

import pytest

import database.db as db


@pytest.fixture
def app_context(tmp_path, monkeypatch):
    from flask import Flask

    test_app = Flask(__name__)
    test_app.config["TESTING"] = True
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    with test_app.app_context():
        db.init_db()
        yield test_app


def test_schema_and_foreign_key_enforcement(app_context):
    conn = db.get_db()
    tables = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    assert {"users", "categories", "expenses", "budgets", "recurring_expenses"} <= tables

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO expenses
            (user_id, category_id, amount, expense_date)
            VALUES (?, ?, ?, ?)
            """,
            (999, 1, 100, "2026-12-13"),
        )


def test_user_and_expense_helpers(app_context):
    user_id = db.create_user("Test User", "test@example.com", "password123")
    assert db.get_user_by_email("TEST@example.com")["id"] == user_id
    category = db.get_categories()[0]
    expense_id = db.add_expense(
        user_id, category["id"], 1250, "Test expense", "2026-12-13"
    )
    expense = db.get_expense(expense_id, user_id)
    assert expense["amount"] == 1250
    assert db.update_expense(
        expense_id, user_id, category["id"], 1500, "Updated", "2026-12-14"
    )
    assert db.get_expense(expense_id, user_id)["amount"] == 1500
    assert db.delete_expense(expense_id, user_id)
