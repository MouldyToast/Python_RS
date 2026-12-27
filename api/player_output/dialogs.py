import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from api.parsers.sym_resolve import resolve_sym
from api.config.refs import SKILLMULTI_ITEMS, SKILLMULTI_ITEM_INDEX, client_scripts, components, interfaces, varps
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps, _send
from engine.game.player_queue import is_delayed
from net import interface_output
from net.interface_codecs import pack_combined
from net.protocol import register_interface_handler

logger = logging.getLogger("rsprox.dialogs")

CHATMENU_INTERFACE = interfaces.chatmenu
CHATMENU_OPTIONS = components.chatmenu_options
CHAT_MODAL = components.chatbox_chatmodal
CONFIRM_DESTROY = (584, 0)
CS2_CONFIRM_DESTROY_INIT = 814
CS2_CHATBOX_RESET_BACKGROUND = 2379
CS2_CHATBOX_MULTI_INIT = 58
CS2_MESLAYER_MODE9 = 110
EV_PAUSEBUTTON = IfEvent.PauseButton
VARBIT_CHATMODAL_UNCLAMP = 10670
CS2_CHAT_ONSETUPCHANGE = 924


def _show_chatmodal(session):
    _send(session, *interface_output.set_hide(*CHAT_MODAL, False), "chatmodal")


@dataclass(frozen=True, kw_only=True)
class SkillOption:
    item_id: int
    label: str
    recipe: object = None
    max_quantity: int  # Makes offered for this slot when the menu opened.


@dataclass(frozen=True)
class _SkillMenu:
    options: tuple[SkillOption, ...]
    on_select: Callable

    @property
    def max_quantity(self):
        return _bounded_quantity(max(option.max_quantity for option in self.options))


def _bounded_quantity(amount):
    return max(1, min(28, amount))


def make_quantity(session):
    return _bounded_quantity(session.varps.get_varp(varps.makexcrafting))


def init_make_quantity(session):
    session.varps.set_varp(varps.makexcrafting, make_quantity(session))
    _flush_varps(session)


def production_count_dialog(session, title, on_select):
    from api.player_output.ui_api import count_dialog

    count_dialog(session, title, lambda amount: on_select(_bounded_quantity(amount)))


def bind_make_quantity(bus, interface_name):
    from api.script.script_dsl import on_main_button

    def select(session, quantity):
        session.varps.set_varp(varps.makexcrafting, quantity)

    def prompt(session):
        production_count_dialog(session, "How many would you like to make?", partial(select, session))

    for button, quantity in (("make_1", 1), ("make_5", 5), ("make_10", 10), ("make_all", 28)):
        component = resolve_sym("component_tuple", f"{interface_name}:{button}")
        on_main_button(bus, *component, partial(select, quantity=quantity))
    make_x = resolve_sym("component_tuple", f"{interface_name}:make_x")
    on_main_button(bus, *make_x, prompt)


def skill_menu(session, *, title, mode, options, on_select):
    from api.player_output.ui_api import SUB_MODAL, _open_sub, if_set_events, run_client_script

    options = tuple(options)[:len(SKILLMULTI_ITEMS)]
    if not options:
        return
    item_ids = [option.item_id for option in options]
    item_ids.extend([-1] * (len(SKILLMULTI_ITEMS) - len(options)))
    labels = "|".join([title] + [option.label for option in options])
    menu = _SkillMenu(options, on_select)
    max_quantity = menu.max_quantity
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
    _flush_varps(session)
    run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
    _open_sub(session, interfaces.skillmulti, *CHAT_MODAL, SUB_MODAL, "skillmulti")
    run_client_script(session, CS2_CHAT_ONSETUPCHANGE)
    run_client_script(session, client_scripts.skillmulti_setup, mode, labels,
                      max_quantity, *item_ids, max_quantity)
    for button in SKILLMULTI_ITEMS[:len(options)]:
        if_set_events(session, button, start=0, end=28, mask=EV_PAUSEBUTTON)
    session.pending_skill_menu = menu


