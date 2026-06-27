"""Create metadata tables + seed initial admin / settings."""
from __future__ import annotations

import litequery.db.models  # noqa: F401  (register models on Base.metadata)
from sqlalchemy.orm import Session

from litequery.config import get_settings
from litequery.core.security import hash_password
from litequery.db.base import Base, get_engine, get_sessionmaker, session_scope
from litequery.db.models import AppSetting, User


def init_db(seed_admin: bool = True) -> None:
    Base.metadata.create_all(get_engine())
    with session_scope() as db:
        if seed_admin:
            _seed_admin(db)
        _seed_settings(db)


def _seed_admin(db: Session) -> None:
    s = get_settings()
    existing = db.query(User).filter(User.username == s.admin_username).first()
    if existing:
        return
    db.add(User(username=s.admin_username, password_hash=hash_password(s.admin_password),
                is_admin=True))


def _seed_settings(db: Session) -> None:
    defaults = {
        "theme": "light",
        "language": "zh-CN",
    }
    for k, v in defaults.items():
        if not db.get(AppSetting, k):
            db.add(AppSetting(key=k, value=v))


if __name__ == "__main__":
    init_db()
    print(f"initialized metadata DB at {get_settings().meta_db_path}")
