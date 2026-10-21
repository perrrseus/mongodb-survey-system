import mongomock
import pytest

from app import create_app


@pytest.fixture
def mongo_client():
    client = mongomock.MongoClient(tz_aware=True)
    # Some Windows MongoDB installers define MONGODB_VERSION as a directory;
    # mongomock reads it as a semantic version during array updates.
    client._server_version = "8.0.0"
    return client


@pytest.fixture
def app(mongo_client):
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "MONGO_CLIENT": mongo_client,
            "MONGO_DB_NAME": "survey_test",
        }
    )


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    return app.extensions["mongo_client"][app.config["MONGO_DB_NAME"]]


def register(client, username="Alice", password="secret1"):
    return client.post("/api/auth/register", json={"username": username, "password": password})


def create_survey(client, **overrides):
    payload = {"title": "课程反馈", **overrides}
    response = client.post("/api/surveys", json=payload)
    assert response.status_code == 201, response.get_json()
    return response.get_json()["data"]


def add_question(client, survey_id, question):
    response = client.post(f"/api/surveys/{survey_id}/questions", json=question)
    assert response.status_code == 201, response.get_json()
    return response.get_json()["data"]


@pytest.fixture
def logged_in(client):
    register(client)
    return client

