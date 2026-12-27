import random

from api.instances.instance_settings import get_settings
from api.mechanics.service_payment import COINS
from api.player_output.dialogs import Dialogue
from engine.game.inv import _get_inv, inv_has

CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 4
ACCESS = ("private", "friends", "code")
JOIN_OPTIONS = ("Join Friend's Instance.", "Join by Code.", "Cancel.")


def generate_code():
    return "".join(random.choice(CODE_CHARS) for _ in range(CODE_LENGTH))


def instance_entry(script, player, interaction):
    mgr = script.manager
    if mgr.session_for_player(player) is not None:
        mgr._mes(player, "You are already inside an instance.")
        return
    spec = get_settings(script.key)
    if spec is None:
        mgr._mes(player, "No instance available.")
        return
    owner = mgr._pid(player)
    owned = mgr.session_for_owner(owner)

    def valid():
        return (mgr._pid(player) == owner
                and mgr.session_for_player(player) is None and mgr.session_for_owner(owner) is owned
                and (owned is None or owned.owner == owner) and get_settings(script.key) is spec)

    existing = owned if owned and owned.key == script.key else None
    Dialogue.for_loc(player, interaction, valid=valid).start(_menu, script, spec, existing)


def _enter(player, script, spec, request):
    # A real-map lever may be interrupted. Defer even the fee and the
    # allocation until arrival, then recheck access against the live room.
    def admit():
        if get_settings(script.key) is spec and script.manager.session_for_player(player) is None:
            script.complete_instance_entry(player, request())

    if spec.boundary is None:
        admit()  # Copied rooms run the transition in complete_instance_entry.
    else:
        script.enter_transition(player, admit)


def _menu(dialogue, script, spec, owned):
    player = dialogue.session
    mgr = script.manager
    if owned is None:
        name_row = 2
        pick = yield dialogue.choice(spec.boss_name, ("Create Private Instance.", *JOIN_OPTIONS))
        if pick == 1:
            yield from _create(dialogue, script, spec)
            return
    else:
        name_row = 3
        pick = yield dialogue.choice(spec.boss_name, (
            "Rejoin Private Instance.", "Edit Instance Settings.", *JOIN_OPTIONS,
        ))
        if pick == 1:
            _enter(player, script, spec, lambda: mgr.join(player, owned, script._tick(), force_access=True))
            return
        if pick == 2:
            yield from _edit_access(dialogue, mgr, owned)
            return

    if pick == name_row:
        name = (yield dialogue.string("Enter the player's name:")).strip()
        if not name:
            mgr._mes(player, "No player name entered.")
            return
        session = mgr.session_for_member_name(name, key=script.key)
        if session is None:
            mgr._mes(player, f"No {script.key} instance found for '{name}'.")
            return
        code = None
    elif pick == name_row + 1:
        code = (yield dialogue.string("Enter the join code:")).strip().upper()
        if not code:
            mgr._mes(player, "No code entered.")
            return
        session = next((s for s in mgr.sessions_for_key(script.key)
                        if s.access == "code" and s.access_code and s.access_code.upper() == code), None)
        if session is None:
            mgr._mes(player, f"No {script.key} instance found with that code.")
            return
    else:
        return
    _enter(player, script, spec, lambda: mgr.join(player, session, script._tick(), code=code))


def _create(dialogue, script, spec):
    player = dialogue.session
    mgr = script.manager
    rec = "-"
    if spec.recommended_combat:
        rec = f"{spec.recommended_combat[0]}-{spec.recommended_combat[1]}"
    mgr._mes(player, f"<col=8f0000>Instance Setup:</col> {spec.boss_name}")
    mgr._mes(player, f"Recommended Combat: {rec}+ | Team Size: {spec.team_size}")
    pick = yield dialogue.choice("Who can join your instance?", (
        "Private - only you.", "Friends - anyone.", "Code - share a join code.", "Cancel.",
    ))
    if pick == 4:
        mgr._mes(player, "Instance creation cancelled.")
        return
    access = ACCESS[pick - 1]
    code = generate_code() if access == "code" else None
    if code:
        mgr._mes(player, f"Join code: <col=8f0000>{code}</col> - share it to let others join.")
    fee = spec.fee
    confirm = yield dialogue.choice(f"Create a {spec.boss_name} instance?", (
        f"Yes - pay {fee:,} coins and create.", "No.",
    ))
    if confirm != 1 or spec.fee != fee:
        mgr._mes(player, "Instance creation cancelled.")
        return
    if fee and not inv_has(_get_inv(player), COINS, fee):
        mgr._mes(player, f"You need {fee:,} coins to create this instance.")
        return

    def create():
        if spec.fee != fee:
            return ("failed", "Instance creation cancelled.")
        return mgr.create(player, script.key, script._tick(), access=access, code=code)

    _enter(player, script, spec, create)


def _edit_access(dialogue, mgr, session):
    player = dialogue.session
    label = f"Code ({session.access_code})" if session.access == "code" else session.access.capitalize()
    mgr._mes(player, f"Current access: {label}")
    pick = yield dialogue.choice("Change instance access?", (
        "Private - only you.", "Friends - anyone.", "New Code - generate a new join code.", "Cancel.",
    ))
    if pick == 4:
        mgr._mes(player, "No changes made.")
        return
    session.access = ACCESS[pick - 1]
    session.access_code = generate_code() if session.access == "code" else None
    if session.access_code:
        mgr._mes(player, f"New join code: <col=8f0000>{session.access_code}</col>")
    else:
        mgr._mes(player, "Instance access updated.")
