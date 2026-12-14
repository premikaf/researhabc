import os
import secrets

from flask import Flask, abort, request, session
from sqlalchemy.engine import make_url

from database import create_tables, db, mysql_url
from models import DOCUMENT_TYPES, PROJECT_STATUSES, TASK_STATUSES
from routes import csrf_from_session, main

def configure_app(app, config=None):
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=8 * 1024 * 1024 + 256 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    app.config.update(config or {})
    app.config.setdefault("SQLALCHEMY_DATABASE_URI", mysql_url())
    uri = make_url(app.config["SQLALCHEMY_DATABASE_URI"])
    if uri.get_backend_name() == "mysql":
        app.config.setdefault("SQLALCHEMY_ENGINE_OPTIONS", {
            "pool_pre_ping": True,
            "pool_recycle": 1800,
        })
    db.init_app(app)
    app.register_blueprint(main)

    @app.context_processor
    def template_values():
        return {
            "csrf_token": csrf_from_session(),
            "project_statuses": PROJECT_STATUSES,
            "task_statuses": TASK_STATUSES,
            "document_types": DOCUMENT_TYPES,
        }

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            expected = session.get("_csrf")
            token = request.headers.get("X-CSRF-Token") or request.form.get("_csrf", "")
            if not expected or not token.isascii() or not secrets.compare_digest(expected, token):
                abort(400, description="กรุณาโหลดหน้าใหม่ก่อนบันทึกข้อมูล")

    @app.errorhandler(413)
    def upload_too_large(error):
        return "ขนาดคำขอเกินกำหนด กรุณาเลือกไฟล์ไม่เกิน 8 MiB", 413


def create_app(config=None):
    app = Flask(__name__)
    configure_app(app, config)
    create_tables(app)
    return app


app = Flask(__name__)
configure_app(app)


if __name__ == "__main__":
    create_tables(app)
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")))
