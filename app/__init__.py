from flask import Flask

from config import Config
from .db import init_app as init_db
from .routes import api, pages


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    init_db(app)
    app.register_blueprint(api)
    app.register_blueprint(pages)
    return app

