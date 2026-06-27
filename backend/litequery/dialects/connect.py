"""Build ConnectParams from a stored DataSource model."""
from __future__ import annotations

from litequery.core.security import decrypt_value
from litequery.dialects.base import ConnectParams
from litequery.db.models import DataSource


def connect_params_for(ds: DataSource, password: str | None = None) -> ConnectParams:
    """Decrypt the stored credential and return a ConnectParams."""
    pwd = password if password is not None else decrypt_value(ds.encrypted_password)
    return ConnectParams(
        db_type=ds.type,
        host=ds.host or "",
        port=ds.port or 0,
        db_name=ds.db_name or "",
        file_path=ds.file_path or "",
        username=ds.username or "",
        password=pwd or "",
        read_only=True if ds.read_only is None else bool(ds.read_only),
    )
