"""Per-observer NPC visibility, ordered tracking and combat target changes."""
from engine.game.npc_world import MOVE_WALK
from net.observer_updates import after_write
from net.npc_codecs import empty_update, encode_updates


MAX_HIGH_RES = 250          # client updatedNpcSlot cap; count field is 8 bits
RENDER_DISTANCE = 15


class NpcInfoState:
    """Per-player NPC tracking state. Create one per session at login."""

    def __init__(self, render_distance=RENDER_DISTANCE):
        self.render_distance = render_distance
        self.browser_replacements = None
        self.reset()

    def reset(self):
        self.high_res = []
        self.combat_targets = {}
        self.identities = {}

    def tracks(self, npc):
        return self.identities.get(npc.index) == (npc.life_id, npc.type_id)

    def encode_tick(self, player_x, player_z, player_level, npc_world, *, pending=None, browser_tick=None, area=None):
        """Build this player's NPC info payload for the current tick.

        Returns the payload and the small or large packet for this revision.
        """
        rd = self.render_distance
        in_range = npc_world.npcs_in_range(player_x, player_z,
                                           player_level, rd, area=area)
        visible = {npc.index: npc for npc in in_range}

        # Keep wire slot order. A missing entry denotes removal, including
        # teleporting NPCs that may be selected again below.
        kept = []
        tracked = []
        combat_targets = {}
        for idx in self.high_res:
            npc = visible.get(idx)
            if npc is None or not self.tracks(npc) or npc.teleport_jump is not None:
                tracked.append(None)
                continue
            kept.append(idx)
            face_index = npc.face_index
            target = npc.combat_face_target
            if target is not None:
                combat_targets[idx] = target
            if face_index is None and target != self.combat_targets.get(idx):
                face_index = target if target is not None else -1
            walk_dir = npc.move_dir if npc.moved == MOVE_WALK else None
            tracked.append((npc, face_index, walk_dir))

        additions = []
        retained = set(kept)
        for npc in in_range:
            if len(kept) >= MAX_HIGH_RES:
                break
            if npc.index in retained:
                continue
            face_index = npc.face_index
            if npc.combat_face_target is not None:
                combat_targets[npc.index] = npc.combat_face_target
                if face_index is None:
                    face_index = npc.combat_face_target
            additions.append((npc, face_index))
            kept.append(npc.index)

        packet = encode_updates(player_x, player_z, tracked, additions)
        identities = {idx: (visible[idx].life_id, visible[idx].type_id) for idx in kept}

        def commit():
            if browser_tick is not None and self.browser_replacements is not None:
                replaced = [npc.index for npc, _ in additions
                            if npc.index in self.identities and self.identities[npc.index] != identities[npc.index]]
                if replaced:
                    self.browser_replacements[browser_tick] = replaced
            self.identities = identities
            self.high_res = kept
            self.combat_targets = combat_targets

        after_write(pending, commit)
        return packet


def encode_npc_info_for(session, npc_world,
                        at_x=None, at_z=None, at_level=None, *, pending=None):
    """Convenience for game_server: returns (payload, prot) for a session.

    Falls back to the empty small packet when the session has no state yet.

    at_x/at_z/at_level: optional selection/encode anchor overriding the
    session's cur position — the ROOT-relative presence. While the player
    rides a world entity their cur coords are entity-world values; the
    root NPC selection and add-delta base must anchor at the entity's
    root position instead (capture boarding.txt tick 18: crew_woman3
    at 16 tiles from the boat root is del'd — the real game selects from
    the boat root with the same render distance). The anchor MUST equal
    the coords sent in NPC_UPDATE_ORIGIN: the client reconstructs adds
    as build_area + origin + delta, so a mismatched base displaces every
    added NPC by the disagreement.
    """
    state = getattr(session, "npc_info_state", None)
    if state is None or npc_world is None:
        return empty_update()
    browser_tick = session.player_info_state.tick_count + 1 if state.browser_replacements is not None else None
    return state.encode_tick(
        at_x if at_x is not None else session.cur_x,
        at_z if at_z is not None else session.cur_z,
        at_level if at_level is not None else session.cur_level,
        npc_world, pending=pending, browser_tick=browser_tick, area=getattr(session, "private_area", None))
