"""AI-model config + generic app settings."""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from litequery.core.security import decrypt_value, encrypt_value
from litequery.db.models import AiModel, AppSetting


def _model_out(m: AiModel, reveal_key: bool = False) -> dict:
    try:
        cfg = json.loads(m.extra_config) if m.extra_config else {}
    except Exception:
        cfg = {}
    return {
        "id": m.id, "name": m.name, "kind": m.kind, "base_url": m.base_url,
        "model_name": m.model_name, "is_default": m.is_default,
        "is_mock": m.is_mock, "extra_config": cfg,
        "has_api_key": bool(decrypt_value(m.encrypted_api_key)),
    }


def list_models(db: Session) -> list[dict]:
    return [_model_out(m) for m in db.query(AiModel).order_by(AiModel.id.asc()).all()]


def create_model(db: Session, *, name: str, kind: str, base_url: str = "",
                 model_name: str = "", api_key: str = "", is_default: bool = False,
                 is_mock: bool = False, extra_config: dict | None = None) -> dict:
    if is_default:
        _clear_default(db, kind)
    m = AiModel(
        name=name, kind=kind, base_url=base_url, model_name=model_name,
        encrypted_api_key=encrypt_value(api_key or ""), is_default=is_default,
        is_mock=is_mock,
        extra_config=json.dumps(extra_config or {}, ensure_ascii=False),
    )
    db.add(m)
    db.flush()
    return _model_out(m)


def update_model(db: Session, mid: int, **fields) -> dict | None:
    m = db.get(AiModel, mid)
    if m is None:
        return None
    if fields.get("is_default"):
        _clear_default(db, m.kind)
    for k in ("name", "kind", "base_url", "model_name", "is_default", "is_mock"):
        if k in fields and fields[k] is not None:
            setattr(m, k, fields[k])
    if "api_key" in fields and fields["api_key"]:
        m.encrypted_api_key = encrypt_value(fields["api_key"])
    if "extra_config" in fields and fields["extra_config"] is not None:
        m.extra_config = json.dumps(fields["extra_config"], ensure_ascii=False)
    db.flush()
    return _model_out(m)


def delete_model(db: Session, mid: int) -> None:
    m = db.get(AiModel, mid)
    if m:
        db.delete(m)
        db.flush()


def _clear_default(db: Session, kind: str) -> None:
    for m in db.query(AiModel).filter(AiModel.kind == kind, AiModel.is_default.is_(True)).all():
        m.is_default = False


def get_settings_all(db: Session) -> dict:
    return {s.key: s.value for s in db.query(AppSetting).all()}


def update_settings(db: Session, settings: dict) -> dict:
    for k, v in settings.items():
        s = db.get(AppSetting, k)
        if s:
            s.value = str(v)
        else:
            db.add(AppSetting(key=k, value=str(v)))
    db.flush()
    return get_settings_all(db)
