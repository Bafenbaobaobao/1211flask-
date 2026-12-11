"""Application factory for the Flask version of ClubMind."""
from flask import Flask
from flask_cors import CORS

from .config import Config
from .database import close_db


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure a Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["CORS_ORIGINS"],
            }
        },
    )

    from .routes import register_blueprints

    register_blueprints(app)
    app.teardown_appcontext(close_db)
    return app
