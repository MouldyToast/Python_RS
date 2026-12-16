"""
script_dsl.py — event handler registration helpers.

Python equivalent of OpenRune's api/script/src/main/kotlin/org/rsmod/api/script/
*ScriptEventExtensions.kt files.  Each function below maps 1:1 to an OpenRune
DSL function, resolves symbolic names to numeric IDs using our existing
dumps_loader / entity_defs, and registers the handler on the EventBus.

Name resolution:
  OpenRune uses RSCM.asRSCM(RSCMType.COMPONENT) etc. to turn string
  identifiers like "combat_interface:retaliate" into packed integer IDs.
  We use our existing DumpsLoader (component.sym, npc.sym, obj.sym, etc.)
  and EntityDefs for the same purpose.  init_resolver() wires these at boot.

Usage in a content script:
    from engine.events.event_bus import PluginScript
    from api.script.script_dsl import on_if_button, on_op_npc_generic

    class CombatPlugin(PluginScript):
        def startup(self, bus, server):
            on_op_npc_generic(bus, 2, "attack",
                lambda session, npc, info: handle_attack(session, info))
            on_if_button(bus, "combat_interface:retaliate",
                lambda session, op, sub: toggle_auto_retaliate(session))

Handler signatures:
  Every handler receives **kwargs from the bus.publish() call.  The kwargs
  depend on the event type — see the publish-side code in game_server.py
  and interaction_dispatcher.py for the exact keyword arguments.

  Common patterns:
    if_button:    handler(session, op, sub)
    npc_op{N}:    handler(session, npc, info)
    loc_op{N}:    handler(session, info)
    npc_t:        handler(session, npc, info)
    player_login: handler(session)   (unbound)

Which events the engine actually publishes
------------------------------------------
This file is a 1:1 port of OpenRune's DSL surface, so it declares more
events than the engine currently emits. Registering on an unemitted
event succeeds silently and never fires — a handler that looks correct
and does nothing. Functions marked NOT WIRED below are safe to write
against, but wire the publish side first.

  LIVE   npc_op{N}[_text], loc_op{N}[_text], obj_op{N}[_text]
             — interaction_ops.resolve_npc_op_event +
               interaction_dispatcher (deferred until adjacent)
         held_op{N}, worn_op{N}   — combat_equipment_ops (:113, :227)
         if_button                — player_input_process:246
         if_button_t, held_u      — player_input_process:308, :358
         npc_t, npc_t_specific    — interaction_dispatcher:222, :228
         player_login             — player_login_process
         session_logout           — player_logout_process
         player_tick              — player_main_process
         npc_death                — npc_death
         special_attack_adjust_cost — special_attack_energy
         instance_*               — instance_manager (dynamic event_type)

  NOT WIRED (no publisher anywhere in the tree)
         player_init, game_startup, wearpos_change,
         if_open, if_close, if_drag,
         player_timer, player_soft_timer, npc_timer, npc_timer_type,
         npc_hit_modify, npc_hit_impact,
         player_queue, npc_queue, command,
         loc_u, npc_u, npc_u_specific

Verified by cross-referencing every publish()/publish_unbound() call
site against every subscribe() in this file. Re-run that check before
trusting this table after engine work.
"""

import logging

from engine.events.event_bus import EventBus

logger = logging.getLogger("rsprox.dsl")

__all__ = [
    "init_resolver",
    # NPC ops
    "on_op_npc", "on_op_npc_named", "on_op_npc_generic",
    "on_op_npc_t", "on_op_npc_t_specific",
    # Loc ops
    "on_op_loc", "on_op_loc_named", "on_op_loc_generic",
    # Obj (ground item) ops
    "on_op_obj", "on_op_obj_generic",
    # Held (inventory item) ops
    "on_op_held", "on_op_held_named",
    # Worn item ops
    "on_op_worn",
    # Interface events
    "on_if_button", "on_if_button_id",
    "on_if_open", "on_if_close",
    "on_if_button_t", "on_if_drag", "on_if_drag_id",
    # Player lifecycle
    "on_player_login", "on_player_logout", "on_player_init",
    "on_game_startup",
    # Equipment
    "on_wearpos_change",
    # Timers
    "on_player_timer", "on_npc_timer", "on_npc_timer_specific",
    # Hits
    "on_modify_npc_hit", "on_npc_hit",
    # Commands
    "on_command",
]


