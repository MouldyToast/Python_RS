"""Ava's device recovery from TSPS AvasAccumulator.plugin.js."""

from api.combat.ranged.ranged_data import load_ranged_registrations


_config = load_ranged_registrations()["ammoRecovery"]
_AVAS_RECOVERY = {
    item["id"]: group["percent"]
    for group in _config["capeGroups"]
    for item in group["items"]
}
_INTERFERING_TORSOS = {row["id"] for row in _config["interferingTorsos"]}


def avas_recovery(cape, torso):
    if cape is None or (torso is not None and torso[0] in _INTERFERING_TORSOS):
        return 0
    return _AVAS_RECOVERY.get(cape[0], 0)