def _skill_menu_continue(session, child, sub):
    menu = getattr(session, "pending_skill_menu", None)
    if menu is None:
        return
    slot = SKILLMULTI_ITEM_INDEX.get(child)
    if slot is None or slot >= len(menu.options) or not 0 <= sub <= 28:
        return
    if _resume_chat(session, SKILLMULTI_ITEMS[slot], sub):
        option = menu.options[slot]
        # Unavailable entries still reach content for refusal and retry.
        quantity = min(option.max_quantity, _bounded_quantity(sub))
        menu.on_select(session, option.recipe, quantity)


def _open_chat_menu(session, interface, *, unclamp, busy=False):
    from api.player_output.ui_api import SUB_MODAL, _open_sub, run_client_script

    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, unclamp)
    _flush_varps(session)
    run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
    _show_chatmodal(session)
    _open_sub(session, interface, *CHAT_MODAL, SUB_MODAL, "chatmodal", busy=busy)
    run_client_script(session, CS2_CHAT_ONSETUPCHANGE)


@dataclass(slots=True)
class _ChatPrompt:
    component: tuple
    callback: Callable | None
    choices: int = 0
    on_close: Callable | None = None
    on_cancel: Callable | None = None
    continued: bool = True

    def close(self, session):
        if self.on_cancel is not None:
            self.on_cancel()
        if self.on_close is not None:
            self.on_close(session)


def confirm_destroy(session, item, title, note, on_confirm):
    from api.player_output.ui_api import if_set_events, run_client_script

    _open_chat_menu(session, CONFIRM_DESTROY[0], unclamp=0)
    run_client_script(session, CS2_CONFIRM_DESTROY_INIT, *item, title, note)
    if_set_events(session, CONFIRM_DESTROY, 0, 1, EV_PAUSEBUTTON)
    session.pending_chat = _ChatPrompt(CONFIRM_DESTROY, on_confirm)


def _resume_chat(session, component, sub, prompt=None):
    from api.player_output.ui_api import if_close_sub

    if not getattr(session, "logged_in", True):
        return False
    if session.ui.modals.get(pack_combined(*CHAT_MODAL)) != component[0]:
        return False
    if not session.ui.has_event(*component, sub, EV_PAUSEBUTTON):
        return False
    delayed = is_delayed(session)
    if prompt is not None and not delayed:
        prompt.on_cancel = None
    if_close_sub(session, CHAT_MODAL)
    return not delayed


def _continue_chat(interface, session, child, sub):
    prompt = getattr(session, "pending_chat", None)
    if prompt is None or not prompt.continued or prompt.component != (interface, child):
        return
    if prompt.component == CHATMENU_OPTIONS and not 1 <= sub <= prompt.choices:
        return
    if prompt.component == CONFIRM_DESTROY and sub not in (0, 1):
        return
    if not _resume_chat(session, prompt.component, sub, prompt):
        return
    if prompt.component == CHATMENU_OPTIONS:
        prompt.callback(sub)
    elif prompt.callback is not None and (prompt.component != CONFIRM_DESTROY or sub == 1):
        prompt.callback()


def choice_dialog(session, title, options, callback, *, busy=False, deferred_busy_if=None):
    from api.player_output.ui_api import _defer_busy, if_set_events, run_client_script

    _open_chat_menu(session, CHATMENU_INTERFACE, unclamp=1, busy=busy)
    run_client_script(session, CS2_CHATBOX_MULTI_INIT, title, "|".join(options))
    if_set_events(session, CHATMENU_OPTIONS, start=1, end=len(options), mask=EV_PAUSEBUTTON)
    pending = session.pending_chat = _ChatPrompt(CHATMENU_OPTIONS, callback, len(options))
    if deferred_busy_if is not None:
        _defer_busy(session, CHAT_MODAL,
                    lambda player: player.pending_chat is pending and deferred_busy_if())
    return pending