# ───────────────────────────────────────────────────────────────
# Name resolution (maps OpenRune's RSCM to our dumps_loader)
# ───────────────────────────────────────────────────────────────

_resolver = None


def init_resolver(dumps_loader, entity_defs):
    """Called once at server startup to wire name resolution.

    Must be called before any DSL functions that take string names.
    After this, symbolic names like 'combat_interface:retaliate' resolve
    to numeric IDs via our existing osrs-dumps data.

    Wire-up (in GameServer.__init__):
        from api.script.script_dsl import init_resolver
        init_resolver(self.dumps_loader, self.entity_defs)
    """
    global _resolver
    _resolver = _Resolver(dumps_loader, entity_defs)
    logger.info(f"script_dsl: resolver initialized "
                f"({len(_resolver.component_ids)} components, "
                f"{len(_resolver.npc_syms)} npcs, "
                f"{len(_resolver.obj_syms)} objs, "
                f"{len(_resolver.loc_syms)} locs)")


_ENTITY_SYM_CACHE = {}          # {(dumps_path, filename): {name: id}}


def _load_entity_syms(loader, filename):
    """{sym_name: id} from osrs-dumps/symbols/<filename>.

    Memoised on (path, filename). Returns {} — never raises — if the
    loader or the file is absent; a missing sym file then surfaces as a
    KeyError naming the sym at registration, which is the failure we
    want, rather than an import-time crash.
    """
    if loader is None:
        return {}
    key = (str(getattr(loader, "path", "")), filename)
    cached = _ENTITY_SYM_CACHE.get(key)
    if cached is not None:
        return cached
    out = {}
    lines = getattr(loader, "_sym_lines", None)
    if lines is not None:
        for parts in lines(filename):
            if parts[0].isdigit():
                out[parts[1]] = int(parts[0])
    _ENTITY_SYM_CACHE[key] = out
    logger.info(f"  {filename}: {len(out)} syms")
    return out


