"""Protected interactions that can suspend until the player answers."""
from api.config.refs import components
from api.player.input.resume_pause_button_input import ResumePauseButtonInput
from api.player_output import ui_api
from engine.game.entity.pathing_entity import delay
from engine.game.entity.player.protected_access_lost_exception import ProtectedAccessLostException
from net.interface_codecs import pack_combined


class ProtectedAccess:
    def __init__(self, player, coroutine):
        self.player = player
        self.coroutine = coroutine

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