def held_choice_dialog(session, item, title, options, callback, *, slot=None, busy=False):
    from api.player_output.ui_api import held_item_reply

    submit = held_item_reply(session, item, callback, slot=slot)
    if submit is not None:
        choice_dialog(session, title, options, submit, busy=busy)


@dataclass(slots=True)
class Dialogue:
    session: object
    npc_id: int | None = None
    name: str | None = None
    valid: Callable[[], bool] | None = None

    @classmethod
    def for_loc(cls, session, interaction, *, valid=None):
        from engine.game.movement import action_position

        origin = action_position(session)
        present = interaction.target_is_present if interaction else None

        def current():
            return (action_position(session) == origin and (present is None or present())
                    and (valid is None or valid()))

        return cls(session, valid=current)

    def player(self, text, *, expression=567):
        return partial(player_dialogue, self.session, text, expression=expression)

    def npc(self, text, *, expression=567):
        if self.npc_id is None:
            raise ValueError("An NPC line requires a speaker")
        return partial(npc_dialogue, self.session, self.npc_id, self.name, text, expression=expression)

    def message(self, text):
        return partial(mesbox, self.session, text)

    def choice(self, title, options, *, busy=False, defer_busy=False):
        return partial(choice_dialog, self.session, title, options, busy=busy,
                       deferred_busy_if=self._can_resume if defer_busy else None)

    def string(self, title):
        return partial(string_dialog, self.session, title)

    def start(self, script, *args):
        self._advance(script(self, *args))

    def _can_resume(self):
        combat = getattr(self.session, "combat", None)
        return (getattr(self.session, "logged_in", True) and not is_delayed(self.session)
                and getattr(combat, "dying_ticks", -1) < 0
                and (self.valid is None or self.valid()))

    def _advance(self, conversation, reply=None):
        def resume(value=None, *, cancel=False):
            nonlocal conversation
            # Both callbacks belong to this prompt alone, even after a new yield.
            current, conversation = conversation, None
            if current is None:
                return
            if cancel:
                current.close()
            else:
                self._advance(current, value)

        try:
            if not self._can_resume():
                resume(cancel=True)
                return
            try:
                prompt = conversation.send(reply)
            except StopIteration:
                return
            pending = prompt(resume)
            pending.on_cancel = partial(resume, cancel=True)
        except Exception:
            resume(cancel=True)
            raise


def npc_dialogue(session, npc_id, name, text, callback=None, *, expression=567):
    head = components.chat_left_head
    return _head_dialogue(session, interfaces.chat_left, head, components.chat_left_name,
                          components.chat_left_text, components.chat_left_continue,
                          interface_output.set_npc_head(*head, npc_id), name, text, callback, expression)


def player_dialogue(session, text, callback=None, *, expression=567):
    head = components.chat_right_head
    return _head_dialogue(session, interfaces.chat_right, head, components.chat_right_name,
                          components.chat_right_text, components.chat_right_continue,
                          interface_output.set_player_head(*head), session.username, text, callback, expression)


def _head_dialogue(session, iface, head, name_component, text_component, continue_component,
                   head_packet, name, text, callback, expression):
    from api.player_output.ui_api import _open_sub, SUB_MODAL, if_set_events, if_set_text, run_client_script

    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
    _flush_varps(session)
    run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
    _open_sub(session, iface, *CHAT_MODAL, SUB_MODAL, "head_dialogue")
    _send(session, *head_packet, "dialogue_head")
    _send(session, *interface_output.set_anim(*head, expression), "dialogue_expression")
    if_set_text(session, name_component, name)
    if_set_text(session, text_component, text)
    run_client_script(session, CS2_IF_SETTEXTALIGN,
                      1, 1, 16, (text_component[0] << 16) | text_component[1])
    if_set_events(session, continue_component, -1, -1, EV_PAUSEBUTTON)
    if_set_text(session, continue_component, "Click here to continue")
    session.pending_chat = _ChatPrompt(continue_component, callback)
    return session.pending_chat