class _Resolver:
    """Name → numeric ID resolution.

    Maps OpenRune's RSCMType to our data sources:
      RSCMType.COMPONENT → DumpsLoader.component_ids
      RSCMType.NPC       → DumpsLoader npc.sym
      RSCMType.OBJ       → DumpsLoader obj.sym
      RSCMType.LOC       → DumpsLoader loc.sym
      RSCMType.INTERFACE → DumpsLoader interface.sym
    """

    def __init__(self, loader, defs):
        self.loader = loader
        self.defs = defs
        # component.sym: "combat_interface:retaliate" → (iface, child)
        self.component_ids = getattr(loader, "component_ids", {}) or {}
        # Build sym→id maps from the dumps data
        self.npc_syms = {}
        self.obj_syms = {}
        self.loc_syms = {}
        self.interface_ids = {}
        if loader is not None:
            self._build_sym_maps(loader)

    def _build_sym_maps(self, loader):
        # npc/obj/loc sym tables are NOT on DumpsLoader — it only parses
        # varp/varbit/varc/clientscript/interface/component. The three
        # entity sym files are read straight off disk here, memoised per
        # dumps path so the second init_resolver() call (game_server.py
        # ~616 then ~817) does not re-read 130k lines.
        #
        # osrs-dumps/symbols/{npc,obj,loc}.sym are fully named in rev
        # 239 — loc.sym alone is 62,193 named entries. This is the same
        # data api/parsers/sym_resolve._sym reads for ::npc / ::obj.
        for attr, filename in (("npc_syms", "npc.sym"),
                               ("obj_syms", "obj.sym"),
                               ("loc_syms", "loc.sym")):
            setattr(self, attr, _load_entity_syms(loader, filename))
        # interface.sym: "combat_interface" → 593. interface_NAMES is
        # the name→id direction; interface_IDS is id→name and reading it
        # here silently produced an empty map.
        for name, iid in getattr(loader, "interface_names", {}).items():
            if isinstance(iid, int):
                self.interface_ids[name] = iid
            elif isinstance(iid, tuple):
                self.interface_ids[name] = iid[0]

    def component(self, name):
        """'combat_interface:retaliate' → packed int (iface << 16 | child).
        OpenRune: RSCM.asRSCM(RSCMType.COMPONENT)"""
        pair = self.component_ids.get(name)
        if pair is None:
            raise KeyError(f"Unknown component: {name!r}")
        return (pair[0] << 16) | pair[1]

    def component_tuple(self, name):
        """'combat_interface:retaliate' → (iface_id, child_id)."""
        pair = self.component_ids.get(name)
        if pair is None:
            raise KeyError(f"Unknown component: {name!r}")
        return pair

    def interface(self, name):
        """'combat_interface' → interface_id.
        OpenRune: RSCM.asRSCM(RSCMType.INTERFACE)"""
        iid = self.interface_ids.get(name)
        if iid is None:
            raise KeyError(f"Unknown interface: {name!r}")
        return iid

    def npc(self, name):
        """'hans' → 3105."""
        nid = self.npc_syms.get(name)
        if nid is None:
            raise KeyError(f"Unknown npc sym: {name!r}")
        return nid

    def obj(self, name):
        oid = self.obj_syms.get(name)
        if oid is None:
            raise KeyError(f"Unknown obj sym: {name!r}")
        return oid

    def loc(self, name):
        lid = self.loc_syms.get(name)
        if lid is None:
            raise KeyError(f"Unknown loc sym: {name!r}")
        return lid


def resolve_sym(kind, name):
    """Public sym -> id for non-DSL callers (the skill framework).

    kind: 'loc' | 'obj' | 'npc' | 'interface' | 'component'
    Raises KeyError on an unknown name — a startup failure naming the
    sym beats a silently wrong id.
    """
    _check_resolver()
    fn = getattr(_resolver, kind, None)
    if fn is None:
        raise ValueError(f"resolve_sym: unknown kind {kind!r}")
    return fn(name)


def _check_resolver():
    if _resolver is None:
        raise RuntimeError(
            "script_dsl: init_resolver() not called yet — "
            "call it during server boot before registering handlers")


# ───────────────────────────────────────────────────────────────
# NPC ops (NpcScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_op_npc(bus, op, npc_id, handler):
    """Register handler for OPNPC{op} on a specific NPC type ID.
    OpenRune: onOpNpc1(type: NpcServerType, action)"""
    bus.subscribe(f"npc_op{op}", npc_id, handler)


def on_op_npc_named(bus, op, npc_sym, handler):
    """Same but resolves an NPC symbol name → ID first.
    OpenRune: onOpNpc1(internal: String, action)"""
    _check_resolver()
    bus.subscribe(f"npc_op{op}", _resolver.npc(npc_sym), handler)


def on_op_npc_generic(bus, op, op_text, handler):
    """Handler for ALL NPCs whose right-click op text matches.
    OpenRune uses content groups for this; we use op-text hashing
    since our data doesn't have content groups yet.
    Replaces: register_generic("npc", "attack", fn)."""
    bus.subscribe(f"npc_op{op}_text", hash(op_text.lower()), handler)


def on_op_npc_t(bus, component_name, handler):
    """OPNPCT default: spell/item-on-NPC for a component (any NPC).
    OpenRune: onOpNpcT(component: String, action)
    Key = packed component ID.
    Replaces: register_npct(fn) (but one handler per component
    instead of one global)."""
    _check_resolver()
    key = _resolver.component(component_name)
    bus.subscribe("npc_t", key, handler)


