# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/protect/ProtectedAccess.kt
"""Protected interactions that can suspend until the player answers."""
from api.config.refs import components
from api.player.input.resume_pause_button_input import ResumePauseButtonInput
from api.player.vars.player_common_var_extensions import var_move_speed
from api.player_output import ui_api
from engine.game.movement.move_speed import MoveSpeed
from engine.map.coord_grid import CoordGrid
from engine.game.entity.pathing_entity import delay
from engine.game.entity.player.protected_access_lost_exception import ProtectedAccessLostException
from net.interface_codecs import pack_combined


class ProtectedAccess:
    def __init__(self, player, coroutine):
        self.player = player
        self.coroutine = coroutine

    @property
    def is_busy2(self) -> bool:
        return self.player.is_busy2

    def is_within_distance(self, target, distance: int, width: int = 1, length: int = 1) -> bool:
        return self.player.is_within_distance(target, distance, width, length)

    def ap_range(self, distance: int) -> None:
        interaction = self.player.interaction
        if interaction is not None:
            interaction.ap_range = distance
            interaction.ap_range_called = True

    def is_within_ap_range(self, target, distance: int) -> bool:
        if self.is_within_distance(target, distance):
            return True
        self.ap_range(distance)
        return False

    def walk(self, dest: CoordGrid) -> None:
        self.player.walk(dest)

    def player_walk(self, dest: CoordGrid):
        yield from self.player_move(dest, MoveSpeed.Walk)

    def player_run(self, dest: CoordGrid):
        yield from self.player_move(dest, MoveSpeed.Run)

    def player_move(self, dest: CoordGrid, move_speed: MoveSpeed | None = None):
        speed = move_speed or var_move_speed(self.player)
        self.walk(dest)
        self.player.move_speed = speed
        distance = self.player.coords.chebyshev_distance(dest)
        if speed is MoveSpeed.Run and distance <= 3:
            return
        cycles = (distance - 1) // max(1, speed.steps)
        if cycles > 0:
            yield from self.delay(cycles)

    def player_walk_with_min_delay(self, dest: CoordGrid):
        yield from self.player_move_with_min_delay(dest, MoveSpeed.Walk)

    def player_run_with_min_delay(self, dest: CoordGrid):
        yield from self.player_move_with_min_delay(dest, MoveSpeed.Run)

    def player_move_with_min_delay(self, dest: CoordGrid, move_speed: MoveSpeed | None = None):
        speed = move_speed or var_move_speed(self.player)
        self.walk(dest)
        self.player.move_speed = speed
        distance = self.player.coords.chebyshev_distance(dest)
        yield from self.delay(max(1, (distance - 1) // max(1, speed.steps)))

    def _check_access(self, target, modal):
        if (self.player.is_delayed or self.player.active_coroutine is not self.coroutine
                or self.player.ui.modals.get(target) != modal):
            raise ProtectedAccessLostException()

    def delay(self, cycles: int = 1):
        if cycles <= 0:
            raise ValueError("cycles must be greater than 0")
        target = pack_combined(*ui_api.translate_target(self.player, *ui_api.MAINMODAL))
        modal = self.player.ui.modals.get(target)
        delay(self.player, cycles)
        yield from self.coroutine.pause(lambda: self.player.is_not_delayed)
        self._check_access(target, modal)

    def pause_button(self):
        target = pack_combined(*ui_api.translate_target(self.player, *ui_api.MAINMODAL))
        modal = self.player.ui.modals.get(target)
        reply = yield from self.coroutine.pause(ResumePauseButtonInput)
        self._check_access(target, modal)
        return reply

    def _chat_reply(self, component):
        target = pack_combined(*components.chatbox_chatmodal)
        modal = component[0]
        try:
            reply = yield from self.coroutine.pause(ResumePauseButtonInput)
            if reply.component != component:
                raise ProtectedAccessLostException()
            self._check_access(target, modal)
            return reply.subcomponent
        finally:
            if self.player.ui.modals.get(target) == modal:
                if getattr(self.player, "logged_in", False):
                    ui_api.if_close_chat(self.player)
                else:
                    self.player.ui.close_modal(modal)

    def choice(self, title, options):
        ui_api.if_choice(self.player, title, options)
        return (yield from self._chat_reply(components.chatmenu_options))

    def chat_npc(self, npc_id, title, text, expression):
        ui_api.if_chat_npc_specific(self.player, npc_id, title, text, expression)
        yield from self._chat_reply(components.chat_left_continue)

    def chat_player(self, text, expression):
        ui_api.if_chat_player(self.player, text, expression)
        yield from self._chat_reply(components.chat_right_continue)

    def mesbox(self, text):
        ui_api.if_mesbox(self.player, text)
        yield from self._chat_reply(components.messagebox_continue)

    def objbox(self, obj, text, announce=True):
        if announce:
            ui_api.mes(self.player, text)
        ui_api.if_objbox(self.player, obj, text)
        yield from self._chat_reply(components.objectbox_universe)

    def doubleobjbox(self, first, second, text):
        ui_api.mes(self.player, text)
        ui_api.if_doubleobjbox(self.player, first, second, text)
        yield from self._chat_reply(components.objectbox_double_pausebutton)

    def confirm_destroy(self, obj, count, header, text):
        ui_api.if_confirm_destroy(self.player, header, text, obj, count)
        selection = yield from self._chat_reply(components.confirmdestroy_universe)
        return selection == 1