MESSAGEBOX_INTERFACE = 229
MESSAGEBOX_TEXT = (229, 3)
MESSAGEBOX_CONTINUE = (229, 4)
CS2_IF_SETTEXTALIGN = 600


def mesbox(session, text, callback, *, continued=True):
    from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                          if_set_text, if_set_events,
                                          run_client_script)
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 0)
    _flush_varps(session)
    _show_chatmodal(session)
    _open_sub(session, MESSAGEBOX_INTERFACE, *CHAT_MODAL, SUB_MODAL, "messagebox")
    if_set_text(session, MESSAGEBOX_TEXT, text)
    run_client_script(session, CS2_IF_SETTEXTALIGN,
                      1, 1, 31, (229 << 16) | 3)
    if not continued:
        if_set_text(session, MESSAGEBOX_CONTINUE, "")
        session.pending_chat = _ChatPrompt(MESSAGEBOX_CONTINUE, None, continued=False)
        return session.pending_chat
    if_set_events(session, MESSAGEBOX_CONTINUE,
                  start=-1, end=-1, mask=EV_PAUSEBUTTON)
    if_set_text(session, MESSAGEBOX_CONTINUE, "Click here to continue")
    run_client_script(session, 1508, "0")
    session.pending_chat = _ChatPrompt(MESSAGEBOX_CONTINUE, callback)
    return session.pending_chat


OBJECTBOX_INTERFACE = 193
OBJECTBOX_UNIVERSE = (OBJECTBOX_INTERFACE, 0)
OBJECTBOX_ITEM = (OBJECTBOX_INTERFACE, 1)
OBJECTBOX_TEXT = (OBJECTBOX_INTERFACE, 2)
CS2_OBJBOX_SETBUTTONS = 2868
ITEM_STATEMENT_ZOOM = 400


def item_statement(session, item_id, text, callback=None, *, announce=True, busy=False, on_close=None):
    from api.player_output.ui_api import (
        SUB_MODAL, _open_sub, if_set_events, if_set_text, mes, run_client_script,
    )

    if announce:
        mes(session, text)
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 0)
    _flush_varps(session)
    _show_chatmodal(session)
    _open_sub(session, OBJECTBOX_INTERFACE, *CHAT_MODAL, SUB_MODAL, "objectbox", busy=busy)
    run_client_script(session, CS2_OBJBOX_SETBUTTONS, "Click here to continue")
    if_set_events(session, OBJECTBOX_UNIVERSE, 0, 1, EV_PAUSEBUTTON)
    _send(session, *interface_output.set_object(*OBJECTBOX_ITEM, item_id, ITEM_STATEMENT_ZOOM), "objectbox item")
    if_set_text(session, OBJECTBOX_TEXT, text)
    session.pending_chat = _ChatPrompt(OBJECTBOX_UNIVERSE, callback, on_close=on_close)


def double_item_statement(session, first, second, text, callback=None):
    from api.player_output.ui_api import SUB_MODAL, _open_sub, if_set_events, if_set_text, mes

    mes(session, text)
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 0)
    _flush_varps(session)
    _show_chatmodal(session)
    _open_sub(session, 11, *CHAT_MODAL, SUB_MODAL, "objectbox_double")
    if_set_events(session, (11, 4), -1, -1, EV_PAUSEBUTTON)
    if_set_text(session, (11, 4), "Click here to continue")
    _send(session, *interface_output.set_object(11, 1, first, ITEM_STATEMENT_ZOOM), "objectbox first")
    _send(session, *interface_output.set_object(11, 3, second, ITEM_STATEMENT_ZOOM), "objectbox second")
    if_set_text(session, (11, 2), text)
    session.pending_chat = _ChatPrompt((11, 4), callback)


