"""Runtime drink crates; TSPS DrinkCrate.Charting.js (80200dc), cache 2796."""

from api.sailing.charting_tables import ChartingTables, ChartType

LOC_CRATE = 59283


def place_crates(loc_world, tables: ChartingTables):
    """Place the crates at the authored drink-chart locations at startup."""
    for uid in tables.charts_by_type.get(ChartType.DRINK_CRATE, ()):
        interaction = tables.by_id[uid].interaction
        if interaction is None or not interaction.location:
            continue
        x, z = interaction.location
        loc_world.loc_add(x, z, 0, LOC_CRATE, 10, 0)
