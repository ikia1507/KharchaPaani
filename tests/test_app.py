import pytest

from app import app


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
