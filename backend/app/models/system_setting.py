"""Key-value system settings for admin-configurable application policies."""

from datetime import datetime, timezone

from . import db


class SystemSetting(db.Model):
    __tablename__ = "system_settings"

    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.String(255), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    @classmethod
    def get_bool(cls, key: str, default: bool = True) -> bool:
        setting = db.session.get(cls, key)
        if setting is None:
            return default
        return setting.value.strip().lower() in {"1", "true", "yes", "on"}

    @classmethod
    def set_value(cls, key: str, value: str) -> None:
        setting = db.session.get(cls, key)
        if setting is None:
            setting = cls(key=key, value=str(value))
            db.session.add(setting)
        else:
            setting.value = str(value)
