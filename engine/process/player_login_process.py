"""Player login — rsmod/OpenRune LoginScript.kt + login handlers.

Phase 3 of the game_server.py decomposition (decomposition_plan_v3.md).
Two things live here, both moved verbatim from game_server.py:

  * ``send_login_packets`` (module level) — the post-rebuild login
    packet sequence: VARP_RESET, gameframe sub-interfaces, stats,
    energy, player ops, music unlocks, quest-completion varps, and the
    clientcode-varp learnings (1306/1107 explicitly after VARP_RESET,
    RUNCLIENTSCRIPT 876). Its supporting constants (STAT_*, NUM_STATS,
    MUSICMULTI_VARPS) moved with it; content code takes STAT_* from
    api.stats.stats, not from here.

  * ``PlayerLoginProcess`` — index allocation and ``add_player``: the
    soft-kill of duplicate usernames (now via the logout process),
    registry registration, rebuild, persistent zone state, IF_OPENTOP,
    gameframe/UI attach, combat init, login packets, initial tick, and
    the ``fully_ready`` latch.

Collaborator callables keep their GameServer attribute names
(``_send_rebuild_login``, ``_read_client_packets``) so the moved
bodies stay byte-identical; ``_read_client_packets`` moves into the
input process in Phase 4 and this constructor argument follows it.

GameServer keeps delegating ``allocate_player_index``/``add_player``
shims, so the login handshake path is unchanged.
"""
import asyncio
import logging

from net.protocol_defs_r239 import ServerProt
from net.protocol_defs_r243 import server_prot_for_revision
from net.player_info import build_tick_packets
from net.protocol_defs_r239 import JagBuf as _JagBuf
from api.npc.npc_info import NpcInfoState
from api.account.character.quest_completion_varps import QUEST_COMPLETION_VARPS
from api.player_output.interfaces import InterfaceState, IfEvent
from api.player_output.interfaces import build_if_open_top, build_if_set_events_from_mask
from engine.game.varbits import PlayerVarps, _to_i32
from engine.game.movement import sync_run_varp_login, _sync_run_varp

# OSRS skill IDs — single source of truth is api/stats/stats.py.
# Re-exported here so existing references in this module keep working.
# stats.py has no module-level imports from this package (its output/
# commands imports are all function-local), so this cannot cycle.
from api.stats.stats import (  # noqa: F401
    NUM_STATS, STAT_AGILITY, STAT_ATTACK, STAT_CONSTRUCTION, STAT_COOKING,
    STAT_CRAFTING, STAT_DEFENCE, STAT_FARMING, STAT_FIREMAKING,
    STAT_FISHING, STAT_FLETCHING, STAT_HERBLORE, STAT_HITPOINTS,
    STAT_HUNTER, STAT_MAGIC, STAT_MINING, STAT_PRAYER, STAT_RANGED,
    STAT_RUNECRAFT, STAT_SAILING, STAT_SLAYER, STAT_SMITHING,
    STAT_STRENGTH, STAT_THIEVING, STAT_WOODCUTTING,
)

logger = logging.getLogger("rsprox.login")


# ---------------------------------------------------------------------------
# Login packet sequence — ported from rsmod LoginScript.kt
# ---------------------------------------------------------------------------
# Interface 548 (fixed mode) child component IDs for sub-interface targets.
# These are cache-defined and may shift between revisions.
# Format: (sub_interface_id, child_component_on_548)
# Verified against rsmod StandardOverlays.kt overlay ordering.
#
# CombinedId packing: (dest_interface_id << 16) | dest_component_id
# IF_OPENSUB wire format (rev 239 IfOpenSubEncoder.kt):
#   p2Alt3(sub_interface_id) + p4Alt3(combined_id) + p1(type)
#   type: 0=modal, 1=overlay
#


# Wire builders live in api/player_output/output.py (S3 rider G2).
# Normal import — game_server consumes these internally (world init,
# tick loop, login). External consumers import them from output:
from api.player_output.output import (
    _build_if_opensub, _build_message_game, _build_midi_song_stop,
    _build_midi_song_v2, _build_runclientscript, _build_set_player_op,
    _build_update_stat,
)

# musicmulti_1..27 varp IDs (from osrs-dumps symbols/varp.sym).
# Setting all to -1 (all bits set) unlocks every music track.
MUSICMULTI_VARPS = [
    20, 21, 22, 23, 24, 25, 298, 311, 346, 414, 464, 598, 662,
    721, 906, 1009, 1338, 1681, 2065, 2237, 2950, 3418, 3575,
    4066, 4411, 4944, 5238,
]


