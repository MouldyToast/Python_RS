"""Dispatch decoded world interactions to gameplay handlers."""

from engine.game.loc_world import locs_for
from engine.game.movement import clear_route, click_run_override
from engine.world import same_area
import logging

from api.player.actions import cancel_approach, clear_pending_action, replace_action, stop_follow
from engine.interact.interaction_ops import (
    INVENTORY_COMPONENT, inventory_source_matches, resolve_op, start_npc_op, start_npc_use,
    player_target_present, walk_to,
)
from engine.interact.interaction_state import InteractionState, LocRoute
from net.protocol import interaction_binding

logger = logging.getLogger("rsprox.interact")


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
        self.players = players   # {player_index: session} — OPPLAYERT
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

        from engine.game.player_queue import is_delayed
        if is_delayed(session):
            return True

        info = packet.decode(payload)
        return self._dispatch(session, packet.kind, packet.op, info, packet.name)

    def _dispatch(self, session, kind, op, info, packet_name):
        if kind == "npc" and op != "examine":
            npc = self.npc_world.get(info["index"])
            observer = getattr(session, "npc_info_state", None)
            if npc is None or not same_area(session, npc) or (observer is not None and not observer.tracks(npc)):
                return True
            info["npc"] = npc
        if kind == "npc" and op == "t":
            logger.info(
                f"[{session.username}] {packet_name} {npc.name} "
                f"(npc {npc.type_id}, slot {npc.index}) — component "
                f"{info['component'] >> 16}:{info['component'] & 0xFFFF}")
            handled = False
            if self.bus is not None:
                packed_component = info["component"]
                if packed_component == INVENTORY_COMPONENT:
                    if not inventory_source_matches(session, info):
                        return True
                    if start_npc_use(session, npc, self.npc_world, self.bus, info):
                        return True
                from engine.events.event_bus import EventBus
                handled = self.bus.publish(
                    "npc_t_specific",
                    EventBus.compose_key(npc.type_id, packed_component),
                    session=session, npc=npc, info=info)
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
            if info["component"] == INVENTORY_COMPONENT and not inventory_source_matches(session, info):
                return True
            info["subop"] = 0
        if kind == "obj" and op == "t":
            if self.bus is None or self.ground_objs is None or not self.bus.contains("obj_t", info["component"]):
                return True
            info["subop"] = 0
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
        if getattr(session.interaction, "kind", None) == "player":
            cancel_approach(session)
        index = info["index"]
        target = self.players.get(index) if self.players is not None else None
        if not player_target_present(session, self.players, index, target):
            return
        if op == "t":
            if self.bus is not None:
                self.bus.publish("player_t", info["component"], session=session, target=target, info=info)
            return
        if session.hp <= 0 or session.combat.dying_ticks >= 0:
            return
        logger.info("[%s] OPPLAYER%s %s (index %s)", session.username, op, target.username, index)
        handled = self.bus is not None and self.bus.contains("player_op", op)
        # Release the old walk before a handler can install its own route.
        if (handled or op in (4, 8)) and session.follow_target is not None:
            stop_follow(session)
        if handled:
            self.bus.publish("player_op", op, session=session, target=target, info=info)
            return
        if op == 3:  # Follow
            replace_action(session, self.bus)
            clear_route(session)
            session.follow_target = target
            session.followed_teleport_serial = target.teleport_serial
            session.ctrl_run = click_run_override(session, info.get("ctrl"))
            session.player_info_state.set_face_player(index)
        elif op in (4, 8):
            action = "Trading" if op == 4 else "Player reporting"
            self.send_message(session, f"{action} is currently unavailable.")

    def _handle_npc(self, session, op, info):
        """Queue an NPC action for the interaction processor."""

        npc = info["npc"]
        op_text = (npc.defn.ops.get(op) if npc.defn else None) or f"op{op}"
        logger.info(
            f"[{session.username}] OPNPC{op} {npc.name} "
            f"(npc {npc.type_id}, slot {npc.index}) — {op_text} "
            f"@ ({npc.cur_x},{npc.cur_z})"
            + (f" subop={info['subop']}" if info["subop"] else "")
        )

        replace_action(session, self.bus)

        if not start_npc_op(session, npc, self.npc_world, self.bus, op, op_text, info, client_request=True):
            walk_to(session, npc.cur_x, npc.cur_z, npc.size, npc.size, ctrl=info.get("ctrl"))
            return
        session.player_info_state.set_face_entity(npc.index)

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

        world = locs_for(session, getattr(self, "loc_world", None))
        if world is None:
            return None

        x, z, visible_id = info["x"], info["z"], info["id"]
        level = self._loc_target_level(session, x)
        base_id = info.get("base_id", visible_id)

        # The server can place a variant directly, independently of its multiloc base.
        placed_id = visible_id
        shape, _ = _lookup_loc(world, x, z, level, placed_id)
        if shape is None and base_id != visible_id:
            placed_id = base_id
            shape, _ = _lookup_loc(world, x, z, level, placed_id)
        if shape is None:
            if getattr(session, "private_area", None) is not None:
                return lambda: False
            # Some client-visible locs have no entry in the loaded placement index.
            return None

        placement = world.capture_loc(x, z, level, placed_id)

        def is_present():
            return (
                placement is not None and placement.active
                and (placed_id == visible_id
                     or self._resolve_multiloc(session, placed_id) == visible_id)
            )

        return is_present

    def _handle_locobj(self, session, kind, op, info):
        from engine.game.movement import action_position, clear_route, set_route

        targeted_obj = kind == "obj" and op == "t"
        loc_is_present = target_is_present = None
        if kind == "obj" and self.ground_objs is not None:
            registry = self.ground_objs
            target = registry.find_visible(info["id"], info["x"], info["z"], session.cur_level, session.username, area=getattr(session, "private_area", None))
            info["ground_obj"] = target
            if target is not None:
                def target_is_present():
                    return registry.is_visible(target, session.cur_level, session.username, area=getattr(session, "private_area", None))
            elif targeted_obj or getattr(session, "private_area", None) is not None:
                clear_pending_action(session, self.bus)
                clear_route(session)
                return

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
                world = locs_for(session, getattr(self, "loc_world", None))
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
        if kind == "loc" and op == "t":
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
                locs_for(session, self.loc_world), info["x"], info["z"],
                session.cur_level, info.get("base_id", info["id"]))
            if placed_shape is not None:
                loc_shape, loc_angle = placed_shape, placed_angle
            placed_loc_type = self.loc_world.loc_types.get(placed_target_id)
            if placed_loc_type is not None:
                target_width = placed_loc_type.get("width", target_width)
                target_length = placed_loc_type.get("length", target_length)
                block_access_flags = placed_loc_type.get("force_approach_flags", 0)

        exact_goal = (info["x"], info["z"]) if targeted_obj else None
        if kind == "loc":
            info["op"] = op
            if self.bus is not None:
                route = LocRoute(loc_shape, loc_angle, block_access_flags)
                self.bus.publish_unbound("loc_route", session=session, target=info, route=route)
                loc_shape, loc_angle = route.shape, route.angle
                block_access_flags, exact_goal = route.block_access_flags, route.destination
        if exact_goal is not None:
            set_route(session, *exact_goal, client_request=True,
                      run_override=click_run_override(session, info.get("ctrl")))
        else:
            walk_to(
                session, info["x"], info["z"], target_width, target_length,
                loc_shape, loc_angle, block_access_flags, ctrl=info.get("ctrl"))

        route_generation = getattr(session, "route_generation", 0)
        replace_action(session, self.bus, discard_retaliation=True)
        player_info = session.player_info_state
        if player_info.active_face_entity is not None:
            player_info.set_face_entity(-1)
        info["defn"] = target_definition
        info["loc_shape"] = loc_shape
        info["loc_angle"] = loc_angle
        # Shipyard preview also sets worldentity_ride while the player is in root-world space.
        from api.instances.instance_region import in_instance_area
        if getattr(session, "worldentity_ride", None) is None \
                or not in_instance_area(session.cur_x):
            session.player_info_state.set_face_square(
                info["x"], info["z"], target_width, target_length)

        if targeted_obj:
            bus_event, bus_key = "obj_t", info["component"]
        elif self.bus is None:
            bus_event = bus_key = None
        elif op == "t":
            bus_event, bus_key = "loc_t", info["id"]
        else:
            bus_event, bus_key = resolve_op(self.bus, kind, op, info["id"], op_text)
        if bus_event is not None:
            if kind == "loc":
                loc_is_present = self._loc_presence_check(session, info)
                area = getattr(session, "private_area", None)
                context = action_position(session)[2:]
                check_item = op == "t" and info.get("component") == INVENTORY_COMPONENT

                def target_is_present():
                    return (getattr(session, "private_area", None) is area
                            and action_position(session)[2:] == context
                            and (loc_is_present is None or loc_is_present())
                            and (not check_item or inventory_source_matches(session, info)))

            session.interaction = InteractionState(
                kind=kind,
                op=op,
                bus_event=bus_event,
                bus_key=bus_key,
                bus_kwargs={"dispatcher": self, "info": info},
                target_x=info["x"],
                target_z=info["z"],
                target_w=target_width,
                target_l=target_length,
                loc_shape=loc_shape,
                loc_angle=loc_angle,
                block_access_flags=block_access_flags,
                exact_goal=exact_goal,
                route_generation=route_generation,
                loc_is_present=loc_is_present,
                has_op_trigger=True,
                has_ap_trigger=targeted_obj,
                target_is_present=target_is_present,
            )
            logger.info(f"[{session.username}]   ↳ interaction stored "
                        f"(static, {bus_event}) @ ({info['x']},{info['z']}) "
                        f"size={target_width}x{target_length}")
        else:
            logger.info(f"[{session.username}]   ↳ unhandled "
                        f"(walk-to only): {kind} {info['id']} '{op_text}'")
