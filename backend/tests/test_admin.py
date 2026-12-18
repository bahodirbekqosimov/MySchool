"""Tests for the admin teacher-management endpoints."""

TEACHERS = "/api/v1/admin/teachers"


def test_teacher_cannot_use_admin(client, teacher_headers):
    assert client.get(TEACHERS, headers=teacher_headers).status_code == 403


def test_create_and_list_teacher(client, admin_headers):
    body = {"username": "dilnoza", "full_name": "Dilnoza K", "password": "secret123"}
    created = client.post(TEACHERS, json=body, headers=admin_headers)
    assert created.status_code == 201
    assert created.json()["role"] == "teacher" and "password" not in created.json()
    names = [user["username"] for user in client.get(TEACHERS, headers=admin_headers).json()]
    assert "dilnoza" in names
    login = client.post("/api/v1/auth/login", json={"username": "dilnoza", "password": "secret123"})
    assert login.status_code == 200


def test_duplicate_username_and_short_password(client, admin_headers):
    body = {"username": "dilnoza", "password": "secret123"}
    client.post(TEACHERS, json=body, headers=admin_headers)
    assert client.post(TEACHERS, json=body, headers=admin_headers).status_code == 409
    short = client.post(TEACHERS, json={"username": "x_user", "password": "123"}, headers=admin_headers)
    assert short.status_code == 422
    assert short.json()["error"]["code"] == "validation_error"


def test_block_teacher_revokes_access(client, admin_headers):
    teacher_id = client.post(TEACHERS, json={"username": "ali", "password": "secret123"},
                             headers=admin_headers).json()["id"]
    tokens = client.post("/api/v1/auth/login", json={"username": "ali", "password": "secret123"}).json()
    client.patch(f"{TEACHERS}/{teacher_id}", json={"is_active": False}, headers=admin_headers)
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 403
    refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refresh.status_code == 401


def test_reset_password_and_delete(client, admin_headers):
    teacher_id = client.post(TEACHERS, json={"username": "ali", "password": "secret123"},
                             headers=admin_headers).json()["id"]
    client.patch(f"{TEACHERS}/{teacher_id}", json={"password": "newpass123"}, headers=admin_headers)
    old = client.post("/api/v1/auth/login", json={"username": "ali", "password": "secret123"})
    new = client.post("/api/v1/auth/login", json={"username": "ali", "password": "newpass123"})
    assert old.status_code == 401 and new.status_code == 200
    assert client.delete(f"{TEACHERS}/{teacher_id}", headers=admin_headers).status_code == 204
    assert client.delete(f"{TEACHERS}/{teacher_id}", headers=admin_headers).status_code == 404


def test_admin_cannot_block_self(client, admin_headers):
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    response = client.patch(f"{TEACHERS}/{me['id']}", json={"is_active": False}, headers=admin_headers)
    assert response.status_code == 400
