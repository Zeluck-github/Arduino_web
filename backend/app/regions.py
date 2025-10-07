from __future__ import annotations

from functools import lru_cache
from typing import Dict, List

from .config import load_region_definitions
from .models import Region


@lru_cache
def get_regions() -> List[Region]:
    """Return the static list of regions configured for the map."""

    return [Region.model_validate(region.model_dump()) for region in load_region_definitions()]


def get_region_map() -> Dict[int, Region]:
    """Dictionary mapping region id to metadata."""

    return {region.id: region for region in get_regions()}


def get_region_by_id(region_id: int) -> Region:
    """Fetch a single region by id, raising :class:`KeyError` if missing."""

    region = get_region_map().get(region_id)
    if region is None:
        raise KeyError(f"Région inconnue: {region_id}")
    return region
