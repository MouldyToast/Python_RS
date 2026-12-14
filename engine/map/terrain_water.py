"""Water overlay IDs from TSPS TerrainWater.ts (4ced4a7)."""


def is_water_overlay_id(raw_overlay_id):
    """Terrain encodes overlay IDs plus one. Ice is land."""
    return raw_overlay_id in (6, 7, 442, 444) or 445 <= raw_overlay_id <= 625
