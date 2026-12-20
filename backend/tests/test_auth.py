"""Tests for login, refresh, logout, me and the login rate limit."""
from tests.conftest import TEST_PASSWORD, make_user

LOGIN = "/api/v1/auth/login"


def login(client, username="ali", password=TEST_PASSWORD):
    return client.post(LOGIN, json={"username": username, "password": password})


def test_login_and_me(client):
    make_user("ali")
    tokens = login(client).json()
    assert tokens["token_type"] == "bearer" and tokens["expires_in"] == 3600
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    assert me.json()["username"] == "ali" and me.json()["role"] == "teacher"


def test_wrong_password(client):
    make_user("ali")
    response = login(client, password="wrong")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_blocked_user_cannot_login(client):
    make_user("ali", is_active=False)
    assert login(client).status_code == 403


def test_me_requires_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    bad = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer nonsense"})
    assert bad.status_code == 401


def forget_grace_periods():
    """Simulate that the 30-second grace period has passed."""
    from app.redis_client import get_redis
    for key in get_redis().scan_iter("refresh_grace:*"):
        get_redis().delete(key)


def test_refresh_rotates_token(client):
    make_user("ali")
    old_refresh = login(client).json()["refresh_token"]
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert response.status_code == 200
    # After the grace period the old refresh token must not work a second time.
    forget_grace_periods()
    again = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert again.status_code == 401


def test_refresh_grace_period_returns_the_same_pair(client):
    make_user("ali")
    old_refresh = login(client).json()["refresh_token"]
    first = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh}).json()
    # The page reloaded before the browser saw `first`: the old token is sent again.
    second = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert second.status_code == 200
    assert second.json() == first
    # The new refresh token itself still works normally.
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]}).status_code == 200


def test_refresh_grace_period_ends_after_logout(client):
    make_user("ali")
    old_refresh = login(client).json()["refresh_token"]
    pair = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh}).json()
    client.post("/api/v1/auth/logout", json={"refresh_token": pair["refresh_token"]})
    again = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert again.status_code == 401


def test_logout_revokes_refresh_token(client):
    make_user("ali")
    refresh_token = login(client).json()["refresh_token"]
    assert client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token}).status_code == 204
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token}).status_code == 401


def test_access_token_is_not_a_refresh_token(client):
    make_user("ali")
    access = login(client).json()["access_token"]
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": access}).status_code == 401


def test_rate_limit_after_five_failures(client):
    make_user("ali")
    for _ in range(5):
        assert login(client, password="wrong").status_code == 401
    # Even the right password is refused while the limit is active.
    response = login(client)
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "too_many_requests"
