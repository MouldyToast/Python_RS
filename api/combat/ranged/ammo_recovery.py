"""Ava's device recovery from TSPS AvasAccumulator.plugin.js."""

_AVAS_RECOVERY = {
    **dict.fromkeys((10498, 17108), 60),
    **dict.fromkeys((10499, 13337, 14291, 17109, 23609, 23610), 72),
    **dict.fromkeys((21898, 21899, 22109, 22110, 24222, 27363, 27364, 27374, 27375, 27376), 80),
}
# TSPS avas-metallic-interference.json, resolved through revision-243 obj.sym.
_INTERFERING_TORSOS = {
    1101, 1107, 1109, 1111, 1113, 1115, 1119, 1121, 1123,
    1125, 1127, 2583, 2591, 2599, 2607, 2615, 2623, 2653,
    2661, 2669, 3140, 3481, 4069, 4504, 4509, 4712, 4720,
    4728, 4749, 4757, 4868, 4869, 4870, 4871, 4892, 4893,
    4894, 4895, 4916, 4917, 4918, 4919, 4964, 4965, 4966,
    4967, 4988, 4989, 4990, 4991, 21892, 22327, 24158, 27834,
    29562,
}


def avas_recovery(cape, torso):
    if cape is None or (torso is not None and torso[0] in _INTERFERING_TORSOS):
        return 0
    return _AVAS_RECOVERY.get(cape[0], 0)
