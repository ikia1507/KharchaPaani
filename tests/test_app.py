import pytest

from app import app
from database.db import delete_expense, get_categories


@pytest.fixture
def client():
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client


def test_profile_requires_login(client):
    response = client.get("/profile")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_demo_login_and_profile(client):
    response = client.get("/login")
    assert response.status_code == 200
    with client.session_transaction() as session:
        csrf = session["csrf_token"]
    response = client.post(
        "/login",
        data={
            "email": "demo@spendly.com",
            "password": "demo123",
            "csrf_token": csrf,
        },
    )
    assert response.status_code == 302
    assert "/profile" in response.headers["Location"]
    assert client.get("/profile").status_code == 200


def test_register_duplicate_email(client):
    client.get("/register")
    with client.session_transaction() as session:
        csrf = session["csrf_token"]
    response = client.post(
        "/register",
        data={
            "name": "Demo Again",
            "email": "demo@spendly.com",
            "password": "password123",
            "confirm_password": "password123",
            "csrf_token": csrf,
        },
    )
    assert response.status_code == 200
    assert b"account with that email already exists" in response.data.lower()


def test_logout_clears_session(client):
    with client.session_transaction() as session:
        session["user_id"] = 1
    response = client.get("/logout")
    assert response.status_code == 302
    with client.session_transaction() as session:
        assert "user_id" not in session


def test_quick_add_csrf_failure_returns_json(client):
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["csrf_token"] = "expected-token"

    response = client.post(
        "/expenses/add",
        json={"amount": "5.00"},
        headers={"X-CSRF-Token": "wrong-token"},
    )

    assert response.status_code == 403
    assert response.is_json
    assert "Security token expired" in response.json["error"]


def test_quick_add_saves_payment_method(client):
    with app.app_context():
        category_id = get_categories()[0]["id"]
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["csrf_token"] = "valid-token"

    response = client.post(
        "/expenses/add",
        json={
            "amount": "115.00",
            "category_id": category_id,
            "payment_method": "cash",
            "expense_date": "2026-12-14",
            "description": "Test quick add",
        },
        headers={"X-CSRF-Token": "valid-token"},
    )

    assert response.status_code == 201
    assert response.is_json
    assert response.json["payment_method"] == "cash"
    with app.app_context():
        assert delete_expense(response.json["id"], 1)


def test_edit_and_delete_expense_use_dashboard_json_actions(client):
    with app.app_context():
        category_id = get_categories()[0]["id"]
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["csrf_token"] = "valid-token"

    add_response = client.post(
        "/expenses/add",
        json={
            "amount": "50.00",
            "category_id": category_id,
            "payment_method": "cash",
            "expense_date": "2026-12-15",
            "description": "Before edit",
        },
        headers={"X-CSRF-Token": "valid-token"},
    )
    expense_id = add_response.json["id"]

    edit_response = client.post(
        f"/expenses/{expense_id}/edit",
        json={
            "amount": "75.00",
            "category_id": category_id,
            "payment_method": "card",
            "expense_date": "2026-12-16",
            "description": "After edit",
        },
        headers={"X-CSRF-Token": "valid-token"},
    )
    assert edit_response.status_code == 200
    assert edit_response.json["success"] is True

    delete_response = client.post(
        f"/expenses/{expense_id}/delete",
        json={},
        headers={"X-CSRF-Token": "valid-token"},
    )
    assert delete_response.status_code == 200
    assert delete_response.json["success"] is True
