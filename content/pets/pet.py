import logging
import random
from dataclasses import dataclass
from functools import partial
from typing import Union

from engine.game.npc_display import face_entity
from api.config.refs import components
from api.script.script_dsl import on_overlay_button
from content.pets.pet_defs import PetDef
from engine.events.event_bus import PluginScript
from engine.interact.interaction_state import NpcTarget

logger = logging.getLogger("rsprox.content.pets")

TELEPORT_DISTANCE = 15


@dataclass
class PetState:
    form: PetDef | None = None
    target: NpcTarget | None = None
    varp_pending: bool = False


def _pet(session) -> PetState:
    st = getattr(session, "_pet", None)
    if st is None:
        st = session._pet = PetState()
    return st


def _set_follower_varp(session, npc_slot_index: int):
    from api.config.refs import varps

    pv = getattr(session, "varps", session)
    pv.set_varp(varps.follower_npc, npc_slot_index)


def _follower(session, server):
    state = _pet(session)
    if state.target is None:
        return None
    npc = state.target.resolve(server.npc_world)
    if npc is None:
        state.target = None
        _set_follower_varp(session, 0)
    return npc


# ── Spawn placement ──────────────────────────────────────────────────

# Face-angle octant → (dx, dz) offset.  Jagex face angles: 0=S, 512=W,
# 1024=N, 1536=E.  Octant 0=S, 1=SW, 2=W, 3=NW, 4=N, 5=NE, 6=E, 7=SE.
_DIR_DX = (0, -1, -1, -1, 0, 1, 1,  1)
_DIR_DZ = (-1, -1,  0,  1, 1, 1, 0, -1)


