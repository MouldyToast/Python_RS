from dataclasses import dataclass
from types import MappingProxyType

from engine.game.npc_world import npcs_in_range


@dataclass(frozen=True, slots=True)
class NpcUpdate:
    private_area: object
    index: int
    type_id: int
    life_id: tuple[object, int]
    cur_x: int
    cur_z: int
    last_direction: int
    moved: int
    move_dir: int
    visible_ops: int | None
    say_text: str | None
    face_index: int | None
    combat_face_target: int | None
    face_angle: tuple[int, bool] | None
    pending_face_tile: tuple[int, int] | None
    teleport_jump: bool | None
    pending_exact_move: tuple[int, int, int, int, int] | None
    anim_id: int | None
    anim_delay: int
    hitsplats: tuple
    headbar: tuple | None
    extended: bool

    def has_extended_info(self):
        return self.extended


class NpcUpdateSnapshot:
    """NPC positions, membership, and one-shot updates for observer encoding."""

    def __init__(self, npcs, zone_index):
        self._npcs = MappingProxyType({
            idx: NpcUpdate(
                private_area=npc.private_area, index=idx, type_id=npc.type_id, life_id=npc.life_id,
                cur_x=npc.cur_x, cur_z=npc.cur_z,
                last_direction=npc.last_direction, moved=npc.moved, move_dir=npc.move_dir,
                visible_ops=npc.visible_ops, say_text=npc.say_text, face_index=npc.face_index,
                combat_face_target=npc.combat_face_target,
                face_angle=npc.face_angle, pending_face_tile=npc.pending_face_tile,
                pending_exact_move=npc.pending_exact_move, teleport_jump=npc.teleport_jump,
                anim_id=npc.anim_id, anim_delay=npc.anim_delay, hitsplats=tuple(npc.hitsplats),
                headbar=tuple(npc.headbar) if npc.headbar is not None else None,
                extended=npc.has_extended_info(),
            )
            for idx, npc in npcs.items()
        })
        self._zone_index = MappingProxyType({
            key: frozenset(indices) for key, indices in zone_index.items() if indices
        })

    def get(self, index):
        return self._npcs.get(index)

    def npcs_in_range(self, x, z, level, distance, *, area=None):
        return npcs_in_range(self._npcs, self._zone_index, x, z, level, distance, area)
