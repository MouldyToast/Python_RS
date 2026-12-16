"""Dispatch decoded world interactions to gameplay handlers."""

import logging

from engine.game.inv import INV_INVENTORY
from engine.game.movement.route_request import RouteRequestCoord, RouteRequestLoc, RouteRequestPathingEntity
from engine.map.coord_grid import CoordGrid
from engine.interact.interaction_state import request_route
from api.player.vars.player_common_var_extensions import ctrl_move_speed
from net.protocol import interaction_binding

logger = logging.getLogger("rsprox.interact")
_INVENTORY_COMPONENT = 149 << 16


def _inventory_target_source_matches(session, info):
    inventory = session.invs.get(INV_INVENTORY)
    slot = info["sub"]
    item = inventory[slot] if inventory is not None and 0 <= slot < len(inventory) else None
    return item is not None and item[0] == info["obj"]


class InteractionDispatcher:
    def __init__(self, entity_defs, npc_world, send_message=None,
                 players=None, ground_objs=None):
        """
        entity_defs  — EntityDefs (names, ops, examine text)
        npc_world    — NpcWorld (index → live NPC)
        send_message — fn(session, text) that sends MESSAGE_GAME
        """
        self.defs = entity_defs
        self.npc_world = npc_world
        self.ground_objs = ground_objs
        self.send_message = send_message or (lambda s, t: None)
        self.players = players   # {slot_id: session} — OPPLAYERT
        self.bus = None  # set by GameServer after construction
        # Multiloc resolution table — built at startup by
        # build_multiloc_table(). Maps base loc_id → resolution info.
        # {base_loc_id: ("varbit"|"varp", var_id, {value: resolved_loc_id}, default_loc|None)}
        self._multiloc_table = {}

    def _resolve_multiloc(self, session, loc_id):
        """Resolve a multiloc base to its current variant for this player.

        Returns the resolved loc_id, or None if the var value has no
        mapping (loc is invisible / not interactable at this state).
        """
        entry = self._multiloc_table.get(loc_id)
        if entry is None:
            return None
        var_kind, var_id, locs, default_loc = entry
        if var_kind == "varbit":
            value = session.varps.get_varbit(var_id)
        else:
            value = session.varps.get_varp(var_id)
        resolved = locs.get(value, default_loc)
        if resolved is not None:
            logger.debug(
                f"multiloc {loc_id} → {resolved} "
                f"({var_kind} {var_id} = {value})")
        return resolved

    def handles(self, opcode):
        return interaction_binding(opcode) is not None

    def handle(self, session, opcode, payload):
        """Dispatch a revision 243 interaction packet."""
        packet = interaction_binding(opcode)
        if packet is None:
            return False

        if session.is_delayed:
            return True

        info = packet.decode(payload)
        return self._dispatch(session, packet.kind, packet.op, info, packet.name)

    def _dispatch(self, session, kind, op, info, packet_name):
        if kind == "npc" and op == "t":
            npc = self.npc_world.get(info["index"])
            if npc is None:
                logger.info(f"[{session.username}] {packet_name} index="
                            f"{info['index']} — no such NPC")
                return True
            info["npc"] = npc
            logger.info(
                f"[{session.username}] {packet_name} {npc.name} "
                f"(npc {npc.type_id}, slot {npc.slot_id}) — component "
                f"{info['component'] >> 16}:{info['component'] & 0xFFFF}")
            handled = False
            if self.bus is not None:
                packed_component = info["component"]
                from engine.events.event_bus import EventBus
                handled = self.bus.publish(
                    "npc_t_specific",
                    EventBus.compose_long_key(npc.type_id, packed_component),
                    session=session, npc=npc, info=info)
                if not handled and self.bus.keyed.contains("npc_ap_t", packed_component):
                    self._approach_npc_component(session, npc, info)
                    return True
                if not handled:
                    handled = self.bus.publish(
                        "npc_t", packed_component,
                        session=session, npc=npc, info=info)
            if not handled:
                logger.info(
                    f"[{session.username}]   ↳ unhandled {packet_name}: "
                    f"component {info['component'] >> 16}:"
                    f"{info['component'] & 0xFFFF} on npc "
                    f"{npc.type_id}")
            return True
        if kind == "loc" and op == "t":
            # Item-on-loc uses the same walk-to and arrival handling as loc clicks.
            if info["component"] == _INVENTORY_COMPONENT and not _inventory_target_source_matches(session, info):
                return True
            info.update(subop=0, op="t")
            self._handle_locobj(session, "loc", "t", info)
            return True
        if kind == "obj" and op == "t":
            # Ground item handlers own range and visibility checks for targeted actions.
            logger.info(
                f"[{session.username}] {packet_name} obj {info['id']} @ "
                f"({info['x']},{info['z']}) — component "
                f"{info['component'] >> 16}:{info['component'] & 0xFFFF}")
            handled = False
            if self.bus is not None:
                handled = self.bus.publish(
                    "obj_t", info["component"],
                    session=session, info=info)
            if not handled:
                logger.info(
                    f"[{session.username}]   ↳ unhandled {packet_name}: "
                    f"component {info['component'] >> 16}:"
                    f"{info['component'] & 0xFFFF}")
            return True
        if kind == "player" and op == "t":
            target = (self.players or {}).get(info["index"])
            if target is None or target is session:
                logger.info(f"[{session.username}] {packet_name} index="
                            f"{info['index']} — no such player")
                return True
            logger.info(
                f"[{session.username}] {packet_name} {target.username} "
                f"(index {info['index']}) — component "
                f"{info['component'] >> 16}:{info['component'] & 0xFFFF}")
            handled = False
            if self.bus is not None:
                handled = self.bus.publish(
                    "player_t", info["component"],
                    session=session, target=target, info=info)
            if not handled:
                logger.info(
                    f"[{session.username}]   ↳ unhandled {packet_name}: "
                    f"component {info['component'] >> 16}:"
                    f"{info['component'] & 0xFFFF}")
            return True
        if op == "examine":
            text = self.defs.get_examine(kind, info["type_id"])
            logger.info(f"[{session.username}] {packet_name} "
                        f"{self.defs.fmt(kind, info['type_id'])} → \"{text}\"")
            self.send_message(session, text)
            return True

        if kind == "player":
            self._handle_player(session, op, info)
            return True
        info["op"] = op
        if kind == "npc":
            self._handle_npc(session, op, info)
        else:
            self._handle_locobj(session, kind, op, info)
        return True

    def _handle_player(self, session, op, info):
        index = info["index"]
        target = (self.players or {}).get(index)
        if (target is None or target is session or not target.logged_in or not target.fully_ready
                or target.cur_level != session.cur_level
                or index not in session.player_info_state._high_res_set):
            return
        logger.info("[%s] OPPLAYER%s %s (index %s)", session.username, op, target.username, index)
        if self.bus is not None and self.bus.publish("player_op", op, session=session, target=target, info=info):
            return
        if op == 3:  # Follow
            from api.player_output.ui_api import clear_pending_action
            from api.combat.combat_commons import cancel
            clear_pending_action(session, self.bus)
            cancel(session)
            session.follow_target = target
            self._walk_adjacent(session, target, info)
        elif op == 4:
            self.send_message(session, "Trading is currently unavailable.")
        elif op == 8:
            self.send_message(session, "Player reporting is currently unavailable.")

    def _approach_npc_component(self, session, npc, info):
        from api.combat.combat_commons import cancel
        from api.player_output.ui_api import clear_pending_action
        from engine.interact.interaction_state import InteractionState

        clear_pending_action(session, self.bus)
        cancel(session)
        # A dedicated component operation can override a spellbook combat
        # classification. Both use the approach range and line-of-sight gate.
        event = "npc_t" if self.bus.keyed.contains("npc_t", info["component"]) else "npc_ap_t"
        session.interaction = InteractionState(
            kind="npc", op="t", bus_event=event, bus_key=info["component"],
            bus_kwargs={"npc": npc, "info": info}, target_npc=npc, is_pathing=True,
            target_x=npc.cur_x, target_z=npc.cur_z, target_w=npc.size, target_l=npc.size,
            has_op_trigger=False, has_ap_trigger=True,
            target_is_present=lambda: self.npc_world.get(npc.slot_id) is npc,
        )
        self._walk_adjacent(session, npc, info)
        session.player_info_state.set_face_entity(npc.slot_id)

    def _handle_npc(self, session, op, info):
        """Queue an NPC action for the interaction processor."""
        from engine.interact.interaction_state import InteractionState

        npc = self.npc_world.get(info["index"])
        if npc is None:
            logger.info(f"[{session.username}] OPNPC{op} index={info['index']}"
                        f" — no such NPC (stale click?)")
            return
        op_text = (npc.defn.ops.get(op) if npc.defn else None) or f"op{op}"
        logger.info(
            f"[{session.username}] OPNPC{op} {npc.name} "
            f"(npc {npc.type_id}, slot {npc.slot_id}) — {op_text} "
            f"@ ({npc.cur_x},{npc.cur_z})"
            + (f" subop={info['subop']}" if info["subop"] else "")
        )

        from api.player_output.ui_api import clear_pending_action
        clear_pending_action(session, self.bus)
        from api.combat.combat_commons import cancel
        cancel(session)

        info["npc"] = npc

        from engine.interact.interaction_ops import npc_approach_event, resolve_npc_op_event
        bus_event, bus_key = resolve_npc_op_event(
            self.bus, npc.type_id, op, op_text)

        if bus_event is None:
            self._walk_adjacent(session, npc, info)
            logger.info(f"[{session.username}]   ↳ unhandled "
                        f"(walk-to only): npc {npc.type_id} '{op_text}'")
            return

        approach = npc_approach_event(self.bus, bus_event)
        has_approach_trigger = approach is not None

        interaction = InteractionState(
            kind="npc",
            op=op,
            bus_event=bus_event,
            bus_key=bus_key,
            bus_kwargs={"npc": npc, "info": info},
            is_pathing=True,
            target_npc=npc,
            target_x=npc.cur_x,
            target_z=npc.cur_z,
            target_w=npc.size,
            target_l=npc.size,
            has_op_trigger=True,
            has_ap_trigger=has_approach_trigger,
            approach_event=approach,
        )
        session.interaction = interaction

        self._walk_adjacent(session, npc, info)

        session.player_info_state.set_face_entity(npc.slot_id)
        logger.info(f"[{session.username}]   ↳ interaction stored "
                    f"(pathing, {bus_event}, ap={has_approach_trigger})")

    @staticmethod
    def _loc_target_level(session, x):
        from api.instances.instance_region import in_instance_area

        ride = getattr(session, "worldentity_ride", None)
        if ride is not None and in_instance_area(session.cur_x) and not in_instance_area(x):
            return ride[3]
        return session.cur_level

    def _loc_presence_check(self, session, info):
        """Bind queued validation to the placement behind the clicked loc."""
        from engine.game.loc_world import _lookup_loc

        world = getattr(self, "loc_world", None)
        if world is None:
            return None

        x, z, visible_id = info["x"], info["z"], info["id"]
        level = self._loc_target_level(session, x)
        base_id = info.get("base_id", visible_id)

        # The server can place a variant directly, independently of its multiloc base.
        placed_id = visible_id
        shape, angle = _lookup_loc(world, x, z, level, placed_id)
        if shape is None and base_id != visible_id:
            placed_id = base_id
            shape, angle = _lookup_loc(world, x, z, level, placed_id)
        if shape is None:
            # Some client-visible locs have no entry in the loaded placement index.
            return None

        def is_present():
            return (
                self._loc_target_level(session, x) == level
                and world.live_loc_is(x, z, level, placed_id) == (shape, angle)
                and (placed_id == visible_id
                     or self._resolve_multiloc(session, placed_id) == visible_id)
            )

        return is_present

    def _handle_locobj(self, session, kind, op, info):
        # Resolve the visible variant for dispatch and keep the placed loc for routing.
        if kind == "loc" and info["id"] in self._multiloc_table:
            visible_loc_id = self._resolve_multiloc(session, info["id"])
            if visible_loc_id is not None:
                info["base_id"] = info["id"]
                info["id"] = visible_loc_id
            else:
                logger.info(
                    f"[{session.username}] OPLOC{op} multiloc "
                    f"{info['id']} — no variant for current var value")
                return
        elif kind == "loc":
            # A visible variant may belong to multiple placed parents (all
            # dock ledgers, for example). Resolve by the clicked placement,
            # not by the last parent in the indexed transform table.
            variant_parents = getattr(self, "_variant_parents", None)
            if variant_parents is None:
                variant_parents = {}
                for parent_id, (_, _, variants, fallback) in self._multiloc_table.items():
                    for variant_id in {*variants.values(), fallback} - {None}:
                        variant_parents.setdefault(variant_id, set()).add(parent_id)
                self._variant_parents = variant_parents
            candidates = variant_parents.get(info["id"], set())
            if candidates:
                world = getattr(self, "loc_world", None)
                level = self._loc_target_level(session, info["x"])
                def placed(loc_id):
                    return world is not None and world.live_loc_is(
                        info["x"], info["z"], level, loc_id)[0] is not None

                if not placed(info["id"]):
                    live = [parent for parent in candidates if placed(parent)]
                    matches = [parent for parent in live
                               if self._resolve_multiloc(session, parent) == info["id"]]
                    if len(matches) == 1:
                        info["base_id"] = matches[0]
                    elif live or len(candidates) != 1:
                        # A stale or ambiguous variant cannot select a port
                        # or another interaction at an arbitrary parent.
                        return
                    else:
                        # Preserve existing unindexed single-parent routing.
                        info["base_id"] = next(iter(candidates))
        target_definition = getattr(self.defs, kind + "s").get(info["id"])
        name = target_definition.name if target_definition else f"{kind}_{info['id']}"
        # The client defaults ground item op 3 to Take even if the dump omits it.
        op_text = (
            (target_definition.ops.get(op) if target_definition else None)
            or ("Take" if kind == "obj" and op == 3 else None)
            or f"op{op}"
        )
        if op == "t":
            used_obj_definition = self.defs.objs.get(info.get("obj"))
            op_text = (
                f"Use {used_obj_definition.name if used_obj_definition else 'obj_' + str(info.get('obj'))}"
                f" ->"
            )
        logger.info(
            f"[{session.username}] OP{kind.upper()}{op} {name} "
            f"({kind} {info['id']}) — {op_text} @ ({info['x']},{info['z']})"
            + (f" subop={info['subop']}" if info["subop"] else "")
        )
        placed_target_id = info.get("base_id", info["id"])
        placed_target_definition = (
            getattr(self.defs, kind + "s").get(placed_target_id)
            if placed_target_id != info["id"] else target_definition
        )
        target_width = (
            placed_target_definition.get_int("width", 1) if placed_target_definition else 1
        )
        target_length = (
            placed_target_definition.get_int("length", 1) if placed_target_definition else 1
        )

        # Read dynamic shape and angle so opened doors use their current collision shape.
        loc_shape = 10
        loc_angle = 0
        block_access_flags = 0
        if (kind == "loc" and hasattr(self, 'loc_world')
                and self.loc_world is not None):
            from engine.game.loc_world import _lookup_loc
            placed_shape, placed_angle = _lookup_loc(
                self.loc_world, info["x"], info["z"],
                session.cur_level, info.get("base_id", info["id"]))
            if placed_shape is not None:
                loc_shape, loc_angle = placed_shape, placed_angle
            placed_loc_type = self.loc_world.loc_types.get(placed_target_id)
            if placed_loc_type is not None:
                target_width = placed_loc_type.width
                target_length = placed_loc_type.length
                block_access_flags = placed_loc_type.force_approach_flags

        exact_goal = None
        if kind == "loc":
            info["op"] = op
            from engine.interact.loc_route_goals import LocRoute
            if self.bus is not None:
                route = LocRoute(loc_shape, loc_angle, block_access_flags, None)
                self.bus.publish("loc_route_goal", info["id"], session=session, target=info, route=route)
                if route.destination is None:
                    self.bus.publish_unbound("loc_route", session=session, target=info, route=route)
                loc_shape, loc_angle = route.shape, route.angle
                block_access_flags, exact_goal = route.block_access_flags, route.destination
        if exact_goal is not None or kind == "obj":
            tx, tz = exact_goal if exact_goal is not None else (info["x"], info["z"])
            dest = CoordGrid.from_coords(tx, tz, session.cur_level)
            request_route(session, RouteRequestCoord(dest, client_request=True))
        else:
            self._walk_to_loc(
                session, info["x"], info["z"], target_width, target_length,
                loc_shape, loc_angle, block_access_flags)
        if info.get("ctrl") and session.route_request is not None:
            session.temp_move_speed = ctrl_move_speed(session)

        from api.player_output.ui_api import clear_pending_action
        clear_pending_action(session, self.bus)
        combat = getattr(session, "combat", None)
        if combat is not None:
            combat.target_index = None
            combat.player_retaliate_queue = []
        # Clearing an absent entity face would consume the slot needed for tile facing.
        player_info = session.player_info_state
        if player_info._known_face_entity not in (None, -1):
            player_info.pending_face_entity = -1
        info["defn"] = target_definition
        info["loc_shape"] = loc_shape
        info["loc_angle"] = loc_angle
        # Shipyard preview also sets worldentity_ride while the player is in root-world space.
        from api.instances.instance_region import in_instance_area
        if getattr(session, "worldentity_ride", None) is None \
                or not in_instance_area(session.cur_x):
            session.player_info_state.set_face_square(
                info["x"], info["z"], target_width, target_length)

        bus_event = None
        bus_key = None
        if self.bus is not None and op == "t":
            if self.bus.keyed.contains("loc_u", info["id"]):
                bus_event, bus_key = "loc_u", info["id"]
            elif self.bus.keyed.contains("loc_u_obj", info["obj"]):
                bus_event, bus_key = "loc_u_obj", info["obj"]
            else:
                self.bus.subscribe_if_absent(
                    "loc_u_default", 0,
                    lambda session=None, dispatcher=None, **_:
                        dispatcher.send_message(
                            session, "Nothing interesting happens."))
                bus_event, bus_key = "loc_u_default", 0
        elif self.bus is not None:
            event = f"{kind}_op{op}"
            if self.bus.keyed.contains(event, info["id"]):
                bus_event, bus_key = event, info["id"]
            elif kind == "loc" and self.bus.keyed.contains(f"loc_transition_op{op}", info["id"]):
                bus_event, bus_key = f"loc_transition_op{op}", info["id"]
            elif kind == "obj":
                # A nonstandard Take option (e.g. giant bones op4) has the
                # same default as op3. Never treat Bury on op3 as Take.
                if op_text.lower() == "take" and self.bus.keyed.contains("obj_op3_default", -1):
                    bus_event, bus_key = "obj_op3_default", -1
            else:
                text_event = f"{kind}_op{op}_text"
                text_key = hash(op_text.lower())
                if self.bus.keyed.contains(text_event, text_key):
                    bus_event, bus_key = text_event, text_key
        if bus_event is not None:
            target_is_present = None
            if kind == "loc":
                target_is_present = self._loc_presence_check(session, info)
                if op == "t" and info.get("component") == _INVENTORY_COMPONENT:
                    loc_is_present = target_is_present

                    def target_is_present():
                        return (_inventory_target_source_matches(session, info)
                                and (loc_is_present is None or loc_is_present()))
            elif self.ground_objs is not None:
                registry = self.ground_objs
                target = registry.find_visible(
                    info["id"], info["x"], info["z"], session.cur_level, session.username,
                )
                info["ground_obj"] = target
                if target is not None:
                    target_is_present = lambda: registry.is_visible(
                        target, session.cur_level, session.username,
                    )

            from engine.interact.interaction_state import InteractionState
            session.interaction = InteractionState(
                kind=kind,
                op=op,
                bus_event=bus_event,
                bus_key=bus_key,
                bus_kwargs={"dispatcher": self, "info": info},
                is_pathing=False,
                target_x=info["x"],
                target_z=info["z"],
                target_w=target_width,
                target_l=target_length,
                loc_shape=loc_shape,
                loc_angle=loc_angle,
                block_access_flags=block_access_flags,
                exact_goal=exact_goal,
                has_op_trigger=True,
                has_ap_trigger=False,
                target_is_present=target_is_present,
            )
            logger.info(f"[{session.username}]   ↳ interaction stored "
                        f"(static, {bus_event}) @ ({info['x']},{info['z']}) "
                        f"size={target_width}x{target_length}")
        else:
            logger.info(f"[{session.username}]   ↳ unhandled "
                        f"(walk-to only): {kind} {info['id']} '{op_text}'")

    # ------------------------------------------------------------------
    @staticmethod
    def _walk_to_loc(session, tx, tz, tw=1, tl=1,
                     loc_shape=10, loc_angle=0, block_access=0):
        """Route to a valid approach tile and return True if already in reach."""
        from engine.routefinder.reach_strategy import reached
        from api.player.player_extensions import clear_route
        collision = getattr(session, '_collision_ref', None)
        if collision is not None:
            if reached(collision, session.cur_level,
                        session.cur_x, session.cur_z, tx, tz,
                        tw, tl, src_size=1,
                        loc_angle=loc_angle, loc_shape=loc_shape,
                        block_access_flags=block_access):
                clear_route(session)
                return True
        else:
            # During startup the session may have no collision map yet.
            nearest_x = max(tx, min(session.cur_x, tx + tw - 1))
            nearest_z = max(tz, min(session.cur_z, tz + tl - 1))
            distance_x = abs(session.cur_x - nearest_x)
            distance_z = abs(session.cur_z - nearest_z)
            if max(distance_x, distance_z) <= 1:
                clear_route(session)
                return True

        dest = CoordGrid.from_coords(tx, tz, session.cur_level)
        request_route(session, RouteRequestLoc(
            dest, tw, tl, loc_shape, loc_angle, block_access, client_request=True,
        ))
        return False

    @staticmethod
    def _walk_adjacent(session, target, info):
        request_route(session, RouteRequestPathingEntity(target.avatar, client_request=True))
        if info.get("ctrl"):
            session.temp_move_speed = ctrl_move_speed(session)