def on_op_npc_t_id(bus, component_packed, handler):
    """Same but with a pre-packed component ID."""
    bus.subscribe("npc_t", component_packed, handler)


def on_op_npc_t_specific(bus, npc_id, component_name, handler):
    """OPNPCT for a specific (NPC type, component) pair.
    OpenRune: onOpNpcT(type: NpcServerType, component: String, action)
    Key = compose_key(npc_id, component_packed)."""
    _check_resolver()
    comp = _resolver.component(component_name)
    bus.subscribe("npc_t_specific",
                  EventBus.compose_key(npc_id, comp), handler)


# ───────────────────────────────────────────────────────────────
# LOC ops (LocScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_op_loc(bus, op, loc_id, handler):
    """OPLOC{op} for a specific loc type ID.
    OpenRune: onOpLoc1(type: ObjectServerType, action)"""
    bus.subscribe(f"loc_op{op}", loc_id, handler)


def on_op_loc_named(bus, op, loc_sym, handler):
    """Same with symbol name resolution.
    OpenRune: onOpLoc1(type: String, action)"""
    _check_resolver()
    bus.subscribe(f"loc_op{op}", _resolver.loc(loc_sym), handler)


def on_op_loc_generic(bus, op, op_text, handler):
    """Handler for ALL locs whose right-click op text matches.
    Replaces: register_generic("loc", "open", fn)."""
    bus.subscribe(f"loc_op{op}_text", hash(op_text.lower()), handler)


# ───────────────────────────────────────────────────────────────
# OBJ (ground item) ops (ObjScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_op_obj(bus, op, obj_id, handler):
    """OPOBJ{op} for a specific ground item type.
    OpenRune: onOpObj1(type: ItemServerType, action)"""
    bus.subscribe(f"obj_op{op}", obj_id, handler)


def on_op_obj_generic(bus, op, op_text, handler):
    """Handler for ALL ground items with a given op text.
    Replaces: register_generic("obj", "take", fn)."""
    bus.subscribe(f"obj_op{op}_text", hash(op_text.lower()), handler)


# ───────────────────────────────────────────────────────────────
# Held (inventory item) ops (HeldScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_if_subop(bus, obj_id, op, handler):
    """Register a handler for IF_SUBOP (item submenu clicks).

    handler(session, obj, op, subop, sub, **kw) is called when the
    player clicks a submenu entry on an item with the matching
    (obj_id, op).  ``subop`` is the 1-based submenu index from
    the item's isubop definition in dump.obj.
    """
    from engine.events.event_bus import EventBus
    bus.subscribe("if_subop", EventBus.compose_key(obj_id, op),
                  handler)


def on_op_held(bus, op, obj_id, handler):
    """Inventory item op for a specific item type.
    OpenRune: onOpHeld1(type: ItemServerType, action)"""
    bus.subscribe(f"held_op{op}", obj_id, handler)


def on_op_held_named(bus, op, obj_sym, handler):
    """Same with symbol name resolution.
    OpenRune: onOpHeld1(type: String, action)"""
    _check_resolver()
    bus.subscribe(f"held_op{op}", _resolver.obj(obj_sym), handler)


# ───────────────────────────────────────────────────────────────
# Worn item ops (WornObjScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_op_worn(bus, op, obj_id, handler):
    """Equipment slot item op for a specific item type.
    OpenRune: onOpWorn1(type: String, action)"""
    bus.subscribe(f"worn_op{op}", obj_id, handler)


# ───────────────────────────────────────────────────────────────
# Interface events (InterfaceScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_if_button(bus, component_name, handler):
    """Overlay or modal button click, by component name.
    OpenRune: onIfOverlayButton(button: String, action)
    Key = packed component (iface << 16 | child).
    Replaces: BUTTON_HANDLERS[(iface, child)] = fn."""
    _check_resolver()
    key = _resolver.component(component_name)
    bus.subscribe("if_button", key, handler)


