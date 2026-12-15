"""Runtime hint markers; TSPS Markers.Charting.js (80200dc), cache 2796."""

from api.sailing.charting_tables import ChartingTables, ChartType

LOC_MARKER = {
    ChartType.SPYGLASS: 59281,
    ChartType.CURRENT_DUCK: 59282,
}
SHAPE_CENTREPIECE = 10


def place_markers(loc_world, tables: ChartingTables):
    """Place only authored spyglass and current duck markers, once at startup."""
    for chart_type, loc_id in LOC_MARKER.items():
        for uid in tables.charts_by_type.get(chart_type, ()):
            interaction = tables.by_id[uid].interaction
            if interaction is None or not interaction.marker:
                continue
            x, z = interaction.location
            loc_world.loc_add(x, z, 0, loc_id, SHAPE_CENTREPIECE, 0)
