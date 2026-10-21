from flask import current_app
from pymongo import ASCENDING, MongoClient


def init_app(app):
    client = app.config.get("MONGO_CLIENT")
    if client is None:
        client = MongoClient(app.config["MONGO_URI"], connect=False)
    app.extensions["mongo_client"] = client


def get_db():
    return current_app.extensions["mongo_client"][current_app.config["MONGO_DB_NAME"]]


def create_indexes(db=None):
    if db is None:
        db = get_db()
    db.users.create_index([("username", ASCENDING)], unique=True, name="username_unique")
    db.surveys.create_index([("public_id", ASCENDING)], unique=True, name="public_id_unique")
    db.surveys.create_index([("creator_id", ASCENDING)], name="creator_id")
    db.responses.create_index([("survey_id", ASCENDING)], name="survey_id")
    db.responses.create_index(
        [("survey_id", ASCENDING), ("respondent_id", ASCENDING)],
        name="survey_respondent",
    )