def on_if_button_id(bus, iface, child, handler):
    """Same but with raw numeric IDs.
    Used by auto-generated varp handlers and code that already
    has resolved IDs."""
    bus.subscribe("if_button", (iface << 16) | child, handler)


def on_if_buttonx_id(bus, iface, child, handler):
    """Opt-in item-aware button routing; False leaves the ordinary button handler."""
    bus.subscribe("if_buttonx", (iface << 16) | child, handler)


def on_if_button_id_if_absent(bus, iface, child, handler):
    """Register only if no handler exists (setdefault semantics).
    Used by auto-generated handlers — manual entries win.
    Replaces: BUTTON_HANDLERS.setdefault((iface, child), fn)."""
    return bus.subscribe_if_absent(
        "if_button", (iface << 16) | child, handler)


def on_if_open(bus, interface_name, handler):
    """Interface opened (sub opened on an overlay/modal target).
    OpenRune: onIfOpen(type: String, action)

    NOT WIRED: nothing publishes "if_open".
    """
    _check_resolver()
    iface_id = _resolver.interface(interface_name)
    bus.subscribe("if_open", iface_id, handler)


def on_if_open_id(bus, interface_id, handler):
    """Same with raw interface ID."""
    bus.subscribe("if_open", interface_id, handler)


def on_if_close(bus, interface_name, handler):
    """Interface closed.
    OpenRune: onIfClose(type: String, action)

    NOT WIRED: nothing publishes "if_close".
    """
    _check_resolver()
    iface_id = _resolver.interface(interface_name)
    bus.subscribe("if_close", iface_id, handler)


def on_if_close_id(bus, interface_id, handler):
    bus.subscribe("if_close", interface_id, handler)


def on_if_button_t(bus, sel_comp, tgt_comp, handler):
    """Interface button-on-target (spell/item targeting).
    OpenRune: onIfOverlayButtonT(selectedComponent, targetComponent, action)
    Key = compose_key(sel_packed, tgt_packed)."""
    _check_resolver()
    sel = _resolver.component(sel_comp)
    tgt = _resolver.component(tgt_comp)
    bus.subscribe("if_button_t", EventBus.compose_key(sel, tgt), handler)


def on_if_drag(bus, sel_comp, tgt_comp, handler):
    """Drag from one component slot to another (inventory swap).
    OpenRune: onIfOverlayDrag(selectedComponent, targetComponent, action)

    """
    _check_resolver()
    sel = _resolver.component(sel_comp)
    tgt = _resolver.component(tgt_comp)
    bus.subscribe("if_drag", EventBus.compose_key(sel, tgt), handler)


def on_if_drag_id(bus, sel_packed, tgt_packed, handler):
    """on_if_drag by packed component id ((iface << 16) | child) rather
    than resolver name — the api/config/refs.py path, same relationship
    on_if_button_id has to on_if_button.

    Handler kwargs (from PlayerInputProcess._handle_if_buttond):
      session=, sel_comp=, tgt_comp=, sel_sub=, sel_obj=,
      tgt_sub=, tgt_obj=
    """
    bus.subscribe(
        "if_drag", EventBus.compose_key(sel_packed, tgt_packed), handler)


# ───────────────────────────────────────────────────────────────
# Player lifecycle (unbound — all subscribers fire)
# (PlayerScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_player_login(bus, handler):
    """Fires when a player completes login.
    OpenRune: onPlayerLogin(action: SessionStateEvent.Login.() -> Unit)"""
    bus.subscribe_unbound("player_login", handler)


def on_player_logout(bus, handler):
    """Fires when a player disconnects.
    OpenRune: onPlayerLogout(action)

    The engine event is "session_logout" (PlayerLogoutProcess). This
    used to subscribe to "player_logout", which nothing publishes, so
    every handler registered through here was silently dead — which is
    why toa_party, combat_plugin, social and toa_instance all call
    bus.subscribe_unbound("session_logout", ...) directly instead.
    Those four call sites keep working unchanged; new content should
    use this function."""
    bus.subscribe_unbound("session_logout", handler)


