from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RegionDefinition(BaseModel):
    """Metadata describing a physical region on the Modbus-controlled map."""

    id: int
    name: str
    coil: int
    x: float | None = Field(default=None, description="Position X (0-100) pour les rendus personnalisés")
    y: float | None = Field(default=None, description="Position Y (0-100) pour les rendus personnalisés")


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_prefix="MAP_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    modbus_host: str = Field("192.168.100.10", description="Adresse IP du serveur Modbus")
    modbus_port: int = Field(502, description="Port TCP du serveur Modbus")
    coil_offset: int = Field(0, description="Adresse de départ des coils à contrôler")
    coil_count: int = Field(18, description="Nombre de coils à lire/écrire")
    poll_interval_ms: int = Field(
        2000,
        description="Période (ms) utilisé côté front pour rafraîchir l'état des LED",
    )


REGION_DATA_FILE = Path(__file__).resolve().parent / "data" / "regions.json"


@lru_cache
def load_region_definitions() -> List[RegionDefinition]:
    """Load region metadata from the bundled JSON file."""

    with REGION_DATA_FILE.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    regions = [RegionDefinition(**region) for region in data]
    coils = {region.coil for region in regions}

    if len(coils) != len(regions):
        raise ValueError("Chaque région doit être associée à un coil unique")

    return regions


@lru_cache
def get_settings() -> Settings:
    """Return the application settings (cached)."""

    return Settings()
