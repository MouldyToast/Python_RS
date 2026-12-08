"""
npc_death.py - NPC death pipeline (rsmod api/death: NpcDeath.kt +
NpcDeathScript.kt).

Extracted from combat_pvn.py (combat decomposition, Extraction 1):
start_death, process_deaths, spawn_death_drops - the leading
underscores dropped as these are now public API.

The chain: a landing hit that zeroes NPC hp calls start_death (from
api/combat/hit/npc_hit_processor); process_deaths ticks the death-anim
countdown from CombatSystem.process_npc_main (before
apply_pending_hits - a death started by a hit landing this tick gets
its first countdown decrement NEXT tick); spawn_death_drops fires at
countdown zero, then npc_world.despawn queues the respawn and the
"npc_death" bus event publishes for instance/slayer subscribers.

Cross-group calls:
  start_death → _npc_disengage (combat_scripts.combat_nvp) - the dying
  NPC leaves combat on both sides. One-directional (death → nvp), no
  cycle.
"""

__all__ = [
    "process_deaths",
    "spawn_death_drops",
    "start_death",
]

import logging
import random

from api.combat.combat_commons import ANIM_PRIO_DEATH, FACE_RESET
from api.combat.combat_scripts.combat_nvp import _npc_disengage
from api.player_output.output import _play_npc_anim, _synth_sound
from engine.game.ground_obj import get_ground_objs

logger = logging.getLogger("rsprox.combat")


def start_death(npc_combat, seq_durations, session, st, npc, defs):
    """rsmod NpcDeath.kt: hide ops (dead flag covers targeting),
    play the death seq, wait its tick duration, then drop + despawn.
    The death anim outranks any attack/defend anim queued this tick
    (ANIM_PRIO_DEATH), and the NPC leaves combat on both sides."""
    npc.dead = True
    # Sitting 4 - drop any boss encounter so a respawned NPC starts
    # clean in its first phase (OpenRune NpcStateEvents.Respawn ->
    # resetBoss; our Npc object persists across respawn, so death is
    # the reset point).
    from api.bosses.runtime.encounter_registry import encounter_registry
    encounter_registry.remove(npc.index)
    _play_npc_anim(st, npc, defs.death_anim, ANIM_PRIO_DEATH)
    if session is not None:
        _synth_sound(session, defs.death_sound)
    ticks = seq_durations.get(defs.death_anim)
    st.deaths.append([npc, ticks])
    if session is not None and st.target_index == npc.index:
        st.target_index = None
        session.player_info_state.set_face_entity(FACE_RESET)
    _npc_disengage(st, npc, face_reset=False)  # avatar despawns
    source_name = getattr(session, "username", "world")
    logger.info(f"[{source_name}] {npc.name} dies "
                f"(death anim {defs.death_anim}, {ticks} ticks, "
                f"drop obj {defs.drop_obj}, "
                f"respawn {defs.respawn_ticks} ticks)")


def process_deaths(server, npc_combat, session, st):
    remaining = []
    for entry in st.deaths:
        entry[1] -= 1
        if entry[1] > 0:
            remaining.append(entry)
            continue
        npc = entry[0]
        defs = npc_combat.get(npc.type_id)
        if session is not None and getattr(npc, "drops_loot", True):
            spawn_death_drops(session, npc, defs, server)
        server.npc_world.despawn(npc, defs.respawn_ticks)
        # npc_death - death finalized (drops spawned, despawn queued).
        # OpenRune: NpcStateEvents. Subscribers: drops Sitting B kill
        # hook, slayer task tracking, etc. getattr guard: offline
        # combat tests pass a bare server stub without a bus.
        bus = getattr(server, "bus", None)
        if bus is not None:
            bus.publish_unbound("npc_death", npc=npc,
                                killer_session=session)
        # Death Charge - restore 15% spec on NPC kill
        if getattr(session, "death_charge_active", False):
            session.death_charge_active = False
            session.varps.set_varbit(12411, 0)
            spec = getattr(st, "special_energy", 0)
            st.special_energy = min(100, spec + 15)
            from api.player_output.output import mes
            mes(session, "<col=a53fff>Some of your special attack "
                         "energy has been restored.</col>")
    st.deaths = remaining


def spawn_death_drops(session, npc, defs, server=None):
    """Drop priority (drops_master_plan_v1 §6):

    1. content/npcs file table - api.npc.drop_roll.DROP_TABLES,
       registered by npc_content_loader duty (c). The structured
       always / pre_roll / main (weighted + shared cascade +
       separate_rolls) / tertiary roll. An NPC WITH a registered
       table whose rolls all miss drops NOTHING - never fall
       through (the table carries its own always rows; falling
       through would double the bones).
    2. Legacy combat-DB wiki rows (scraper <= v9 flat format):
       every 'Always' row plus ONE weighted roll (r walks the
       cumulative rarity mass; the unfilled remainder drops
       nothing - the wiki lists per-kill probabilities, so no
       normalization).
    3. param_46 obj (default bones).

    Pet items rolled as tertiary entries are intercepted and awarded
    via the pet follower/inventory/message flow (award_pet_item)
    instead of spawning on the ground.
    """
    x, z = npc.cur_x, npc.cur_z
    from api.npc.drop_roll import DROP_TABLES, roll_drops
    if npc.type_id in DROP_TABLES:
        drops = roll_drops(npc.type_id)
        for oid, count in drops:
            if server is not None and _try_award_pet_drop(
                    session, server, oid, npc.name):
                continue
            get_ground_objs().spawn_and_send(session, oid, count, x, z)
        if drops:
            logger.info(f"[{session.username}] {npc.name} drops: "
                        f"{drops}")
        return
    if defs.drops_always is None and defs.drops_weighted is None:
        if defs.drop_obj is not None:
            get_ground_objs().spawn_and_send(session, defs.drop_obj,
                                             1, x, z)
        return
    for oid, qmin, qmax in (defs.drops_always or ()):
        count = qmin if qmin == qmax else random.randint(qmin, qmax)
        get_ground_objs().spawn_and_send(session, oid, count, x, z)
    if defs.drops_weighted:
        r = random.random()
        acc = 0.0
        for oid, qmin, qmax, rarity in defs.drops_weighted:
            acc += rarity
            if r < acc:
                count = qmin if qmin == qmax \
                    else random.randint(qmin, qmax)
                get_ground_objs().spawn_and_send(session, oid, count, x, z)
                logger.info(f"[{session.username}] {npc.name} drop "
                            f"roll: obj {oid} x{count} "
                            f"(r={r:.4f} < {acc:.4f})")
                break


def _try_award_pet_drop(session, server, obj_id, npc_name=""):
    """If obj_id is a pet item, run the follower/inventory/message
    flow via award_pet_item.  Returns True if handled (caller skips
    ground spawn), False if not a pet item."""
    from content.pets.pet_defs import BY_ITEM_ID
    if obj_id not in BY_ITEM_ID:
        return False

    from content.pets.pet import award_pet_item
    result = award_pet_item(session, server, obj_id)
    if result is None:
        return False

    pet_def = BY_ITEM_ID[obj_id]
    tag = f"{npc_name} → {pet_def.display_name}"
    if result == "already_owned":
        logger.info(f"[{session.username}] boss pet already owned "
                    f"({tag})")
    elif result == "spawned":
        logger.info(f"[{session.username}] boss pet spawned as "
                    f"follower ({tag})")
    elif result == "inventory":
        logger.info(f"[{session.username}] boss pet to inventory "
                    f"({tag})")
    elif result == "lost":
        logger.warning(f"[{session.username}] boss pet LOST - inv "
                       f"full ({tag})")
    return True