def on_player_init(bus, handler):
    """Fires on first-time character creation / engine login.
    OpenRune: onPlayerInit(action)

    NOT WIRED: nothing publishes "player_init".
    """
    bus.subscribe_unbound("player_init", handler)


# ───────────────────────────────────────────────────────────────
# Server lifecycle (ServerEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_game_startup(bus, handler):
    """Server boot completed.
    OpenRune: onGameStartup(action: GameLifecycle.Startup.() -> Unit)

    NOT WIRED: nothing publishes "game_startup".
    """
    bus.subscribe_unbound("game_startup", handler)


# ───────────────────────────────────────────────────────────────
# Equipment events (WearposScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_wearpos_change(bus, handler):
    """Fires when any equipment slot changes.
    OpenRune: onWearposChange(action: HeldEquipEvents.WearposChange.() -> Unit)
    Handler signature: handler(session=, wearpos=)

    Wired by combat_equipment_ops.after_equipment_change, published
    just before its varp flush — varbits set by handlers ride the
    same packets. wearpos is always None ("equipment changed,
    recheck"); handlers recompute from session.worn rather than
    tracking slots.
    """
    bus.subscribe_unbound("wearpos_change", handler)


# ───────────────────────────────────────────────────────────────
# Player timers (PlayerScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_player_timer(bus, timer_name, handler):
    """Named player timer expiry.
    OpenRune: onPlayerTimer(timer: String, action)
    Handler signature: handler(session=)

    NOT WIRED: nothing publishes "player_timer".
    """
    bus.subscribe("player_timer", hash(timer_name), handler)


def on_player_soft_timer(bus, timer_name, handler):
    """Non-interruptible player timer.
    OpenRune: onPlayerSoftTimer(timer: String, action)

    NOT WIRED: nothing publishes "player_soft_timer".
    """
    bus.subscribe("player_soft_timer", hash(timer_name), handler)


# ───────────────────────────────────────────────────────────────
# NPC timers (NpcScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_npc_timer(bus, timer_name, handler):
    """Named NPC timer (any NPC type).
    OpenRune: onNpcTimer(timer: String, action)

    NOT WIRED: nothing publishes "npc_timer".
    """
    bus.subscribe("npc_timer", hash(timer_name), handler)


def on_npc_timer_specific(bus, npc_id, timer_name, handler):
    """Named NPC timer for a specific NPC type.
    OpenRune: onNpcTimer(npc: NpcServerType, timer: String, action)

    NOT WIRED: nothing publishes "npc_timer_type".
    """
    bus.subscribe("npc_timer_type",
                  EventBus.compose_key(npc_id, hash(timer_name)),
                  handler)


# ───────────────────────────────────────────────────────────────
# NPC hit events (NpcScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_modify_npc_hit(bus, npc_id, handler):
    """Pre-damage modification hook — modify a hit before it applies.
    OpenRune: onModifyNpcHit(type: NpcServerType, action)
    Handler signature: handler(npc=, hit=) → may mutate hit

    NOT WIRED: nothing publishes "npc_hit_modify".
    """
    bus.subscribe("npc_hit_modify", npc_id, handler)


def on_npc_hit(bus, npc_id, handler):
    """Post-damage impact hook — fires when hitsplat displays.
    OpenRune: onNpcHit(type: NpcServerType, action)
    Handler signature: handler(npc=, hit=, source_session=)

    NOT WIRED: nothing publishes "npc_hit_impact".
    """
    bus.subscribe("npc_hit_impact", npc_id, handler)


# ───────────────────────────────────────────────────────────────
# Player queues (PlayerScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_player_queue(bus, queue_name, handler):
    """Named player queue fires.
    OpenRune: onPlayerQueue(queue: String, action)

    NOT WIRED: nothing publishes "player_queue".
    """
    bus.subscribe("player_queue", hash(queue_name), handler)


