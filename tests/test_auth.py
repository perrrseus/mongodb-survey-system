import bcrypt

from .conftest import register


def test_register_success_and_password_is_hashed(client, db):
    response = register(client)
    assert response.status_code == 201
    user = db.users.find_one({"username": "Alice"})
    assert user["password_hash"] != "secret1"
    assert bcrypt.checkpw(b"secret1", user["password_hash"].encode())


def test_duplicate_username_fails(client):
    register(client)
    response = register(client)
    assert response.status_code == 409


def test_username_is_case_sensitive(client, db):
    register(client, "Alice")
    response = register(client, "alice")
    assert response.status_code == 201
    assert db.users.count_documents({}) == 2


def test_login_success(client):
    register(client)
    client.post("/api/auth/logout", json={})
    response = client.post("/api/auth/login", json={"username": "Alice", "password": "secret1"})
    assert response.status_code == 200


def test_wrong_password_fails(client):
    register(client)
    response = client.post("/api/auth/login", json={"username": "Alice", "password": "wrong"})
    assert response.status_code == 401


def test_management_requires_login(client):
    assert client.get("/api/surveys").status_code == 401

