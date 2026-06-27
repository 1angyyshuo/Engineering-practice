"""Settings + AI-model endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from litequery.core.auth import get_current_user
from litequery.db.base import get_db
from litequery.schemas.settings import AiModelIn, SettingsIn
from litequery.services import settings as svc

router = APIRouter(prefix="/api", tags=["settings"], dependencies=[Depends(get_current_user)])


# ---- ai models ----
@router.get("/ai-models")
def list_models(db: Session = Depends(get_db)):
    return svc.list_models(db)


@router.post("/ai-models")
def create_model(body: AiModelIn, db: Session = Depends(get_db)):
    out = svc.create_model(db, name=body.name, kind=body.kind, base_url=body.base_url,
                           model_name=body.model_name, api_key=body.api_key,
                           is_default=body.is_default, is_mock=body.is_mock,
                           extra_config=body.extra_config)
    db.commit()
    return out


@router.put("/ai-models/{mid}")
def update_model(mid: int, body: AiModelIn, db: Session = Depends(get_db)):
    out = svc.update_model(db, mid, name=body.name, kind=body.kind, base_url=body.base_url,
                           model_name=body.model_name, api_key=body.api_key,
                           is_default=body.is_default, is_mock=body.is_mock,
                           extra_config=body.extra_config)
    if out is None:
        raise HTTPException(404, "模型不存在")
    db.commit()
    return out


@router.delete("/ai-models/{mid}")
def delete_model(mid: int, db: Session = Depends(get_db)):
    svc.delete_model(db, mid)
    db.commit()
    return {"success": True}


# ---- app settings ----
@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    return svc.get_settings_all(db)


@router.post("/settings")
def update_settings(body: SettingsIn, db: Session = Depends(get_db)):
    out = svc.update_settings(db, body.settings)
    db.commit()
    return out