def _adjacent_spawn_tile(session, collision, behind=False):
    """Pick a walkable tile adjacent to the player for pet placement.

    behind=False → in front of the player (drop).
    behind=True  → behind the player (login restore / teleport).

    Tries the preferred direction first, then rotates through all 8
    adjacent tiles.  Falls back to the player's tile if every adjacent
    tile is collision-blocked (e.g. single-tile island).
    """
    from engine.game.step_validator import can_travel

    pi = getattr(session, "player_info_state", None)
    angle = pi.active_face_angle if pi is not None else 0

    # Bucket the continuous angle into one of 8 octants.
    octant = ((angle + 128) // 256) % 8
    if behind:
        octant = (octant + 4) % 8          # flip 180°

    level = getattr(session, "cur_level", 0)
    px, pz = session.cur_x, session.cur_z

    for i in range(8):
        d = (octant + i) % 8
        dx, dz = _DIR_DX[d], _DIR_DZ[d]
        if collision is not None:
            if not can_travel(collision, level, px, pz, dx, dz, size=1):
                continue
        return (px + dx, pz + dz)

    # Every adjacent tile blocked — fall back to player's tile.
    return (px, pz)


def _face_toward_owner(npc, session):
    """Set the NPC's first-add direction toward the player so the
    NPC_INFO 3-bit facing already points at the owner.  Without this
    the NPC briefly faces south (DEFAULT_ADD_DIRECTION = 6) before the
    FACE_PATHINGENTITY extended-info lock takes effect one frame later."""
    from engine.game.npc_world import DIR_OPCODE, DEFAULT_ADD_DIRECTION
    dx = session.cur_x - npc.cur_x
    dz = session.cur_z - npc.cur_z
    # Clamp to unit direction
    if dx > 0: dx = 1
    elif dx < 0: dx = -1
    if dz > 0: dz = 1
    elif dz < 0: dz = -1
    if dx == 0 and dz == 0:
        return  # same tile — keep whatever direction was set
    npc.last_direction = DIR_OPCODE.get((dx, dz), DEFAULT_ADD_DIRECTION)


def _spawn_follower(npc_world, session, npc_id, x, z, level):
    npc = npc_world.spawn(npc_id, x, z, level, stationary=True)
    if npc is None:
        return None
    face_entity(npc, getattr(session, "player_index", 0))
    _face_toward_owner(npc, session)
    return npc


def _spawn_beside_owner(world, session, npc_id, *, behind=True):
    x, z = _adjacent_spawn_tile(session, world.collision, behind=behind)
    return _spawn_follower(world, session, npc_id, x, z, getattr(session, "cur_level", 0))


def _apply_pet_state(session, pet_def, npc, *, defer_varp=False):
    target = NpcTarget(npc) if npc is not None else None
    session._pet = PetState(pet_def, target, defer_varp)
    if not defer_varp:
        _set_follower_varp(session, npc.index if npc is not None else 0)


def _replace_follower(session, server, old_npc, new_def, msg="Your pet transforms!"):
    from api.player_output.ui_api import mes

    new_npc = _spawn_follower(
        server.npc_world, session, new_def.npc_id,
        old_npc.cur_x, old_npc.cur_z, old_npc.level)
    if new_npc is None:
        logger.error(f"[{session.username}] pet replace spawn failed "
                     f"for npc {new_def.npc_id}")
        return False

    server.npc_world.delete(old_npc)
    pi = getattr(session, "player_info_state", None)
    if pi is not None:
        pi.set_face_entity(-1)
    _apply_pet_state(session, new_def, new_npc)
    mes(session, msg)
    logger.info(f"[{session.username}] pet → "
                f"{new_def.display_name} (npc {new_def.npc_id})")
    return True


def summon_pet(session, server, pet_def, slot: int):
    from engine.game.inv import _get_inv, inv_remove, inv_send
    from api.player_output.ui_api import mes

    if _pet(session).form is not None:
        mes(session, "You already have a follower.")
        return

    inv = _get_inv(session)
    if not inv.matches(slot, pet_def.item_id):
        return

    npc = _spawn_beside_owner(server.npc_world, session, pet_def.npc_id, behind=False)
    if npc is None:
        return

    inv_remove(inv, pet_def.item_id, slot=slot)
    inv_send(session, inv)
    _apply_pet_state(session, pet_def, npc)
    mes(session, "You drop your pet and it begins to follow you.")
    logger.info(f"[{session.username}] summoned pet "
                f"{pet_def.display_name} (npc {pet_def.npc_id}, "
                f"slot {npc.index})")


def pickup_pet(session, server, npc):
    """Despawn follower NPC, return item to inventory, clear varp."""
    from engine.game.inv import _get_inv, inv_add, inv_send
    from api.player_output.ui_api import mes

    st = _pet(session)
    if npc is None or _follower(session, server) is not npc:
        return

    inv = _get_inv(session)
    added = inv_add(inv, server, st.form.item_id, 1)
    if not added:
        mes(session, "You don't have enough inventory space.")
        return

    # Despawn the follower permanently (no respawn)
    server.npc_world.delete(npc)
    inv_send(session, inv)

    # Clear the player's face lock — the interaction dispatcher set it
    # to the now-deleted NPC index; without this the client defaults to
    # angle 0 (south).
    pi = getattr(session, "player_info_state", None)
    if pi is not None:
        pi.set_face_entity(-1)

    display = npc.name if npc.defn else f"npc_{npc.type_id}"
    logger.info(f"[{session.username}] picked up pet {display}")

    session._pet = PetState()
    _set_follower_varp(session, 0)


def call_follower(session, server):
    """Teleport the follower NPC to the player's tile."""
    from api.player_output.ui_api import mes

    npc = _follower(session, server)
    if npc is None:
        mes(session, "You do not have a follower.")
        return

    _recall_follower(session, server.npc_world, npc)


def _recall_follower(session, world, npc):
    replacement = _spawn_beside_owner(world, session, npc.type_id)
    if replacement is None:
        return
    world.delete(npc)
    _apply_pet_state(session, _pet(session).form, replacement)


def metamorphose(session, server, npc):
    """Cycle the pet to the next unlocked form in its metamorph group."""
    from content.pets.pet_defs import (
        next_unlocked_metamorph, BY_ITEM_SYM, BY_NPC_ID
    )
    from api.player_output.ui_api import mes

    st = _pet(session)
    if npc is None or _follower(session, server) is not npc or not st.form.metamorph_group:
        return

    next_item = next_unlocked_metamorph(
        st.form.item, st.form.metamorph_group, session)
    if next_item is None:
        mes(session, "You haven't unlocked any other forms.")
        return
    next_def = BY_ITEM_SYM.get(next_item)
    if next_def is None:
        return

    _replace_follower(session, server, npc, next_def, "Your pet morphs!")


def dismiss_pet(session, server):
    npc = _follower(session, server)
    if npc is not None:
        server.npc_world.delete(npc)
        _pet(session).target = None
        _set_follower_varp(session, 0)


def process_follower(session, server):
    st = _pet(session)
    npc = _follower(session, server)
    if st.varp_pending:
        _set_follower_varp(session, npc.index if npc is not None else 0)
        st.varp_pending = False
    if npc is None:
        return

    dx_abs = abs(npc.cur_x - session.cur_x)
    dz_abs = abs(npc.cur_z - session.cur_z)
    dist = max(dx_abs, dz_abs)  # Chebyshev distance

    if dist <= 1:
        return  # Already adjacent or on same tile, no movement needed

    if dist > TELEPORT_DISTANCE:
        _recall_follower(session, server.npc_world, npc)
        return

    # One validated step toward owner
    collision = server.npc_world.collision
    if collision is None:
        return
    from engine.game.step_factory import validated_step
    step = validated_step(
        collision, npc.level, npc.cur_x, npc.cur_z,
        session.cur_x, session.cur_z,
        size=npc.size,
    )
    if step is not None:
        server.npc_world.step_npc(
            npc, step[0] - npc.cur_x, step[1] - npc.cur_z)


def save_pet_state(session) -> dict:
    """Return the pet segment for the save dict."""
    st = _pet(session)
    if st.form is not None:
        return {"active_pet_item": st.form.item}
    return {}


def load_pet_state(session, server, data: dict):
    """Restore the pet from saved data (called during login)."""
    from content.pets.pet_defs import BY_ITEM_SYM
    item_sym = data.get("active_pet_item")
    if not item_sym:
        return
    pet_def = BY_ITEM_SYM.get(item_sym)
    if pet_def is None:
        logger.warning(f"[{session.username}] saved pet item "
                       f"'{item_sym}' not found in pet_defs")
        return
    npc = _spawn_beside_owner(server.npc_world, session, pet_def.npc_id)
    # Saved varps are restored after player_login, so publish the slot on the first tick.
    _apply_pet_state(session, pet_def, npc, defer_varp=True)
    if npc is None:
        return
    logger.info(f"[{session.username}] restored pet "
                f"{pet_def.display_name} from save (varp deferred)")


# ── Cheat: unlock all metamorphoses ───────────────────────────────────

def _register_pet_commands():
    from api.cheat.commands import command

    @command("petunlockall", help="Unlock all pet metamorph variants.")
    def cmd_petunlockall(session, server, args):
        from content.pets.pet_defs import MORPH_UNLOCK_VARBITS
        from api.player_output.ui_api import mes

        pv = getattr(session, "varps", session)
        count = 0
        for item_sym, varbit_id in MORPH_UNLOCK_VARBITS.items():
            if pv.get_varbit(varbit_id) == 0:
                pv.set_varbit(varbit_id, 1)
                count += 1
        if count > 0:
            pv.flush_changed()
        mes(session, f"Unlocked {count} metamorph variant(s) "
                     f"({len(MORPH_UNLOCK_VARBITS)} total).")
        logger.info(f"[{session.username}] ::petunlockall — "
                    f"set {count} varbits")

_register_pet_commands()


# ── Use morph item on follower NPC ────────────────────────────────────

def _handle_morph_item(session, server, npc, info):
    """Handle OPNPCT (use item on NPC) for pet morphing.

    Two paths:
    1. Morph unlock items (ToA/muspah/araxxor) — consumed, sets varbits.
    2. Skilling pet resources (ore/log/talisman/seed) — NOT consumed,
       directly transforms the pet to the matching variant.
    """
    from content.pets.pet_defs import (
        MORPH_ITEMS, SKILLING_PET_TRANSFORMS, BY_ITEM_SYM
    )
    from engine.game.inv import _get_inv, inv_send
    from api.player_output.ui_api import mes

    obj_id = info.get("obj", -1)

    # Must be the player's active follower
    st = _pet(session)
    if npc is None or _follower(session, server) is not npc:
        return  # not our pet — don't consume the event

    # ── Path 1: morph unlock items (consumed) ────────────────────
    morph_entry = MORPH_ITEMS.get(obj_id)
    if morph_entry is not None:
        target_group, varbit_ids = morph_entry

        if st.form.metamorph_group != target_group:
            mes(session, "Nothing interesting happens.")
            return

        pv = getattr(session, "varps", session)
        if all(pv.get_varbit(vb) == 1 for vb in varbit_ids):
            mes(session, "You have already unlocked this metamorphosis.")
            return

        # Consume the item
        inv = _get_inv(session)
        slot = info.get("sub", -1)
        if slot < 0 or slot >= len(inv) or inv[slot] is None:
            return
        item_id, count = inv[slot]
        if item_id != obj_id:
            return
        if count <= 1:
            inv[slot] = None
        else:
            inv[slot] = (item_id, count - 1)
        inv_send(session, inv)

        for vb in varbit_ids:
            pv.set_varbit(vb, 1)
        pv.flush_changed()

        mes(session, "You unlock a new metamorphosis for your pet.")
        logger.info(f"[{session.username}] morph item {obj_id} on "
                    f"pet {npc.type_id} — unlocked varbits {varbit_ids}")
        return

    # ── Path 2: skilling pet resource transform (NOT consumed) ───
    target_sym = SKILLING_PET_TRANSFORMS.get(obj_id)
    if target_sym is None:
        return  # not a morph item or resource — ignore

    target_def = BY_ITEM_SYM.get(target_sym)
    if target_def is None:
        return

    # The target variant must be in this pet's metamorph group
    if not st.form.metamorph_group or target_def.metamorph_group != st.form.metamorph_group:
        mes(session, "Nothing interesting happens.")
        return

    # Already in this form?
    if st.form.item == target_sym:
        mes(session, "Your pet already looks like that.")
        return

    _replace_follower(session, server, npc, target_def)


# ── Deferred: activity-based pet transforms ───────────────────────────
# These transforms are triggered by skill activities, not OPNPCT.
# Each needs a hook in the respective skill plugin that calls
# _do_resource_transform(session, server, target_sym) when the
# activity occurs while the player has the matching pet out.
#
# TODO(hunter):      chinchompa recolor — on catch, check pet group enum_1689
# TODO(woodcutting): beaver pheasant/fox — forestry event, pet group enum_3754
# TODO(runecrafting): rift guardian astral — craft at astral altar, pet group enum_1690
# TODO(runecrafting): rift guardian gotr — Guardians of the Rift, pet group enum_1690

def _do_resource_transform(session, server, target_sym):
    """Shared helper for activity-based pet transforms.
    Called from skill plugins when an activity should transform
    the active pet (e.g. catching a chinchompa). Does NOT consume
    any item — the activity itself is the trigger."""
    from content.pets.pet_defs import BY_ITEM_SYM

    target_def = BY_ITEM_SYM.get(target_sym)
    if target_def is None:
        return False

    st = _pet(session)
    npc = _follower(session, server)
    if npc is None:
        return False

    # Must be the right metamorph group
    if not st.form.metamorph_group or target_def.metamorph_group != st.form.metamorph_group:
        return False

    # Already this form
    if st.form.item == target_sym:
        return False

    return _replace_follower(session, server, npc, target_def)


# ── Skilling pet drop roll ────────────────────────────────────────────

def _owns_pet(session, pet_item_id: int) -> bool:
    """True if the player already owns this pet — in inventory, bank,
    or as the currently active follower.  Checks all metamorph variants
    in the same group (recoloured golem counts as owning Rock Golem)."""
    from engine.game.inv import _get_inv, get_inv, inv_has, INV_BANK

    st = _pet(session)
    active_item_id = st.form.item_id if st.form else None
    if active_item_id == pet_item_id:
        return True

    inv = _get_inv(session)
    if inv_has(inv, pet_item_id):
        return True

    bank = get_inv(session, INV_BANK)
    if inv_has(bank, pet_item_id):
        return True

    # Check ALL variant item IDs in this pet's metamorph group.
    from content.pets.pet_defs import BY_ITEM_ID
    base_def = BY_ITEM_ID.get(pet_item_id)
    if base_def and base_def.metamorph_group:
        from content.pets.pet_defs import METAMORPH_GROUPS, BY_ITEM_SYM
        for variant_sym in METAMORPH_GROUPS.get(
                base_def.metamorph_group, ()):
            vd = BY_ITEM_SYM.get(variant_sym)
            if vd is None or vd.item_id == pet_item_id:
                continue
            if (active_item_id == vd.item_id
                    or inv_has(inv, vd.item_id)
                    or inv_has(bank, vd.item_id)):
                return True
    return False


def award_pet_item(session, server, pet_item_id: int) -> str | None:
    """Award a pet to the player via the standard OSRS flow.

    Handles the own-check, follower spawn, inventory fallback, and
    loss message sequence.  Called by both try_skilling_pet (after
    the random roll succeeds) and content.drops.loot_delivery (when
    a tertiary boss-pet item drops).

    Returns a result tag for the caller's log line:
        "already_owned" — player already has this pet (or a variant)
        "spawned"       — pet spawned as follower
        "inventory"     — pet added to inventory (follower was out)
        "lost"          — follower out + inventory full
        None            — pet_item_id not in BY_ITEM_ID (not a pet)
    """
    from content.pets.pet_defs import BY_ITEM_ID
    from api.player_output.ui_api import mes

    pet_def = BY_ITEM_ID.get(pet_item_id)
    if pet_def is None:
        return None

    # ── Already owned? ──────────────────────────────────────────
    if _owns_pet(session, pet_item_id):
        mes(session, "You have a funny feeling like you would "
                     "have been followed...")
        return "already_owned"

    # ── No follower out → spawn as follower ─────────────────────
    if _pet(session).form is None:
        npc = _spawn_beside_owner(server.npc_world, session, pet_def.npc_id)
        if npc is not None:
            _apply_pet_state(session, pet_def, npc)
            mes(session, "You have a funny feeling like you're "
                         "being followed.")
            return "spawned"

    # ── Follower out → try inventory ────────────────────────────
    from engine.game.inv import _get_inv, inv_add, inv_send
    inv = _get_inv(session)
    if inv_add(inv, server, pet_item_id, 1):
        inv_send(session, inv)
        mes(session, "You feel something weird sneaking into "
                     "your backpack.")
        return "inventory"

    # ── Inventory full + follower out → lost ────────────────────
    mes(session, "You feel something weird sneaking into your "
                 "backpack.")
    mes(session, "Your inventory is too full to hold the pet.")
    return "lost"


def try_skilling_pet(session, server,
                     skill_id: int, key: Union[int, str],
                     *, override_denominator: int = 0) -> bool:
    """Roll for a skilling pet.  One line per skill plugin.

    key: product obj_id (int) for gathering skills,
         action/target name (str) for others.
         Must match a (skill_id, key) entry in pet_skilling_defs.CHANCES.
    override_denominator: if > 0, bypass the formula entirely.

    Returns True if the pet was awarded (or the already-owned message
    was shown).
    """
    from content.pets.pet_skilling_defs import CHANCES, PET_DEFS, XP_200M_CENTI

    chance = CHANCES.get((skill_id, key))
    if chance is None:
        return False

    pet_info = PET_DEFS.get(skill_id)
    if pet_info is None:
        return False

    # ── Compute the denominator ──────────────────────────────────
    if override_denominator > 0:
        denom = override_denominator
    elif chance.flat:
        base = chance.base_chance
        if not chance.flat_no_200m:
            stats = getattr(session, "stats", None)
            if stats and skill_id in stats:
                if stats[skill_id][1] >= XP_200M_CENTI:
                    base = max(1, base // 15)
        denom = max(1, base)
    else:
        stats = getattr(session, "stats", None)
        if stats is None or skill_id not in stats:
            return False
        base_level = min(stats[skill_id][0], 99)
        base = chance.base_chance
        if stats[skill_id][1] >= XP_200M_CENTI:
            base = max(1, base // 15)
        denom = max(1, base - (base_level * 25))

    # ── Roll ─────────────────────────────────────────────────────
    if random.randint(1, denom) != 1:
        return False

    # ── Success — delegate to the shared award helper ────────────
    result = award_pet_item(session, server, pet_info.item_id)
    if result is None:
        return False

    tag = f"({key}, 1/{denom})"
    from content.pets.pet_defs import BY_ITEM_ID
    pd = BY_ITEM_ID.get(pet_info.item_id)
    name = pd.display_name if pd else ""

    if result == "already_owned":
        logger.info(f"[{session.username}] skilling pet roll hit "
                    f"{tag} but already owned item {pet_info.item_id}")
    elif result == "spawned":
        logger.info(f"[{session.username}] skilling pet "
                    f"{name} spawned {tag}")
    elif result == "inventory":
        logger.info(f"[{session.username}] skilling pet "
                    f"{name} to inv {tag}")
    elif result == "lost":
        logger.warning(f"[{session.username}] skilling pet "
                       f"{name} LOST — inv full {tag}")
    return True


def try_soup_port_task(session, server, sailing_level: int) -> bool:
    """Convenience: Soup port-task pet roll with level scaling.
    1 / (6000 - (2850/98) * (level - 1))."""
    lvl = max(1, min(sailing_level, 99))
    denom = max(1, int(6000 - (2850 / 98) * (lvl - 1)))
    return try_skilling_pet(session, server, 23, "port_task",
                            override_denominator=denom)


# ── PluginScript ───────────────────────────────────────────────────────

class PetScript(PluginScript):
    def startup(self, bus, server):
        from content.pets.pet_defs import PET_DEFS, BY_ITEM_ID, BY_NPC_ID
        self.server = server

        # ── held_op5 intercept: summon pet instead of dropping ──────
        for pd in PET_DEFS:
            _item_id = pd.item_id
            _pd = pd

            def _on_drop(session, slot, obj_id, op, _def=_pd, **_):
                summon_pet(session, self.server, _def, slot)

            bus.subscribe(f"held_op5", _item_id, _on_drop)

        # ── OPNPC: pick-up and metamorphosis per follower NPC ───────
        for pd in PET_DEFS:
            _npc_id = pd.npc_id
            _pickup_op = pd.pickup_op

            def _on_pickup(session, npc, _nid=_npc_id, **_):
                pickup_pet(session, self.server, npc)

            bus.subscribe_if_absent(
                f"npc_op{_pickup_op}", _npc_id, _on_pickup)

            # Metamorphosis (if the pet has it)
            if pd.metamorph_group:
                # The metamorph op is whichever op is NOT pick-up
                # and is labeled "Metamorphosis" or "Metamorph".
                # If pickup is op3, metamorph is op4; if pickup is
                # op4, metamorph is op3.
                _meta_op = 4 if _pickup_op == 3 else 3

                def _on_meta(session, npc, **_):
                    metamorphose(session, self.server, npc)

                bus.subscribe_if_absent(
                    f"npc_op{_meta_op}", _npc_id, _on_meta)

        on_overlay_button(bus, components.wornitems_call_follower, partial(call_follower, server=server))
        bus.subscribe_unbound("player_tick", self._on_tick)
        bus.subscribe_unbound("player_death_finish", self._on_death)
        bus.subscribe_unbound("session_logout", self._on_logout)

        pr = getattr(server, "persistence_registry", None)
        if pr is not None:
            pr.register(PetPersistence())

        # ── Login restore: re-summon pet from save data ─────────────
        bus.subscribe_unbound("player_login", self._on_login)

        # ── OPNPCT: use morph item on follower NPC ─────────────────
        from content.pets.pet_defs import MORPH_ITEMS
        inv_component = (149 << 16) | 0   # inventory:items
        def _on_use_item_on_npc(session, npc=None, info=None, **_):
            if npc is None or info is None:
                return
            _handle_morph_item(session, self.server, npc, info)

        bus.subscribe("npc_t", inv_component, _on_use_item_on_npc)

        logger.info(f"PetScript ready: {len(PET_DEFS)} pet defs, "
                    f"{len(BY_ITEM_ID)} items registered")

    def _on_tick(self, session=None, tick=None, **_):
        if session is None:
            return
        st = getattr(session, "_pet", None)
        if st is None:
            return
        if st.varp_pending or st.target is not None:
            process_follower(session, self.server)

    def _on_death(self, session=None, **_):
        """Player died — dismiss the pet. Insurance check is deferred
        to the pet insurance NPC (Probita) interaction."""
        if session is None:
            return
        st = getattr(session, "_pet", None)
        if st is None or _follower(session, self.server) is None:
            return
        from api.player_output.ui_api import mes
        # Save what pet was lost (for insurance reclaim)
        lost_sym = st.form.item
        dismiss_pet(session, self.server)
        # The item is NOT returned to inventory — it's lost.
        # If insured, Probita will have it.
        session._pet = PetState()
        if lost_sym:
            mes(session, "Your pet has been lost.")
            logger.info(f"[{session.username}] pet {lost_sym} lost "
                        f"on death")

    def _on_login(self, session=None, **_):
        """Restore pet from save data after login packets are sent."""
        if session is None:
            return
        data = getattr(session, "_pet_save_data", None)
        if data:
            load_pet_state(session, self.server, data)
            del session._pet_save_data

    def _on_logout(self, session=None, **_):
        """Despawn the follower NPC on logout. The pet state is saved
        via the persistence registry so it can be restored on login."""
        if session is None:
            return
        dismiss_pet(session, self.server)

# ── Persistence segment ───────────────────────────────────────────────

class PetPersistence:
    """PersistenceSegment for pet save/load.
    Registered in PetScript.startup() — the persistence_registry
    merges this segment into every save/load cycle automatically."""

    key = "pet"

    def save(self, session):
        data = save_pet_state(session)
        return data if data else None

    def load(self, session, data):
        # load_pet_state needs `server` — deferred to session_login.
        # Store the raw data; the login subscriber picks it up.
        session._pet_save_data = data