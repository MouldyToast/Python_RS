# OpenRune-Server: api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerInteractionProcessor.kt
"""Protected execution of ordinary scenery triggers. Live routing still uses InteractionState."""
from api.player.events.interact.player_interaction_events import (
    ObservedAction, ObservedTarget, PlayerInteractionEvent, observe_interaction,
)
from api.player.interact.loc_interactions import LocInteractions
from api.player.player import Player
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.route.bound_validator import BoundValidator
from api.route.ray_cast_validator import RayCastValidator
from engine.interact.interactions import Interactions
from engine.interact.interaction_step import InteractionStep
from engine.interact.interaction_target import InteractionTarget
from engine.routefinder.flag.collision_flag import BLOCK_PLAYERS
from engine.events.event_bus import EventBus
from engine.game.interact.interaction import InteractionLocOp
from engine.game.loc.bound_loc_info import BoundLocInfo
from engine.map.map_loader import GameMapLoader
from engine.module.injector import inject


@inject
class PlayerInteractionProcessor:
    MAX_MULTI_DEPTH = 8

    def __init__(self, event_bus: EventBus, bound_validator: BoundValidator,
                 ray_cast_validator: RayCastValidator, loc_interactions: LocInteractions,
                 protected_access: ProtectedAccessLauncher, map_loader: GameMapLoader):
        self.event_bus = event_bus
        self.bound_validator = bound_validator
        self.ray_cast_validator = ray_cast_validator
        self.loc_interactions = loc_interactions
        self.protected_access = protected_access
        self.map_loader = map_loader

    def pre_movement_step(self, player: Player, interaction: InteractionLocOp) -> InteractionStep:
        return Interactions.early_step(
            InteractionTarget.Static, interaction.has_op_trigger, self.is_within_op_range(player, interaction),
            interaction.has_ap_trigger, self.is_within_ap_range(player, interaction),
        )

    def post_movement_step(self, player: Player, interaction: InteractionLocOp) -> InteractionStep:
        return Interactions.late_step(
            InteractionTarget.Static, player.has_moved_this_cycle,
            interaction.has_op_trigger, self.is_within_op_range(player, interaction),
            interaction.has_ap_trigger, self.is_within_ap_range(player, interaction),
        )

    def is_within_ap_range(self, player: Player, interaction: InteractionLocOp) -> bool:
        target = interaction.target
        width, length = target.adjusted_width, target.adjusted_length
        if not player.is_within_distance(target.coords, interaction.ap_range, width, length):
            return False
        return self.ray_cast_validator.has_line_of_sight(
            player.coords, target.coords, dest_width=width, dest_length=length, extra_flag=BLOCK_PLAYERS,
        )

    def is_within_op_range(self, player: Player, interaction: InteractionLocOp) -> bool:
        return (self.bound_validator.collides(player.avatar, interaction.target)
                or self.bound_validator.touches(player.avatar, interaction.target))

    def trigger_op(self, player: Player, interaction: InteractionLocOp) -> None:
        loc, op = interaction.target, interaction.op
        hook = self.loc_interactions.op_hook(player, loc, op)
        if hook is not None:
            self.protected_access.launch(player, lambda access: hook.op(access, loc, op))
            return
        event = self.loc_interactions.op_trigger(player, loc, op)
        if event is not None:
            self._launch_op(player, interaction, event)

    def trigger_ap(self, player: Player, interaction: InteractionLocOp) -> None:
        event = self.loc_interactions.ap_trigger(player, interaction.target, interaction.op)
        if event is None:
            return
        if interaction.has_op_trigger:
            self.protected_access.launch(player, lambda access: self.event_bus.publish_suspend(access, event))
        else:
            self._launch_op(player, interaction, event)

    def _launch_op(self, player, interaction, event):
        def launch(access):
            return observe_interaction(
                self.event_bus,
                lambda: self._observe(player, interaction),
                lambda: self.event_bus.publish_suspend(access, event),
            )

        self.protected_access.launch(player, launch)

    def _observe(self, player: Player, interaction: InteractionLocOp) -> PlayerInteractionEvent:
        target = self._visible_loc(player, interaction.target)
        return PlayerInteractionEvent(player, target, ObservedAction.Option(interaction.op.slot))

    def _visible_loc(self, player: Player, loc: BoundLocInfo) -> ObservedTarget.Loc:
        definition = self.map_loader.get_loc_type(loc.id)
        for _ in range(self.MAX_MULTI_DEPTH):
            visible = self.loc_interactions.multi_loc(loc, definition, player.varps)
            if visible is None:
                break
            loc = visible
            definition = self.map_loader.get_loc_type(loc.id)
        return ObservedTarget.Loc(loc, definition)
