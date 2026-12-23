"""Tests for account management: the superadmin, admins and the teachers they create."""
from tests.conftest import ROLE_ADMIN, make_user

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


USERS = "/api/v1/admin/users"


def test_superadmin_creates_admins_and_sees_everyone(client, superadmin_headers):
    admin = client.post(USERS, json={"username": "aziza", "password": "secret123", "role": "admin"},
                        headers=superadmin_headers)
    assert admin.status_code == 201 and admin.json()["role"] == "admin"
    assert admin.json()["created_by_username"] == "myschool"
    client.post(USERS, json={"username": "ali", "password": "secret123"}, headers=superadmin_headers)
    listed = client.get(USERS, headers=superadmin_headers).json()
    assert [(user["username"], user["role"]) for user in listed] == [("aziza", "admin"), ("ali", "teacher")]
    admins = client.get(f"{USERS}?role=admin", headers=superadmin_headers).json()
    assert [user["username"] for user in admins] == ["aziza"]


def test_admin_sees_and_manages_only_own_teachers(client, admin_headers):
    other_admin = make_user("other", role=ROLE_ADMIN)
    foreign = make_user("foreign", created_by_id=other_admin.id)
    mine = client.post(USERS, json={"username": "mine", "password": "secret123"}, headers=admin_headers).json()
    assert client.post(USERS, json={"username": "new_admin", "password": "secret123", "role": "admin"},
                       headers=admin_headers).status_code == 403
    assert [user["username"] for user in client.get(USERS, headers=admin_headers).json()] == ["mine"]
    for user_id in (foreign.id, other_admin.id):
        assert client.patch(f"{USERS}/{user_id}", json={"full_name": "X"}, headers=admin_headers).status_code == 404
        assert client.delete(f"{USERS}/{user_id}", headers=admin_headers).status_code == 404
    assert client.patch(f"{USERS}/{mine['id']}", json={"role": "admin"}, headers=admin_headers).status_code == 403
    assert client.delete(f"{USERS}/{mine['id']}", headers=admin_headers).status_code == 204


def test_superadmin_manages_admins_and_their_teachers(client, superadmin_headers):
    admin = make_user("aziza", role=ROLE_ADMIN)
    teacher = make_user("ali", created_by_id=admin.id)
    by_admin = client.get(f"{USERS}?created_by={admin.id}", headers=superadmin_headers).json()
    assert [user["username"] for user in by_admin] == ["ali"]
    promoted = client.patch(f"{USERS}/{teacher.id}", json={"role": "admin"}, headers=superadmin_headers)
    assert promoted.json()["role"] == "admin"
    assert client.delete(f"{USERS}/{admin.id}", headers=superadmin_headers).status_code == 204
    left = client.get(USERS, headers=superadmin_headers).json()
    assert [(user["username"], user["created_by_id"]) for user in left] == [("ali", None)]
    me = client.get("/api/v1/auth/me", headers=superadmin_headers).json()
    assert client.delete(f"{USERS}/{me['id']}", headers=superadmin_headers).status_code == 400