def object_dialog(session, title, callback, *, market_only=False):
    from api.player_output.ui_api import InputDialog, clear_chat_dialog, run_client_script

    clear_chat_dialog(session)
    session.pending_input = InputDialog(session, "object", callback)
    run_client_script(session, client_scripts.meslayer_mode14, title, int(market_only), -1, 1)


def string_dialog(session, title, callback):
    from api.player_output.ui_api import InputDialog, clear_chat_dialog, run_client_script

    clear_chat_dialog(session)
    session.pending_input = InputDialog(session, "string", callback)
    run_client_script(session, CS2_MESLAYER_MODE9, title, 0)
    return session.pending_input


def name_dialog(session, title, callback):
    from api.player_output.ui_api import InputDialog, clear_chat_dialog, run_client_script

    clear_chat_dialog(session)
    session.pending_input = InputDialog(session, "name", callback)
    run_client_script(session, 109, title)


def register_modal_pausebutton(bus, interface, handler, *, resolve_selection=None):
    from api.player_output.ui_api import MAINMODAL, if_close_sub
    from api.script.script_dsl import modal_open

    def resume(session, child, sub):
        if not modal_open(session, (interface,)):
            return
        if not session.ui.has_event(interface, child, sub, IfEvent.PauseButton):
            return
        if resolve_selection is None:
            args = (child, sub)
        else:
            args = resolve_selection(session, child, sub)
            if args is None:
                return
            if_close_sub(session, MAINMODAL)
        if not is_delayed(session):
            handler(session, *args)

    bus.subscribe("pause_button", interface, resume)


def register_modal_selection(bus, component, handler):
    def select(session, child, sub):
        if child == component[1] and session.main_modal_data is not None:
            return session.main_modal_data, sub

    register_modal_pausebutton(bus, component[0], handler, resolve_selection=select)


def register_modal_confirmation(bus, accept, decline, on_accept):
    from api.player_output.ui_api import MAINMODAL, if_close_sub
    from api.script.script_dsl import modal_open, on_modal_button

    modal = (accept[0],)

    def answer(session, op, *, accepted):
        if not modal_open(session, modal):
            return False
        offer = session.main_modal_data
        if offer is None:
            return False
        if_close_sub(session, MAINMODAL)
        if accepted:
            on_accept(session, offer)

    def resume(session, child, sub):
        if child in (accept[1], decline[1]):
            bus.publish("if_button", pack_combined(accept[0], child), session=session, op=1, sub=sub)

    bus.subscribe("pause_button", accept[0], resume)
    for component, accepted in ((accept, True), (decline, False)):
        on_modal_button(bus, component, modal, partial(answer, accepted=accepted))


def handle_resume_pausebutton(bus, session, message, players):
    iface, child, sub = message
    try:
        bus.publish("pause_button", iface, session=session, child=child, sub=sub)
    except Exception:
        logger.exception("[%s] pausebutton handler failed iface=%s", session.username, iface)


def _resume_input(kind, session, value, players):
    from api.player_output.ui_api import resume_input

    resume_input(session, kind, value)


def register_dialog_packets(bus, registry):
    bus.subscribe("pause_button", interfaces.skillmulti, _skill_menu_continue)
    for interface in (CHATMENU_INTERFACE, MESSAGEBOX_INTERFACE, OBJECTBOX_INTERFACE, 11,
                      interfaces.chat_left, interfaces.chat_right, CONFIRM_DESTROY[0]):
        bus.subscribe("pause_button", interface, partial(_continue_chat, interface))

    register_interface_handler(registry, "RESUME_PAUSEBUTTON", partial(handle_resume_pausebutton, bus))
    for packet, kind in (("RESUME_P_STRINGDIALOG", "string"), ("RESUME_P_NAMEDIALOG", "name"),
                         ("RESUME_P_OBJDIALOG", "object")):
        register_interface_handler(registry, packet, partial(_resume_input, kind))
