from __future__ import annotations

from pydantic import BaseModel, Field


class Region(BaseModel):
    """Static metadata for a region."""

    id: int
    name: str
    coil: int
    x: float | None = Field(default=None, description="Position horizontale (0-100) pour un rendu personnalisé")
    y: float | None = Field(default=None, description="Position verticale (0-100) pour un rendu personnalisé")


class RegionState(Region):
    """Runtime state (on/off) for a region."""

    state: bool = Field(..., description="Etat courant de la LED (True = allumée)")


class RegionStateUpdate(BaseModel):
    """Payload to update a region LED."""

    state: bool = Field(..., description="Nouvelle valeur du coil (True = allumée)")
