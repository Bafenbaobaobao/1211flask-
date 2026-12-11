"""Register Flask route blueprints."""
from flask import Flask

from .clubs import clubs_bp
from .events import events_bp
from .health import health_bp
from .members import members_bp


def register_blueprints(app: Flask) -> None:
    app.register_blueprint(health_bp)
    app.register_blueprint(clubs_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(members_bp)