def send_login_packets(session, bus=None, *, write=None):
    """Send the full login packet sequence after IF_OPENTOP.

    Ported from rsmod LoginScript.kt: sendHighPriority() + sendLowPriority().
    Return the encoded sequence, or write each packet as it is encoded when
    a writer is supplied. Streaming preserves cipher order when a login
    subscriber writes directly to the session socket.

    `bus` — the server EventBus; when provided, the "player_login"
    unbound event fires at the point the tab_content login actions
    used to run (after overlays + IF_SETEVENTS, before the varp
    flush). OpenRune equivalent: onPlayerLogin subscribers
    (content/other/login/LoginScript.kt lifecycle).
    """
    pw = session.packet_writer
    revision = getattr(pw, "revision", 239)
    login_prot = server_prot_for_revision(revision)
    packets = bytearray()

    write_packet = write if write is not None else packets.extend
    start_offset = pw.byte_offset

    def _send(prot, payload, ctx):
        write_packet(pw.send_raw(prot, payload, context=ctx))

    # --- HIGH PRIORITY (from rsmod LoginScript.sendHighPriority) ---

    # 1. Chat filter settings: public=0 (show all), trade=0 (show all)
    #    Wire: p1Alt1(public) + p1Alt3(trade)
    cf_buf = _JagBuf(capacity=2)
    if revision == 243:
        cf_buf.p1_alt2(0)
        cf_buf.p1(0)
    else:
        cf_buf.p1_alt1(0)
        cf_buf.p1_alt3(0)
    _send(login_prot.CHAT_FILTER_SETTINGS, cf_buf.to_bytes(), "CHAT_FILTER")

    # 1b. session_login event — login-sequence injection point at the
    #     OpenRune sendHighPriority position. Subscribers (social's
    #     send_social_login, future features) emit their login packets
    #     via the `send` callable, so bytes land in this buffer in
    #     sequence order. Kwargs contract: (session, send) — this is a
    #     packet-injection event, unlike session_engine_login/
    #     session_logout which carry (session, players).
    if bus is not None:
        bus.publish_unbound("session_login", session=session, send=_send)

    # 2. Op visibility — show NPC/loc/obj right-click options
    #    Wire: pboolean(hidden) — False = show ops
    for prot, name in [
        (ServerProt.HIDENPCOPS, "HIDENPCOPS"),
        (ServerProt.HIDELOCOPS, "HIDELOCOPS"),
        (ServerProt.HIDEOBJOPS, "HIDEOBJOPS"),
    ]:
        vis_buf = _JagBuf(capacity=1)
        vis_buf.pboolean(False)  # hidden=False → show ops
        _send(prot, vis_buf.to_bytes(), name)

    # 2b. Interaction mode — the rev-239 client boots with entity
    #     interaction at "Examine Only" (mode 2) until the server sets
    #     it. Enable full interaction: tile=1 (Walk), entity=1 (Enabled).
    #     Wire (rsprot SetInteractionModeEncoder): p2(worldId) +
    #     p1(tileMode) + p1(entityMode). worldId -2 = default for all
    #     worlds, 0 = root world (rsprot ROOT_WORLD).
    for world_id in (-2, 0):
        im_buf = _JagBuf(capacity=4)
        im_buf.p2(world_id & 0xFFFF)
        im_buf.p1(1)   # tile: Walk
        im_buf.p1(1)   # entity: Enabled
        _send(ServerProt.SET_INTERACTION_MODE, im_buf.to_bytes(),
              f"SET_INTERACTION_MODE(world={world_id})")

    # 3. Varp reset — clears all client-side varps to defaults
    _send(ServerProt.VARP_RESET, b'', "VARP_RESET")

    # 3b. Set UI varbits that need non-zero defaults after reset.
    #     Uses the VarbitStore to resolve which varp/bits to set,
    #     then flushes all dirty varps as VARP_SMALL or VARP_LARGE.
    pv = session.varps
    pv.reset()
    pv.set_varbit(4609, 1)  # side_transparency — dark opaque side panel
    pv.set_varbit(4608, 1)  # chatbox_transparency — dark opaque chatbox
    pv.set_varbit(8119, 1)  # has_displayname — unlocks chat, friends, ignore
    # Unlock all music tracks — set every musicmulti varp to -1 (all bits on).
    # The client's music_isunlocked proc calls get_music_varbit which does
    # testbit(musicmulti_N, bitpos); -1 has all bits set so every track passes.
    for varp_id in MUSICMULTI_VARPS:
        pv.set_varp(varp_id, -1)
    pv.set_varp(18, 2)   # musicplay = 2 (Single mode)

    # Force-send ALL engine-level "clientcode" varps. VARP_RESET zeros the
    # storage array but does NOT trigger clientcode handlers — the engine
    # stays in its uninitialized boot state until an explicit varp packet
    # arrives. "Not sent" ≠ "sent with value 0".
    #
    # Each entry: (varp_id, value, "name — description")
    # Source: dump.varp clientcode field + settings structs/enums
    from api.config.refs import varps as _v
    CLIENTCODE_VARPS = [
        (_v.varplayer_86,   0, "varplayer_86           — engine-internal (cc=21, unknown)"),
        (_v.qp,             0, "qp                     — quest points total (0=none)"),
        (_v.varplayer_104,  0, "varplayer_104          — engine-internal (cc=14, unknown)"),
        (_v.varplayer_105,  0, "varplayer_105          — engine-internal (cc=15, unknown)"),
        (_v.option_mouse,   0, "option_mouse           — 0=two-button, 1=single-button"),
        (_v.option_chat,    0, "option_chat            — 0=show chat effects, 1=hide"),
        # option_run (173) skipped — already sent by sync_run_varp_login()
        (_v.option_pm,      0, "option_pm              — 0=PM in chatbox, 1=split above"),
        (_v.varplayer_364,  0, "varplayer_364          — engine-internal (cc=16, unknown)"),
        (_v.follower_npc,   0, "follower_npc           — pet NPC type id (0=no pet)"),
        (_v.varplayer_804,  0, "varplayer_804          — engine-internal (cc=12, unknown)"),
        (_v.option_chatfilter_disabled, 1, "option_chatfilter_disabled — 0=profanity ON, 1=OFF"),
        (_v.playertarget,   0, "playertarget           — combat target index (0=none)"),
        (_v.option_attackpriority,     0, "option_attackpriority   — 0=combat lvl, 1=right-click, 2=left-click, 3=hidden"),
        (_v.option_attackpriority_npc, 0, "option_attackpriority_npc — 0=combat lvl, 1=right-click, 2=left-click, 3=hidden"),
        (_v.varplayer_3374, 0, "varplayer_3374         — engine-internal (cc=20, unknown)"),
        (_v.follower_npc_secondary,    0, "follower_npc_secondary — secondary pet type id (0=none)"),
    ]
    for varp_id, value, _desc in CLIENTCODE_VARPS:
        pv.varps[varp_id] = _to_i32(value)
        pv.dirty.add(varp_id)
    for prot, payload, desc in pv.flush_changed():
        _send(prot, payload, desc)

    # 3c. Quest completion — mark all quests as completed.
    #     Sets each quest's progress varp/varbit to its endstate value
    #     (from osrs-dumps quest database).  Varbit quests are pre-packed
    #     into composite varp values.  Must come AFTER clientcode flush
    #     so varp 101 (qp) isn't overwritten back to 0.
    for qvarp_id, qvarp_val in QUEST_COMPLETION_VARPS.items():
        pv.set_varp(qvarp_id, qvarp_val)
    for prot, payload, desc in pv.flush_changed():
        _send(prot, payload, desc)

    # --- LOW PRIORITY (from rsmod LoginScript.sendLowPriority) ---

    # 4. IF_OPENSUB — open each overlay (from cache-driven gameframe).
    #    v3: the login-aboard flow is a NORMAL login again (deferred
    #    embark runs the proven fresh-board sequence a few ticks in),
    #    so combat_interface opens at side0 for every login.
    gf = session._gameframe
    toplevel = gf.toplevel_id or 161
    for sub_if, child, desc in gf.overlays:
        payload = _build_if_opensub(sub_if, toplevel, child, if_type=1, revision=revision)
        _send(login_prot.IF_OPENSUB, payload, f"IF_OPENSUB({sub_if}→{toplevel}:{child} {desc})")
        session.ui.open_overlay(sub_if, toplevel, child)

    # 4b. IF_SETEVENTS — authorize button ops on dynamic components.
    #     Music jukebox (239:11): track rows are created by CS2 script9290
    #     with cc_setop(1,"Play") etc. Server must authorize ops 1-5 for
    #     the client to actually send IF_SUBOP when clicked.
    music_events = IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4 | IfEvent.Op5
    payload = build_if_set_events_from_mask(239, 11, start=0, end=4095, mask=music_events, revision=revision)
    _send(login_prot.IF_SETEVENTS_V2, payload, "IF_SETEVENTS(239:11 music:jukebox ops1-5)")

    # 4c. IF_SETEVENTS — declared in api/config/refs.py (_EVENT_TABLE),
    #     merged with the runtime-sized ranges plugins still register in
    #     COMPONENT_EVENTS (inventory/worn slots, emote grid, prayer
    #     filter menu — their extents depend on live inventory size).
    from api.parsers.component_names import COMPONENT_EVENTS
    from api.config.refs import build_component_events
    _events = build_component_events(extra=COMPONENT_EVENTS)
    for (ev_iface, ev_comp), (start, end, mask) in sorted(_events.items()):
        ev_payload = build_if_set_events_from_mask(ev_iface, ev_comp, start=start, end=end, mask=mask, revision=revision)
        comp_name = f"{ev_iface}:{ev_comp}"
        _send(login_prot.IF_SETEVENTS_V2, ev_payload,
              f"IF_SETEVENTS({ev_iface}:{ev_comp} {comp_name})")

    # 4d. player_login event — combat tab title texts + special
    #     energy, journal nested questlist sub (629:43), emote unlock
    #     varbits, audio volume defaults. Subscribers registered by
    #     the content plugins via on_player_login; any varps/varbits
    #     the handlers set are flushed right after.
    #     Also seed the toplevel tracker used by display-mode switching.
    session.current_toplevel = toplevel
    if bus is not None:
        bus.publish_unbound("player_login", session=session, send=_send)
    for prot, payload, desc in pv.flush_changed():
        _send(prot, payload, desc)

    # 5. RUNCLIENTSCRIPT 2498 — UI init (rsmod sends (2498, 1, 0, 0))
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(2498, 1, 0, 0),
          "CS2_2498_UI_INIT")

    # 6. Camera reset (no payload)
    _send(ServerProt.CAM_RESET, b'', "CAM_RESET")

    # 7. RUNCLIENTSCRIPT 828 — (rsmod sends (828, 1))
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(828, 1),
          "CS2_828")

    # 8. RUNCLIENTSCRIPT 5141 — (rsmod sends (5141) with no args)
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(5141),
          "CS2_5141")

    # 9. RUNCLIENTSCRIPT 626 — [clientscript,login]
    #    Sets camera zoom limits: small_min=128, small_max=896,
    #    big_min=128, big_max=896 via ~script605.
    #    Without this, scroll zoom is clamped to 0 (no zoom).
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(626),
          "CS2_626_LOGIN_ZOOM_INIT")

    # 9b. RUNCLIENTSCRIPT 876 — [clientscript,script876]
    #     rsmod sends: runClientScript(876, mapClock.cycle, 0, displayName, "REGULAR")
    #     Pre-guard (runs for ALL client types):
    #       ~script4618 (audio/draw distance init)
    #       ~script6061 (chat timestamp cleanup)
    #       renderself(true) — show own player model
    #     Post-guard (enhanced clients only, clienttype 4/5/10):
    #       ~settings_minimenu_login — configures minimenu blockmodes
    #       highlighting/fishing/agility/xptracker/loottracker init
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(876, 0, 0, session.username or "", "REGULAR"),
          "CS2_876_LOGIN_INIT")

    # 10. Player right-click ops (from rsmod LoginScript.sendPlayerOps)
    _send(login_prot.SET_PLAYER_OP,
          _build_set_player_op(2, None, revision=revision),           "SET_PLAYER_OP(2=null)")
    _send(login_prot.SET_PLAYER_OP,
          _build_set_player_op(3, "Follow", revision=revision),       "SET_PLAYER_OP(3=Follow)")
    _send(login_prot.SET_PLAYER_OP,
          _build_set_player_op(4, "Trade with", revision=revision),   "SET_PLAYER_OP(4=Trade)")
    _send(login_prot.SET_PLAYER_OP,
          _build_set_player_op(5, None, revision=revision),           "SET_PLAYER_OP(5=null)")
    _send(login_prot.SET_PLAYER_OP,
          _build_set_player_op(8, "Report", revision=revision),       "SET_PLAYER_OP(8=Report)")

    # 10. Stats — send all 23 skills at level 1 (or 10 for HP), 0 xp
    #     (rev 239: p1(invisBoost) + p1(currLvl) + p1Alt1(statId) + p4Alt2(xp))
    stats = getattr(session, "stats", None)   # combat.init_stats() —
    for stat_id in range(NUM_STATS):          # {stat_id: [lvl, centi_xp]}
        if stats is not None and stat_id in stats:
            level, centi = stats[stat_id]
            xp = centi // 100
        else:
            level = 10 if stat_id == STAT_HITPOINTS else 1
            xp = 1154 if stat_id == STAT_HITPOINTS else 0  # lvl-10 hp
        _send(login_prot.UPDATE_STAT_V2,
              _build_update_stat(stat_id, level, xp, revision=revision),
              f"STAT({stat_id})")

    # 11. Run energy + weight (from rsmod LoginScript.sendRun)
    #     UPDATE_RUNWEIGHT: p2(weight_kg) — signed, 0 = no weight
    #     UPDATE_RUNENERGY: p2(energy) — 0..10000 (100.00% scaled by 100)
    wt_buf = _JagBuf(capacity=2)
    wt_buf.p2(0)  # 0 kg
    _send(ServerProt.UPDATE_RUNWEIGHT, wt_buf.to_bytes(), "RUNWEIGHT(0)")

    en_buf = _JagBuf(capacity=2)
    en_buf.p2(10000)  # 100.00% energy
    _send(ServerProt.UPDATE_RUNENERGY, en_buf.to_bytes(), "RUNENERGY(10000)")

    # 12. Reset anims (no payload)
    _send(ServerProt.RESET_ANIMS, b'', "RESET_ANIMS")

    # 13. Minimap toggle — 0 = normal (show minimap)
    mm_buf = _JagBuf(capacity=1)
    mm_buf.p1(0)
    _send(ServerProt.MINIMAP_TOGGLE, mm_buf.to_bytes(), "MINIMAP(0)")

    # 14. Login clientscripts — from live capture. These are sent after
    #     the gameframe, stats, and energy blocks.
    #
    # map_clock is the server tick counter; combat_level is the player's
    # combat level. Both are used by the orb regen timer scripts.
    map_clock = getattr(session, "map_clock", 0)
    combat_level = getattr(session, "combat_level", 3)

    # PvP icons layout (script 385) — initialise PvP skull/level icons
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(385, 1),    # pvp_icons_layout(true)
          "CS2_385_PVP_ICONS_LAYOUT")

    # Orb regen timer syncs (scripts 4717/4722) — sync HP/spec orb
    # countdowns with the game clock; sent after orbs overlay opens
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(4717, map_clock),
          "CS2_4717_HP_ORB_SYNC")
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(4722, map_clock),
          "CS2_4722_SPEC_ORB_SYNC")

    # Health regen timer (script 4716) — HP regen countdown in orbs
    #   args: (regen_interval_ticks=100, map_clock)
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(4716, 100, map_clock),
          "CS2_4716_HEALTH_REGEN_TIMER")

    # Spec regen timer (script 4721) — spec energy regen countdown
    #   args: (regen_interval_ticks=50, map_clock)
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(4721, 50, map_clock),
          "CS2_4721_SPEC_REGEN_TIMER")

    # PvP icons combat level range (script 5224)
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(5224, combat_level),
          "CS2_5224_PVP_COMBAT_RANGE")

    # Stat boosts HUD timers (scripts 4517/4518) — restore rates for
    #   the stat boost countdown overlay
    #   4517(type=0, rate=100, cycles_to_next=50)
    #   4518(restore_down_rate=100, cycles_to_next=100)
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(4517, 0, 100, 50),
          "CS2_4517_STAT_BOOST_RESTORE_UP")
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(4518, 100, 100),
          "CS2_4518_STAT_BOOST_RESTORE_DOWN")

    # Buff bar init (scripts 5937/5929) — initialise buff bar layout
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(5937),
          "CS2_5937_BUFF_BAR_LAYOUT")
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(5929),
          "CS2_5929_BUFF_BAR_INIT")

    # Music tab init (script 3932) — populate jukebox track list
    _send(ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(3932),
          "CS2_3932_MUSIC_TAB_INIT")

    logger.info(f"[{session.username}] Login sequence: {pw.byte_offset - start_offset}B total")
    return bytes(packets)



