"""Configuració per variables d'entorn."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_JOURNALS = {"WAL", "DELETE", "TRUNCATE"}


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    password: str = ""
    seed: bool = True
    campaign: str = "La party"
    journal: str = "WAL"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "inventari.db"

    @classmethod
    def from_env(cls) -> Settings:
        journal = os.environ.get("SQLITE_JOURNAL", "WAL").strip().upper()
        if journal not in _JOURNALS:
            journal = "WAL"
        campaign = os.environ.get("CAMPAIGN_NAME", "La party").strip() or "La party"
        if len(campaign) > 60:
            campaign = campaign[:60].strip() or "La party"
        return cls(
            data_dir=Path(os.environ.get("DATA_DIR", "data")),
            password=os.environ.get("APP_PASSWORD", "").strip(),
            seed=os.environ.get("SEED", "1") != "0",
            campaign=campaign,
            journal=journal,
        )
