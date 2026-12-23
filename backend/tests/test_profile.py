"""Tests for the user's own profile: name and password (/auth/me)."""
from tests.conftest import TEST_PASSWORD

ME = "/api/v1/auth/me"


def test_profile_shows_and_changes_name(client, teacher_headers):
    me = client.get(ME, headers=teacher_headers).json()
    assert me["role"] == "teacher" and "created_at" in me
    changed = client.patch(ME, json={"full_name": "Dilnoza Karimova"}, headers=teacher_headers)
    assert changed.status_code == 200 and changed.json()["full_name"] == "Dilnoza Karimova"


def test_change_password_needs_the_current_one(client):
    from tests.conftest import make_user
    make_user("teacher")
    tokens = client.post("/api/v1/auth/login", json={"username": "teacher", "password": TEST_PASSWORD}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    wrong = client.post(f"{ME}/password", json={"current_password": "nope", "new_password": "newpass123"},
                        headers=headers)
    assert wrong.status_code == 400
    right = client.post(f"{ME}/password", json={"current_password": TEST_PASSWORD, "new_password": "newpass123"},
                        headers=headers)
    assert right.status_code == 200 and right.json()["access_token"]
    old_refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert old_refresh.status_code == 401
    login = client.post("/api/v1/auth/login", json={"username": "teacher", "password": "newpass123"})
    assert login.status_code == 200