def on_player_queue_with_args(bus, queue_name, handler):
    """Same, but the handler receives typed args.
    OpenRune: onPlayerQueueWithArgs(queue: String, action)

    NOT WIRED: nothing publishes "player_queue".
    """
    bus.subscribe("player_queue", hash(queue_name), handler)


# ───────────────────────────────────────────────────────────────
# NPC queues (NpcScriptEventExtensions.kt)
# ───────────────────────────────────────────────────────────────

def on_npc_queue(bus, queue_name, handler):
    """Named NPC queue fires.
    OpenRune: onNpcQueue(type: String, action)

    NOT WIRED: nothing publishes "npc_queue".
    """
    bus.subscribe("npc_queue", hash(queue_name), handler)


# ───────────────────────────────────────────────────────────────
# Commands (ScriptEventExtensions.kt onCommand)
# ───────────────────────────────────────────────────────────────

def on_command(bus, name, handler):
    """Chat command (::name).
    OpenRune: onCommand(command: String, build)
    This supplements commands.py — both systems can coexist.
    Handler signature: handler(session=, server=, args=)

    NOT WIRED: nothing publishes "command" — use commands.py.
    """
    bus.subscribe("command", hash(name.lower()), handler)


# ───────────────────────────────────────────────────────────────
# Item-on-item, item-on-loc, item-on-npc (U events)
# ───────────────────────────────────────────────────────────────

def on_op_held_u(bus, obj1_id, obj2_id, handler):
    """Use inventory item on another inventory item.
    OpenRune: onOpHeldU(first: ItemServerType, second: ItemServerType, action)
    Key = compose_key(obj1, obj2) — order-sensitive."""
    bus.subscribe("held_u",
                  EventBus.compose_key(obj1_id, obj2_id), handler)


def on_op_loc_u(bus, loc_id, handler):
    """Use ANY inventory item on a specific loc — "plugin owns the
    loc" shape (runecrafting ruins/altars). One handler per loc id;
    it inspects info["obj"], verifies the item is actually held (the
    id is client-supplied), and must send its own "Nothing
    interesting happens." on rejection — a claimed loc suppresses
    the engine default.

    Wired by InteractionDispatcher (OPLOCT, op="t"): fires after the
    walk through the standard InteractionState pipeline, probed
    AFTER "loc_u_obj". Handler signature:
    handler(session=, dispatcher=, info=, interaction=, tick=) —
    info carries id/base_id/x/z/obj/sub/defn. For multilocs, register
    the VARIANT ids (resolution happens before the probe); the base
    id is a harmless extra.

    SIGNATURE CHANGE from the pre-OPLOCT stub: the obj_id parameter
    is gone — that compose_key(loc, obj) key was never published.
    """
    bus.subscribe("loc_u", loc_id, handler)


def on_op_loc_u_obj(bus, obj_id, handler):
    """Use a specific inventory item on ANY loc — "plugin owns the
    item" shape (the cooking raw-food-on-range pattern). Probed
    FIRST, before per-loc "loc_u" handlers: claiming an obj id
    globally outprioritises every loc claim for it, so prefer
    on_op_loc_u unless the item genuinely acts on many locs. Same
    wiring, signature and verify/reject duties as on_op_loc_u; the
    handler checks info["id"] is a loc it serves.
    """
    bus.subscribe("loc_u_obj", obj_id, handler)


def on_op_npc_u(bus, npc_id, handler):
    """Use item on NPC (default, any item).
    OpenRune: onOpNpcU(npcType: NpcServerType, action)

    NOT WIRED: nothing publishes "npc_u".
    """
    bus.subscribe("npc_u", npc_id, handler)


def on_op_npc_u_specific(bus, npc_id, obj_id, handler):
    """Use a specific item on a specific NPC.
    OpenRune: onOpNpcU(npcType, objType, action)

    NOT WIRED: nothing publishes "npc_u_specific".
    """
    bus.subscribe("npc_u_specific",
                  EventBus.compose_key(npc_id, obj_id), handler)
