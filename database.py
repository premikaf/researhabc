import os

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import URL


db = SQLAlchemy()


def mysql_url():
    return URL.create(
        "mysql+pymysql",
        username=os.getenv("MYSQL_USER", "research_pm"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "research_pm"),
        query={"charset": "utf8mb4"},
    )


def init_db(app):
    db.init_app(app)
    with app.app_context():
        db.create_all()
