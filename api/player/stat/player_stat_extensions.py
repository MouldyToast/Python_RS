from api.player.player import Player


def stat(player: Player, stat_id: int) -> int:
    return player.stat_map.get_current_level(stat_id) & 0xFF


def stat_base(player: Player, stat_id: int) -> int:
    return player.stat_map.get_base_level(stat_id) & 0xFF
