from api.account.character.character_repository import account_key
from content.interfaces import welcome_screen
from net.session_output import send as send_packet
from net import interface_output
from net import script_codecs as script_packets
import asyncio
import logging
from collections import deque

from net.effect_codecs import camera_reset
from net.social_codecs import filters
from net.protocol import encode_varp_reset
from engine.process.player_post_tick_process import write_actor_updates
from net.player_registry import PROTOCOL_CAPACITY
from net import player_codecs as player_packets
from api.social.social import get_social, restore_private_filter
from api.config.refs import varbits, varps as _v
from api.npc.npc_info import NpcInfoState
from api.account.character.quest_completion_varps import QUEST_COMPLETION_VARPS
from api.player_output.ui_api import if_open_overlay
from api.player_output.interfaces import InterfaceState, gameframe_flag_packets
from engine.game.varbits import PlayerVarps, epoch_minute
from api.stats.run_energy import sync_run_weight
from engine.game.movement import occupy_player_tile, release_player_tile, sync_run_varp_login

from api.stats.stats import NUM_STATS, send_run_energy, send_stat

logger = logging.getLogger("rsprox.login")


MUSICMULTI_VARPS = [
    20, 21, 22, 23, 24, 25, 298, 311, 346, 414, 464, 598, 662,
    721, 906, 1009, 1338, 1681, 2065, 2237, 2950, 3418, 3575,
    4066, 4411, 4944, 5238, 6014,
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
    packets = bytearray()

    write_packet = write if write is not None else packets.extend
    start_offset = pw.byte_offset

    def _send(prot, payload, ctx):
        send_packet(session, prot, payload, ctx, write=write_packet)

    # --- HIGH PRIORITY (from rsmod LoginScript.sendHighPriority) ---

    # 1. Chat filter settings: public=0 (show all), trade=0 (show all)
    #    Wire: p1Alt2(public) + p1(trade)
    _send(*filters(0, 0), "CHAT_FILTER")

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
    for packet in player_packets.operation_visibility(False):
        _send(*packet)

    # Enable walking and entity options for the default and root worlds.
    for world_id in (-2, 0):
        _send(*player_packets.interaction_mode(world_id, 1, 1),
              f"SET_INTERACTION_MODE(world={world_id})")

    _send(*encode_varp_reset())
    pv = session.varps
    pv.reset()
    private = get_social(session).private_filter
    if private:
        pv.set_varbit(varbits.chat_filter_private, private)
    pv.set_varp(_v.date_minutes, epoch_minute())
    pv.set_varbit(varbits.side_journal_tab, 1)
    pv.set_varbit(4609, 1)  # side_transparency — dark opaque side panel
    pv.set_varbit(4608, 1)  # chatbox_transparency — dark opaque chatbox
    pv.set_varbit(8119, 1)  # has_displayname — unlocks chat, friends, ignore
    for varp_id in MUSICMULTI_VARPS:
        pv.set_varp(varp_id, -1)
    pv.set_varp(_v.musicplay, getattr(session, "music_mode", 2), force=True)

    # Force-send ALL engine-level "clientcode" varps. VARP_RESET zeros the
    # storage array but does NOT trigger clientcode handlers — the engine
    # stays in its uninitialized boot state until an explicit varp packet
    # arrives. "Not sent" ≠ "sent with value 0".
    #
    # Each entry: (varp_id, value, "name — description")
    # Source: dump.varp clientcode field + settings structs/enums
    CLIENTCODE_VARPS = [
        (_v.varplayer_86,   0, "varplayer_86           — engine-internal (cc=21, unknown)"),
        (_v.qp,             0, "qp                     — quest points total (0=none)"),
        (_v.varplayer_104,  0, "varplayer_104          — engine-internal (cc=14, unknown)"),
        (_v.varplayer_105,  0, "varplayer_105          — engine-internal (cc=15, unknown)"),
        (_v.option_mouse,   0, "option_mouse           — 0=two-button, 1=single-button"),
        (_v.option_chat,    0, "option_chat            — 0=show chat effects, 1=hide"),
        # option_run (173) skipped — sent by sync_run_varp_login()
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
        pv.set_varp(varp_id, value, force=True)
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
    session.current_toplevel = toplevel
    for sub_if, child, _ in gf.overlays:
        if_open_overlay(session, sub_if, (toplevel, child), send=_send)

    for packet, payload, description in gameframe_flag_packets():
        _send(packet, payload, description)

    if bus is not None:
        bus.publish_unbound("player_login", session=session, send=_send)
    for prot, payload, desc in pv.flush_changed():
        _send(prot, payload, desc)

    # 5. RUNCLIENTSCRIPT 2498 — UI init (rsmod sends (2498, 1, 0, 0))
    _send(*script_packets.run_client_script(2498, 1, 0, 0),
          "CS2_2498_UI_INIT")

    # 6. Camera reset (no payload)
    _send(*camera_reset(), "CAM_RESET")

    # 7. RUNCLIENTSCRIPT 828 — (rsmod sends (828, 1))
    _send(*script_packets.run_client_script(828, 1),
          "CS2_828")

    # 8. RUNCLIENTSCRIPT 5141 — (rsmod sends (5141) with no args)
    _send(*script_packets.run_client_script(5141),
          "CS2_5141")

    # 9. RUNCLIENTSCRIPT 626 — [clientscript,login]
    #    Sets camera zoom limits: small_min=128, small_max=896,
    #    big_min=128, big_max=896 via ~script605.
    #    Without this, scroll zoom is clamped to 0 (no zoom).
    _send(*script_packets.run_client_script(626),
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
    _send(*script_packets.run_client_script(876, 0, 0, session.username or "", "REGULAR"),
          "CS2_876_LOGIN_INIT")

    # 10. Player right-click ops (from rsmod LoginScript.sendPlayerOps)
    for slot, label in ((2, None), (3, "Follow"), (4, "Trade with"), (5, None), (8, "Report")):
        _send(*player_packets.player_op(slot, label), f"SET_PLAYER_OP({slot}={label or 'null'})")

    for stat_id in range(NUM_STATS):
        send_stat(session, stat_id, write=write_packet)

    sync_run_weight(session, write=write_packet)
    send_run_energy(session, write=write_packet)
    _send(*player_packets.reset_animations(), "RESET_ANIMS")
    _send(*player_packets.minimap(0), "MINIMAP(0)")

    # 14. Login clientscripts — from live capture. These are sent after
    #     the gameframe, stats, and energy blocks.
    #
    # map_clock is the server tick counter; combat_level is the player's
    # combat level. Both are used by the orb regen timer scripts.
    map_clock = getattr(session, "map_clock", 0)
    combat_level = getattr(session, "combat_level", 3)

    # PvP icons layout (script 385) — initialise PvP skull/level icons
    _send(*script_packets.run_client_script(385, 1),    # pvp_icons_layout(true)
          "CS2_385_PVP_ICONS_LAYOUT")

    # Orb regen timer syncs (scripts 4717/4722) — sync HP/spec orb
    # countdowns with the game clock; sent after orbs overlay opens
    _send(*script_packets.run_client_script(4717, map_clock),
          "CS2_4717_HP_ORB_SYNC")
    _send(*script_packets.run_client_script(4722, map_clock),
          "CS2_4722_SPEC_ORB_SYNC")

    # Health regen timer (script 4716) — HP regen countdown in orbs
    #   args: (regen_interval_ticks=100, map_clock)
    _send(*script_packets.run_client_script(4716, 100, map_clock),
          "CS2_4716_HEALTH_REGEN_TIMER")

    # Spec regen timer (script 4721) — spec energy regen countdown
    #   args: (regen_interval_ticks=50, map_clock)
    _send(*script_packets.run_client_script(4721, 50, map_clock),
          "CS2_4721_SPEC_REGEN_TIMER")

    # PvP icons combat level range (script 5224)
    _send(*script_packets.run_client_script(5224, combat_level),
          "CS2_5224_PVP_COMBAT_RANGE")

    # Stat boosts HUD timers (scripts 4517/4518) — restore rates for
    #   the stat boost countdown overlay
    #   4517(type=0, rate=100, cycles_to_next=50)
    #   4518(restore_down_rate=100, cycles_to_next=100)
    _send(*script_packets.run_client_script(4517, 0, 100, 50),
          "CS2_4517_STAT_BOOST_RESTORE_UP")
    _send(*script_packets.run_client_script(4518, 100, 100),
          "CS2_4518_STAT_BOOST_RESTORE_DOWN")

    # Buff bar init (scripts 5937/5929) — initialise buff bar layout
    _send(*script_packets.run_client_script(5937),
          "CS2_5937_BUFF_BAR_LAYOUT")
    _send(*script_packets.run_client_script(5929),
          "CS2_5929_BUFF_BAR_INIT")

    # Music tab init (script 3932) — populate jukebox track list
    _send(*script_packets.run_client_script(3932),
          "CS2_3932_MUSIC_TAB_INIT")

    logger.info(f"[{session.username}] Login sequence: {pw.byte_offset - start_offset}B total")
    return bytes(packets)


class PlayerLoginProcess:
    def __init__(self, players, player_registry, bus, combat_system,
                 gameframe, varbit_store, build_area, logout_process,
                 read_client_packets, account_loader=None):
        self._players = players
        self.player_registry = player_registry
        self.account_loader = account_loader
        self.bus = bus
        self.combat_system = combat_system
        self.gameframe = gameframe
        self.varbit_store = varbit_store
        self.build_area = build_area
        self.logout_process = logout_process
        self._read_client_packets = read_client_packets
        self._next_index = 1
        self._pending_logins = deque()

    def find_player(self, username):
        key = account_key(username)
        for player in reversed(self._players.values()):
            if (player.logged_in or player.fully_ready) and account_key(player.username) == key:
                return player
        return None

    def allocate_player_index(self) -> int | None:
        for _ in range(PROTOCOL_CAPACITY - 1):
            index = self._next_index
            self._next_index = index % (PROTOCOL_CAPACITY - 1) + 1
            if index not in self._players and self.player_registry.get_info(index) is None:
                return index
        return None

    async def add_player(self, session):
        existing = self.find_player(session.username)
        if existing is not None:
            self.logout_process.save_before_relogin(existing)

        self._players[session.player_index] = session
        try:
            await self._prepare(session)
        except (Exception, asyncio.CancelledError):
            self.logout_process.queue_logout(session, reason="login_setup_failed")
            raise
        self._pending_logins.append(session)

    async def _prepare(self, session):
        logger.info(
            f"Player '{session.username}' added at index {session.player_index} "
            f"(visible to tick loop, but gated: rebuild_sent={session.rebuild_sent} "
            f"fully_ready={session.fully_ready})"
        )

        loaded_save = None
        if self.account_loader is not None:
            loaded_save = self.account_loader.load(session.username)
        session.login_is_new = loaded_save is None
        if loaded_save is not None:
            login_x = loaded_save.get("cur_x", 3222)
            login_z = loaded_save.get("cur_z", 3218)
            login_level = loaded_save.get("cur_level", 0)
        else:
            login_x, login_z, login_level = 3222, 3218, 0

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

        from engine.world import current_world
        manager = current_world().instance_manager
        if manager is not None:
            login_x, login_z, login_level = manager.login_position(login_x, login_z, login_level)
            if loaded_save:
                loaded_save.update(cur_x=login_x, cur_z=login_z, cur_level=login_level)
        await self.build_area.initialize(session, login_x, login_z, login_level,
                                         self.player_registry)

        interface_id = self.gameframe.toplevel_id or 161
        top_packet, if_payload = interface_output.open_top(interface_id)
        send_packet(session, top_packet, if_payload, "IF_OPENTOP")
        await session.writer.drain()
        logger.info(
            f"Sent IF_OPENTOP interface={interface_id} payload={if_payload.hex()} "
            f"(packet_count_so_far={session.packet_writer.packet_count})"
        )

        session._gameframe = self.gameframe
        session.ui = InterfaceState(self.bus)
        session.ui.set_top_level(interface_id)
        session.current_toplevel = interface_id
        session.varps = PlayerVarps(self.varbit_store)
        session.npc_info_state = NpcInfoState()

        self.combat_system.init_session(session)

        if loaded_save is not None:
            self.account_loader.apply_entity(session, loaded_save)
            restore_private_filter(session, loaded_save.get("varps"))

        send_login_packets(session, bus=self.bus, write=session.writer.write)
        await session.writer.drain()

        sync_run_varp_login(session)

        session._login_varp_baseline = dict(session.varps.varps)
        # The private preference was restored early, so it is never a template default.
        session._login_varp_baseline.pop(_v.chat_filter_clan, None)

        if loaded_save is not None:
            await self._restore_settings(session, loaded_save)

        session.player_info_state.set_move_speed(2 if session.running else 1)
        await self._send_initial_tick(session)

        if welcome_screen.should_show(session):
            welcome_screen.show_welcome_screen(session)

    async def _restore_settings(self, session, loaded_save):
        self.account_loader.apply_varps(session, loaded_save)
        # A corrupt saved mode must not reappear when the other parent bits are restored.
        if _v.chat_filter_clan in (loaded_save.get("varps") or {}):
            session.varps.set_varbit(varbits.chat_filter_private, get_social(session).private_filter)
        for prot, payload, desc in session.varps.flush_changed():
            send_packet(session, prot, payload, desc)
        await session.writer.drain()

        send_packet(session,
            *script_packets.run_client_script(
                876, 0, 0, session.username or "", "REGULAR"),
            "CS2_876_SETTINGS_RESYNC")
        await session.writer.drain()

        from api.inv_plugin.combat_equipment_ops import (
            after_equipment_change)
        after_equipment_change(self.combat_system.equip_ctx, session)
        await session.writer.drain()

    async def _send_initial_tick(self, session):
        tick_data = write_actor_updates(session)
        session.player_info_state.clear_pending()
        await session.writer.drain()
        session.ticks_sent += 1
        logger.info(
            f"[{session.username}] Initial tick: {len(tick_data)}B  "
            f"hex={tick_data[:32].hex()} "
            f"(packet_count_so_far={session.packet_writer.packet_count})"
        )

    def process(self):
        """Publish prepared sessions after logout, before post-tick output."""
        admitted = []
        for _ in range(min(len(self._pending_logins), 100)):
            session = self._pending_logins.popleft()
            if not session.logged_in:
                continue
            if (self._players.get(session.player_index) is not session
                    or session.writer.is_closing() or session.reader.at_eof()):
                self.logout_process.queue_logout(session, reason="login_closed")
                continue

            self.player_registry.register(session.player_index, session.player_info_state)
            session.fully_ready = True
            try:
                occupy_player_tile(session)
                self.bus.publish_unbound("session_engine_login",
                                         session=session, players=self._players)
            except Exception:
                session.fully_ready = False
                logger.exception("Engine login failed for %s", session.username)
                self.logout_process.queue_logout(session, reason="engine_login_error")

            if session.logged_in:
                asyncio.create_task(self._read_client_packets(session))
                admitted.append(session)
            else:
                release_player_tile(session)
                self.player_registry.unregister(session.player_index)
        return admitted
