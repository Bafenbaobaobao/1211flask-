"""Register Flask route blueprints."""
from flask import Flask

from .assistant import assistant_bp
from .clubs import clubs_bp
from .conversations import conversations_bp
from .data import data_bp
from .events import events_bp
from .health import health_bp
from .lab4_events import lab4_events_bp
from .members import members_bp


def register_blueprints(app: Flask) -> None:
    app.register_blueprint(health_bp)
    app.register_blueprint(clubs_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(members_bp)
    app.register_blueprint(data_bp)
    app.register_blueprint(conversations_bp)
    app.register_blueprint(assistant_bp)
    app.register_blueprint(lab4_events_bp)
