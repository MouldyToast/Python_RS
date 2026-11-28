"""
api/instances/instance_menus.py — dialog-driven create/join/edit flows
(Wave 5, the menu half of OpenRune's InstanceCreateScript.kt /
InstanceScript.kt).

Kotlin's suspend-based `choice4(...) -> pick` becomes callback chaining
over api/player_output/dialogs — each step schedules the next in its
callback.  Flow structure, wording, and pick numbering match the
Kotlin exactly (choice picks are 1-based).

Entry point: instance_entry(script, player) — wired as
InstanceScript.default_instance_entry by the Wave 5 patch, so KBD's
op5 lever (and any future boss's default entry object) opens the menu.

All dialog calls go through the `dialogs` module attribute lookup so
tests can stub `dialogs.choice_dialog` / `dialogs.string_dialog` with
scripted answers.
"""
import logging
import random

from api.player_output import dialogs
from api.instances.instance_session import GRACE

logger = logging.getLogger("rsprox.instances.menus")

CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 4


def generate_code():
    return "".join(random.choice(CODE_CHARS) for _ in range(CODE_LENGTH))


def _access_label(session):
    if session.access == "private":
        return "Private"
    if session.access == "friends":
        return "Friends"
    if session.access == "code":
        return f"Code ({session.access_code})"
    return session.access


# ----------------------------------------------------------------------
# Entry
# ----------------------------------------------------------------------

def instance_entry(script, player):
    """OpenRune InstanceCreateScript.instanceEntry."""
    mgr = script.manager
    if mgr.session_for_player(player) is not None:
        mgr._mes(player, "You are already inside an instance.")
        return
    spec = script_settings(script)
    if spec is None:
        mgr._mes(player, "No instance available.")
        return
    owned = mgr.session_owned_by(script.key, mgr._pid(player))
    if owned is not None:
        show_menu_with_existing(script, player, spec, owned)
    else:
        show_menu_no_instance(script, player, spec)


def script_settings(script):
    from api.instances.instance_settings import get_settings
    return get_settings(script.key)


def show_menu_no_instance(script, player, spec):
    def on_pick(pick):
        if pick == 1:
            show_create_dialogue(script, player, spec)
        elif pick == 2:
            join_by_name(script, player)
        elif pick == 3:
            join_by_code(script, player)
        # 4 = Cancel — nothing

    dialogs.choice_dialog(player, spec.boss_name, [
        "Create Private Instance.",
        "Join Friend's Instance.",
        "Join by Code.",
        "Cancel.",
    ], on_pick)


def show_menu_with_existing(script, player, spec, session):
    mgr = script.manager

    def on_pick(pick):
        if pick == 1:
            result = mgr.join(player, session, script._tick(),
                              force_access=True)
            script.complete_instance_entry(player, result)
        elif pick == 2:
            edit_instance_settings(script, player, session)
        elif pick == 3:
            join_by_name(script, player)
        elif pick == 4:
            join_by_code(script, player)
        # 5 = Cancel

    dialogs.choice_dialog(player, spec.boss_name, [
        "Rejoin Private Instance.",
        "Edit Instance Settings.",
        "Join Friend's Instance.",
        "Join by Code.",
        "Cancel.",
    ], on_pick)


# ----------------------------------------------------------------------
# Create
# ----------------------------------------------------------------------

def show_create_dialogue(script, player, spec):
    """Access pick → fee confirm → manager.create."""
    mgr = script.manager
    rec = "-"
    if spec.recommended_combat:
        rec = f"{spec.recommended_combat[0]}-{spec.recommended_combat[1]}"
    mgr._mes(player, f"<col=8f0000>Instance Setup:</col> {spec.boss_name}")
    mgr._mes(player, f"Recommended Combat: {rec}+ | "
                     f"Team Size: {spec.team_size}")

    def on_access(pick):
        if pick == 4:
            mgr._mes(player, "Instance creation cancelled.")
            return
        access = {1: "private", 2: "friends", 3: "code"}[pick]
        code = generate_code() if access == "code" else None
        if code is not None:
            mgr._mes(player, f"Join code: <col=8f0000>{code}</col> - "
                             f"share it to let others join.")
        _confirm_create(script, player, spec, access, code)

    dialogs.choice_dialog(player, "Who can join your instance?", [
        "Private - only you.",
        "Friends - anyone.",
        "Code - share a join code.",
        "Cancel.",
    ], on_access)


def _confirm_create(script, player, spec, access, code):
    mgr = script.manager
    fee = f"{spec.fee:,}"

    def on_confirm(pick):
        if pick != 1:
            mgr._mes(player, "Instance creation cancelled.")
            return
        result = mgr.create(player, script.key, script._tick(),
                            access=access, code=code)
        script.complete_instance_entry(player, result)

    dialogs.choice_dialog(player, f"Create a {spec.boss_name} instance?", [
        f"Yes - pay {fee} coins and create.",
        "No.",
    ], on_confirm)


# ----------------------------------------------------------------------
# Join flows
# ----------------------------------------------------------------------

def join_by_name(script, player):
    mgr = script.manager

    def on_name(name):
        name = name.strip()
        if not name:
            mgr._mes(player, "No player name entered.")
            return
        session = mgr.session_for_member_name(name, key=script.key)
        if session is None:
            mgr._mes(player, f"No {script.key} instance found for '{name}'.")
            return
        result = mgr.join(player, session, script._tick())
        script.complete_instance_entry(player, result)

    dialogs.string_dialog(player, "Enter the player's name:", on_name)


def join_by_code(script, player):
    mgr = script.manager

    def on_code(code):
        code = code.strip().upper()
        if not code:
            mgr._mes(player, "No code entered.")
            return
        session = next(
            (s for s in mgr.sessions_for_key(script.key)
             if s.access == "code" and s.access_code
             and s.access_code.upper() == code),
            None)
        if session is None:
            mgr._mes(player, f"No {script.key} instance found with that code.")
            return
        result = mgr.join(player, session, script._tick(), code=code)
        script.complete_instance_entry(player, result)

    dialogs.string_dialog(player, "Enter the join code:", on_code)


# ----------------------------------------------------------------------
# Settings editing
# ----------------------------------------------------------------------

def edit_instance_settings(script, player, session):
    mgr = script.manager
    mgr._mes(player, f"Current access: {_access_label(session)}")

    def on_pick(pick):
        if pick == 1:
            session.access, session.access_code = "private", None
        elif pick == 2:
            session.access, session.access_code = "friends", None
        elif pick == 3:
            session.access, session.access_code = "code", generate_code()
        else:
            mgr._mes(player, "No changes made.")
            return
        if session.access == "code":
            mgr._mes(player, f"New join code: "
                             f"<col=8f0000>{session.access_code}</col>")
        else:
            mgr._mes(player, "Instance access updated.")

    dialogs.choice_dialog(player, "Change instance access?", [
        "Private - only you.",
        "Friends - anyone.",
        "New Code - generate a new join code.",
        "Cancel.",
    ], on_pick)