class PlayerLoginProcess:
    """Owns player admission. Constructed with the collaborators
    add_player touches; the two callables keep their original names so
    the moved body is byte-identical (see module docstring)."""

    def __init__(self, players, player_registry, bus, combat_system,
                 gameframe, varbit_store, zone_processor, logout_process,
                 send_rebuild_login, read_client_packets,
                 account_loader=None):
        self._players = players           # live dict, owned by GameServer
        self.player_registry = player_registry
        self.account_loader = account_loader  # AccountLoader | None
                                              # (persistence arc, S-C)
        self.bus = bus
        self.combat_system = combat_system
        self.gameframe = gameframe
        self.varbit_store = varbit_store
        self.zone_processor = zone_processor
        self.logout_process = logout_process
        self._send_rebuild_login = send_rebuild_login
        self._read_client_packets = read_client_packets
        self._next_index = 1

    def allocate_player_index(self) -> int:
        idx = self._next_index
        self._next_index += 1
        if self._next_index > 2047:
            self._next_index = 1
        return idx

    async def add_player(self, session):  # session: game_server.PlayerSession
        """Add a player and send initial game data."""
        # Soft-kill any existing session for the same username.
        # DON'T close the writer — that sends a TCP RST which makes
        # the client think the server died and kills the reconnect too.
        # Routed through the logout process (Phase 3): logged_in goes
        # False immediately (tick loop skips it, its read loop exits
        # naturally); players-dict removal + registry unregister happen
        # at the top of the next preTick.
        for idx, existing in list(self._players.items()):
            if existing.username == session.username and idx != session.player_index:
                logger.info(
                    f"Soft-killing session for '{existing.username}' "
                    f"(index={idx}) — replaced by index={session.player_index}"
                )
                self.logout_process.queue_logout(existing)
                # Persistence (arc S-C): save the replaced session NOW
                # so this login's load (hook 1 below) reads its final
                # state — the drain save at next preTick would land
                # after the load. Drain saves it again identically
                # (session inert once logged_in=False). fully_ready
                # guard as in the drain: never save a default entity.
                svc = getattr(self.logout_process, "saving_service", None)
                if svc is not None and existing.fully_ready:
                    svc.save(existing)

        self._players[session.player_index] = session
        # Register in shared player registry for multi-player PLAYER_INFO
        self.player_registry.register(session.player_index,
                                       session.player_info_state)
        logger.info(
            f"Player '{session.username}' added at index {session.player_index} "
            f"(visible to tick loop, but gated: rebuild_sent={session.rebuild_sent} "
            f"fully_ready={session.fully_ready})"
        )

        # Persistence (arc S-C fix): load BEFORE the rebuild — the
        # rebuild embeds the player's absolute position in the GPI
        # init block and sets cur/spawn/build_center, so a restored
        # position must be known HERE. Entity segments still apply at
        # hook 1 (after init_session builds the default containers);
        # this early read only decides the map center + login coords.
        loaded_save = None
        if self.account_loader is not None:
            loaded_save = self.account_loader.load(session.username)
        if loaded_save is not None:
            login_x = loaded_save.get("cur_x", 3222)
            login_z = loaded_save.get("cur_z", 3218)
            login_level = loaded_save.get("cur_level", 0)
        else:
            login_x, login_z, login_level = 3222, 3218, 0  # Lumbridge spawn

        # Instance-space coords (x >= 6400) must never survive into a
        # login — handle_logout rewrites them to the exit tile, but a
        # crash or async edge case can leak them into the save.  Redirect
        # to spawn coords; also patch the dict so the entity applier
        # (hook 1) doesn't re-apply the stale instance coords.
        from api.instances.instance_region import INSTANCE_AREA_MIN_X
        if login_x >= INSTANCE_AREA_MIN_X:
            logger.warning(
                f"[{session.username}] saved cur_x={login_x} is in "
                f"instance space — falling back to spawn coords")
            login_x = loaded_save.get("spawn_x", 3222) if loaded_save else 3222
            login_z = loaded_save.get("spawn_z", 3218) if loaded_save else 3218
            login_level = loaded_save.get("spawn_level", 0) if loaded_save else 0
            if loaded_save is not None:
                loaded_save["cur_x"] = login_x
                loaded_save["cur_z"] = login_z
                loaded_save["cur_level"] = login_level

        # Send REBUILD_LOGIN — this tells the client to load a map
        # region centered on the login position.
        await self._send_rebuild_login(session, login_x, login_z,
                                       level=login_level)

        # Persistent loc state (opened doors, etc.) reaches this session
        # via the zone processor's FIRST process() pass after
        # fully_ready: empty tracking → full 7x7 reset + persistent
        # replay. The direct send_persistent_zone_state call that used
        # to sit here was redundant with that pass (documented since
        # Phase 2/3) — dropped by micro-patch 1.

        # Send IF_OPENTOP — opens the toplevel game interface
        # Interface ID loaded from cache enums (161 = resizable)
        interface_id = self.gameframe.toplevel_id or 161
        revision = getattr(session.packet_writer, "revision", 239)
        if_payload = build_if_open_top(interface_id, revision=revision)
        if_packet = session.packet_writer.send_raw(
            server_prot_for_revision(revision).IF_OPENTOP, if_payload, context="IF_OPENTOP"
        )
        session.writer.write(if_packet)
        await session.writer.drain()
        logger.info(
            f"Sent IF_OPENTOP interface={interface_id} payload={if_payload.hex()} "
            f"(packet_count_so_far={session.packet_writer.packet_count})"
        )

        # Attach gameframe to session for login packet builder
        session._gameframe = self.gameframe
        session.ui = InterfaceState()
        session.ui.set_top_level(interface_id)
        # Seed the frame that ui_api.translate_target resolves
        # against. IF_OPENTOP above is what the client is now rendering;
        # content/gameframe.py's _switch_gameframe takes over from here.
        session.current_toplevel = interface_id
        session.varps = PlayerVarps(self.varbit_store)
        session.npc_info_state = NpcInfoState(revision=revision)

        # Combat/session state (stats, worn, hp) — MUST precede
        # send_login_packets, whose stat loop reads session.stats.
        self.combat_system.init_session(session)

        # Persistence hook 1 (arc S-C): load-or-create + entity
        # segments. Sits AFTER init_session (the default containers
        # exist to be overwritten — and the applier recomputes
        # player_info_state.combat_level from restored stats) and
        # BEFORE send_login_packets (its builders read stats/worn/
        # coords/music_mode). Varps deliberately NOT applied here:
        # send_login_packets opens with pv.reset() + the login varp
        # template and would wipe them — see hook 2 below.
        if loaded_save is not None:
            self.account_loader.apply_entity(session, loaded_save)

        # Send full login packet sequence (interfaces, stats, energy, ops)
        send_login_packets(session, bus=self.bus, write=session.writer.write)
        await session.writer.drain()

        # Sync varp 173 (walk mode) at login — AFTER login packets
        # (varp 173 must come after VARP_RESET or it gets cleared)
        sync_run_varp_login(session)

        # Varp diff-save baseline (persistence arc): snapshot of the
        # login template state — everything send_login_packets, the
        # player_login plugins, and the run sync just laid down. The
        # saver keeps only varps that DIFFER from this at logout, so
        # template improvements always flow to every account (a stale
        # full-map save would shadow them), while in-play changes
        # (settings toggles, gameplay varps) persist per character.
        # Taken BEFORE hook 2 so loaded values count as diffs and
        # keep persisting across sessions.
        session._login_varp_baseline = dict(session.varps.varps)

        # Persistence hook 2 (arc S-C): loaded varps go AFTER the
        # login sequence — send_login_packets wiped the map with
        # pv.reset() and laid down the login template; loaded values
        # now overwrite it in the live PlayerVarps, and set_varp
        # change-detection dirties only the player's diffs, flushed
        # here as a normal varp batch. Run mode first: the sync above
        # force-reset running=False + sent 173=0, and varp 173 never
        # enters the pv map (raw-packet sync path), so restore rides
        # the saved core field + _sync_run_varp — which also lets
        # set_move_speed below pick the restored speed.
        if loaded_save is not None:
            session.running = bool(loaded_save.get("running", False))
            _sync_run_varp(session)
            self.account_loader.apply_varps(session, loaded_save)
            for prot, payload, desc in session.varps.flush_changed():
                session.writer.write(session.packet_writer.send_raw(
                    prot, payload, context=desc))
            await session.writer.drain()

            # Re-send CS2_876 now that the saved varps are live.
            # The first send (inside send_login_packets) ran against
            # the login template — script4618 synced gameoptions
            # (roofs, audio, draw distance, timestamps) from default
            # varbits.  This second send re-syncs them from the
            # restored values.  All script876 calls are idempotent.
            session.writer.write(session.packet_writer.send_raw(
                ServerProt.RUNCLIENTSCRIPT,
                _build_runclientscript(
                    876, 0, 0, session.username or "", "REGULAR"),
                context="CS2_876_SETTINGS_RESYNC"))
            await session.writer.drain()

            # Restored-equipment presentation (arc S-C fix): the login
            # sequence never sends inv 93/94 or rebuilds appearance —
            # restored worn was server-side only. Run the SAME
            # side-effect bundle every equip runs: both invs,
            # appearance from session.worn, combat tab, restored
            # saved_autocast applied to the worn weapon, varp flush.
            from api.inv_plugin.combat_equipment_ops import (
                after_equipment_change)
            after_equipment_change(self.combat_system.equip_ctx, session)
            await session.writer.drain()

        # Tell PLAYER_INFO to include MOVE_SPEED in the first tick's
        # extended info block.  This goes out alongside APPEARANCE on
        # the very first encode_tick(), so the client knows from the
        # start what interpolation speed to use.
        session.player_info_state.set_move_speed(2 if session.running else 1)

        # Send initial tick immediately — the client expects the first
        # tick data as part of the login sequence, not after a 600ms delay.
        # In a real server, REBUILD_LOGIN + IF_OPENTOP + first tick are
        # all sent in the same server cycle.
        # Root-relative presence (sailing login-aboard restore): a
        # player_login handler may have set the ride flag and
        # telejumped into the entity instance — cur_* are then
        # entity-world coords, and the root section must anchor at the
        # boat root instead (same override player_post_tick_process
        # applies every tick; capture: login Tick 0 root SAW level 0,
        # origin at the boat root).
        _we_ride = getattr(session, "worldentity_ride", None)
        if _we_ride is not None:
            _tick_x, _tick_z = _we_ride[1], _we_ride[2]
            _tick_level = _we_ride[3]
        else:
            _tick_x, _tick_z = session.cur_x, session.cur_z
            _tick_level = session.cur_level
        tick_data = build_tick_packets(
            session.packet_writer,
            session.player_info_state,
            _tick_x,
            _tick_z,
            _tick_level,
            build_center_x=session.build_center_x,
            build_center_z=session.build_center_z,
            tick_context="INITIAL_TICK",
        )
        # One-shot GPI state (teleport/appearance/move-speed) was just
        # encoded into the INITIAL_TICK — clear it NOW, mirroring the
        # cycle's clean_up_pending_updates. The INITIAL_TICK runs
        # OUTSIDE the game cycle (fully_ready is still False), so
        # nothing else clears it before the first loop tick re-encodes
        # the SAME pending blocks (wire log: tick #20 PLAYER_INFO
        # byte-identical to the INITIAL_TICK's). Harmless for normal
        # logins (duplicate appearance) but fatal for login-aboard:
        # the far-teleport delta (dx=3385, dz=-3157, dlevel=1) applied
        # twice puts the client's local player at (9820,13263,2) —
        # thousands of tiles off-scene, wrong level → client-side
        # index corruption → GAMERECONNECT 2-3 ticks after login.
        session.player_info_state.clear_pending()
        session.writer.write(tick_data)
        await session.writer.drain()
        session.ticks_sent += 1
        logger.info(
            f"[{session.username}] Initial tick: {len(tick_data)}B  "
            f"hex={tick_data[:32].hex()} "
            f"(packet_count_so_far={session.packet_writer.packet_count})"
        )

        # Only now — after REBUILD_LOGIN, IF_OPENTOP, and the initial tick
        # have ALL been fully sent — is it safe for the periodic tick loop
        # to process this session. rebuild_sent alone wasn't enough: it goes
        # True as soon as REBUILD_LOGIN's own drain() returns, which left
        # the IF_OPENTOP drain and this tick's own drain as windows where
        # the independent 600ms loop could race in and send a duplicate
        # tick through the same cipher/PlayerInfoState before this method
        # got to. fully_ready closes that window by covering the entire
        # method, not just its first packet.
        session.fully_ready = True
        logger.info(f"[{session.username}] fully_ready=True — tick loop may now process this session")

        # session_engine_login — player fully ready, tick loop live.
        # OpenRune: SessionStateEvent.EngineLogin. Subscribers: social
        # presence push (notify_friends_login), future features.
        self.bus.publish_unbound("session_engine_login",
                                 session=session, players=self._players)

        # Start reading client packets
        asyncio.create_task(self._read_client_packets(session))
