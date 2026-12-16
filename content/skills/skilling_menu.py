"""Player-scoped skillmulti interactions shared by production skills."""
from collections.abc import Callable
from dataclasses import dataclass

from api.config import refs
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_close_chat, if_open_chat, if_set_events, run_client_script

PREVIOUS_SELECTION_VARP = 2673  # varp.skillmulti_previousselection
MENU_CAP = len(refs.SKILLMULTI_ITEMS)


@dataclass(frozen=True, slots=True)
class SkillMultiEntry:
    obj: int
    name: str
    value: object = None
    max_count: int = 28


@dataclass(frozen=True, slots=True)
class SkillMultiConfig:
    action_type: int
    title: str
    entries: tuple[SkillMultiEntry, ...]
    quantity_varp: int | None = None
    default_amount: int | None = None
    show_unavailable: bool = False
    events_end_at_max_count: bool = False
    events_after_setup: bool = False


@dataclass(frozen=True, slots=True)
class SkillMultiSelection:
    entry: SkillMultiEntry
    amount: int


def open_skill_multi(launcher: ProtectedAccessLauncher, player, config: SkillMultiConfig,
                     on_complete: Callable[[SkillMultiSelection], None]) -> bool:
    entries = tuple(e for e in config.entries if e.max_count > 0 or config.show_unavailable)
    if not entries:
        return False
    if len(entries) > MENU_CAP:
        raise ValueError(f"skillmulti accepts at most {MENU_CAP} entries")
    maximum = max(1, max(e.max_count for e in entries))
    end = maximum if config.events_end_at_max_count else 28
    buttons = refs.SKILLMULTI_ITEMS[:len(entries)]

    def menu(access):
        suggested = config.default_amount if config.default_amount is not None else maximum
        if config.quantity_varp is not None:
            remembered = player.varps.get_varp(config.quantity_varp)
            suggested = min(remembered, maximum) if remembered else maximum
        labels = "|".join([config.title, *(e.name for e in entries)])
        objects = [e.obj for e in entries] + [-1] * (MENU_CAP - len(entries))
        args = (config.action_type, labels, maximum, *objects, suggested)

        group = refs.interfaces.skillmulti
        if_open_chat(player, group, 1)
        try:
            if config.events_after_setup:
                run_client_script(player, refs.client_scripts.skillmulti_setup, *args)
            for button in buttons:
                if_set_events(player, button, 0, end, IfEvent.PauseButton)
            if not config.events_after_setup:
                run_client_script(player, refs.client_scripts.skillmulti_setup, *args)
            reply = yield from access.pause_button()
            if_close_chat(player)
        finally:
            # Logout cancels the generator without sending to a closed connection.
            player.ui.close_modal(group)

        index = refs.SKILLMULTI_ITEM_INDEX.get(reply.component[1])
        if reply.component[0] != group or index is None or index >= len(entries):
            return
        entry = entries[index]
        amount = max(0, min(max(1, reply.subcomponent), entry.max_count))
        player.varps.set_varp(PREVIOUS_SELECTION_VARP, index)
        if config.quantity_varp is not None:
            # Server-only quantity. Zero means "All" on the next menu.
            remembered = 0 if reply.subcomponent >= maximum else amount
            player.varps.set_server_varp(config.quantity_varp, remembered)
        on_complete(SkillMultiSelection(entry, amount))

    return launcher.launch_modal(player, menu)
