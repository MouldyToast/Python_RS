# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/interact/LocInteractions.kt
from collections.abc import Set
from dataclasses import replace

from api.player.events.interact.interact_events import ApEvent, OpEvent
from api.player.events.interact.loc_events import (
    LocCategoryEvents, LocContentEvents, LocDefaultEvents, LocEvents, LocUnimplementedEvents,
)
from api.player.hook.player_loc_op_hook import PlayerLocOpHook
from api.player.player import Player
from api.route.bound_validator import BoundValidator
from engine.events.event_bus import EventBus
from engine.game.interact.interaction import InteractionLocOp
from engine.game.interact.interaction_op import InteractionOp
from engine.game.loc.bound_loc_info import BoundLocInfo
from engine.game.type import loc_type_ext
from engine.game.varbits import PlayerVarps
from engine.map.map_loader import GameMapLoader
from engine.module.injector import inject
from or_cache.types.object_server_type import ObjectServerType


@inject
class LocInteractions:
    def __init__(self, bound_validator: BoundValidator, event_bus: EventBus,
                 op_hooks: Set[PlayerLocOpHook], map_loader: GameMapLoader):
        self.bound_validator = bound_validator
        self.event_bus = event_bus
        self.op_hooks = op_hooks
        self.map_loader = map_loader

    def interact(self, player: Player, loc: BoundLocInfo, op: InteractionOp,
                 loc_type: ObjectServerType | None = None) -> None:
        if loc_type is None:
            loc_type = self.map_loader.get_loc_type(loc.id)
            if loc_type is None:
                raise KeyError(loc.id)
        player.interaction = InteractionLocOp(
            op=op, target=loc,
            has_op_trigger=self.has_op_trigger(player, loc, op, loc_type),
            has_ap_trigger=self.has_ap_trigger(player, loc, op, loc_type),
        )
        visible = self.multi_loc(loc, loc_type, player.varps) or loc
        if not (self.bound_validator.collides(player.avatar, visible)
                or self.bound_validator.touches(player.avatar, visible)):
            player.walk(visible.coords)

    def op_hook(self, player: Player, loc: BoundLocInfo, op: InteractionOp) -> PlayerLocOpHook | None:
        return next((hook for hook in self.op_hooks if hook.claims(player, loc, op)), None)

    def has_op_trigger(self, player: Player, loc: BoundLocInfo, op: InteractionOp,
                       loc_type: ObjectServerType | None = None) -> bool:
        return (self.op_hook(player, loc, op) is not None
                or self.op_trigger(player, loc, op, loc_type) is not None)

    def has_ap_trigger(self, player: Player, loc: BoundLocInfo, op: InteractionOp,
                       loc_type: ObjectServerType | None = None) -> bool:
        return self.ap_trigger(player, loc, op, loc_type) is not None

    def op_trigger(self, player: Player, loc: BoundLocInfo, op: InteractionOp,
                   loc_type: ObjectServerType | None = None, base: BoundLocInfo | None = None) -> OpEvent | None:
        for vis, definition in self._variants(loc, loc_type, player.varps):
            args = (base or loc, vis, definition)
            for group, extra in (
                (LocEvents, ()),
                (LocContentEvents, (definition.content_group,)),
                (LocCategoryEvents, (definition.category,)),
                (LocUnimplementedEvents, ()),
                (LocDefaultEvents, ()),
            ):
                if group is LocCategoryEvents and definition.category == -1:
                    continue
                event = getattr(group, op.name)(*args, *extra)
                if self.event_bus.contains(type(event), event.id):
                    return event
        return None

    def ap_trigger(self, player: Player, loc: BoundLocInfo, op: InteractionOp,
                   loc_type: ObjectServerType | None = None, base: BoundLocInfo | None = None) -> ApEvent | None:
        for vis, definition in self._variants(loc, loc_type, player.varps):
            args = (base or loc, vis, definition)
            for group, extra in (
                (LocEvents, ()),
                (LocContentEvents, (definition.content_group,)),
                (LocCategoryEvents, (definition.category,)),
                (LocDefaultEvents, ()),
            ):
                event = getattr(group, f"Ap{op.slot}")(*args, *extra)
                if self.event_bus.contains(type(event), event.id):
                    return event
        return None

    def _variants(self, loc, loc_type, varps):
        # Search the deepest visible variant first, then unwind to the placed type.
        chain = {}
        definition = loc_type if loc_type is not None else self.map_loader.get_loc_type(loc.id)
        while definition is not None:
            if loc.id in chain:
                raise ValueError(f"Cyclic multiloc at {loc.id}")
            chain[loc.id] = (loc, definition)
            variant = self._variant(loc, definition, varps)
            if variant is None:
                break
            loc, definition = variant
        return reversed(chain.values())

    @staticmethod
    def multi_var_value(loc_type: ObjectServerType, varps: PlayerVarps) -> int | None:
        if loc_type.multi_varp > 0:
            if loc_type.multi_varp not in varps.store.varp_ids:
                return None
            return varps.get_varp(loc_type.multi_varp)
        if loc_type.multi_var_bit > 0 and varps.store.get(loc_type.multi_var_bit) is not None:
            return varps.get_varbit(loc_type.multi_var_bit)
        return None

    def _variant(self, loc: BoundLocInfo, loc_type: ObjectServerType,
                 varps: PlayerVarps) -> tuple[BoundLocInfo, ObjectServerType] | None:
        variants = loc_type.multi_loc
        if not variants and loc_type.multi_default <= 0:
            return None
        index = self.multi_var_value(loc_type, varps) or 0
        target = variants[index] & 0xFFFF if 0 <= index < len(variants) else loc_type.multi_default
        selected = self.map_loader.get_loc_type(target)
        if selected is None:
            return None
        # Only the entity changes. Range uses the original placement's footprint and flags.
        return replace(loc, entity=loc.entity.copy(id=selected.id)), selected

    def multi_loc(self, loc: BoundLocInfo, loc_type: ObjectServerType,
                  varps: PlayerVarps) -> BoundLocInfo | None:
        variant = self._variant(loc, loc_type, varps)
        return variant[0] if variant is not None else None

    def has_op(self, loc: BoundLocInfo, loc_type: ObjectServerType,
               varps: PlayerVarps, op: InteractionOp) -> bool:
        # Validation checks one transform, even when trigger lookup follows a longer chain.
        variant = self._variant(loc, loc_type, varps)
        return loc_type_ext.has_op(variant[1] if variant is not None else loc_type, op)
