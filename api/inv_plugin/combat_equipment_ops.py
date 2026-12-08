"""
combat_equipment_ops.py — inventory/worn equipment operations.

Methods extracted from CombatSystem Phase 2b: handle_inventory_click,
equip_from_inv, handle_worn_click, unequip, drop_from_inv,
after_equipment_change, _send_both_invs, _first_free,
_update_appearance, _update_combat_tab, equipment_bonus_texts.

Every function takes an EquipCtx (built once in _install_data)
carrying the instance attrs it needs — equipment, server, and the
three combat-tab UI refs.
"""

__all__ = [
    "EquipCtx",
    "_first_free",
    "_send_both_invs",
    "_update_appearance",
    "_update_combat_tab",
    "after_equipment_change",
    "drop_from_inv",
    "equip_from_inv",
    "equipment_bonus_texts",
    "handle_equip_side_click",
    "handle_inventory_click",
    "handle_worn_click",
    "unequip",
]

import logging
from collections import namedtuple

from api.config.refs import components

from api.combat.combat_commons import (
    VARBIT_AUTOCAST_DEFMODE, VARBIT_AUTOCAST_SET, VARBIT_AUTOCAST_SPELL,
    _inv,
)
from api.combat.combat_weapon.combat_equipment import (
    CLIENT_ONLY_WEARPOS, INV_WORN, PARAM_ATTACK_CRUSH,
    PARAM_ATTACK_MAGIC, PARAM_ATTACK_RANGED, PARAM_ATTACK_SLASH,
    PARAM_ATTACK_STAB, PARAM_DEFENCE_CRUSH, PARAM_DEFENCE_MAGIC,
    PARAM_DEFENCE_RANGED, PARAM_DEFENCE_SLASH, PARAM_DEFENCE_STAB,
    PARAM_MELEE_STRENGTH, PARAM_PRAYER_BONUS, PARAM_RANGED_STRENGTH,
    WEARPOS_HAT, WEARPOS_LEFTHAND, WEARPOS_LEGS,
    WEARPOS_RIGHTHAND, WEARPOS_TORSO,
    magic_damage_bonus_base, offensive_magic_bonus, worn_bonuses,
)
from api.player.worn.equipment_checks import (
    is_tumekens_shadow, is_virtus_mask, is_virtus_robe_bottom,
    is_virtus_robe_top,
)
from api.player_output.output import _flush_varps, _msg, _send
from engine.game.inv import INV_INVENTORY
from engine.game.item import item_meta
from api.combat.combat_weapon.combat_equipment import (
    BUTTON_OP_EXAMINE, BUTTON_OP_TO_HELD_OP,
    WEAPON_CATEGORY_IDS, WEAPON_CATEGORY_TEXT,
)

logger = logging.getLogger("rsprox.combat")

# Context bundle built once in CombatSystem._install_data and
# captured by the handler closures.  Every equipment-ops function
# receives this as its first positional arg.
EquipCtx = namedtuple("EquipCtx", [
    "equipment",               # EquipmentDefs instance
    "server",                  # GameServer (for _stackable_ids in unequip)
    "varbit_weapon_category",  # resolved varbit id or None
    "comp_combat_title",       # resolved (iface, child) or None
    "comp_combat_category",    # resolved (iface, child) or None
])


# ------------------------------------------------------------------
# low-level inventory helpers
# ------------------------------------------------------------------

def _send_both_invs(session):
    from api.player_output.output import _send_inv
    _send_inv(session, INV_INVENTORY, _inv(session))
    _send_inv(session, INV_WORN, session.worn)


def _first_free(inv):
    try:
        return inv.index(None)
    except ValueError:
        return None


# ------------------------------------------------------------------
# inventory click (IF_BUTTONX on inventory:items)
# ------------------------------------------------------------------

def handle_inventory_click(ctx, session, op, sub):
    """IF_BUTTONX on inventory:items. `sub` = inventory slot, `op` =
    client button op (SHIFTED — rsmod HeldOpScript.toHeldOp)."""
    inv = _inv(session)
    if not (0 <= sub < len(inv)) or inv[sub] is None:
        return
    obj_id, count = inv[sub]
    if op == BUTTON_OP_EXAMINE:
        _msg(session, ctx.equipment.examine(obj_id))
        return
    held_op = BUTTON_OP_TO_HELD_OP.get(op)
    if held_op is None:
        logger.info(f"[{session.username}] inv click op={op} "
                    f"(unmapped) on {ctx.equipment.name(obj_id)}")
        return
    from engine.interact.interaction_state import cancel_interaction_action
    cancel_interaction_action(session)
    # Bus-first (rsmod HeldOpScript typed events): a plugin handler
    # for (held_op, obj) overrides the engine defaults below — e.g.
    # tumekens_charging blocks Wield on the uncharged shadow.
    bus = getattr(ctx.server, "bus", None)
    if bus is not None and bus.publish(
            f"held_op{held_op}", obj_id,
            session=session, slot=sub, obj_id=obj_id, op=held_op):
        return
    iop_text = ctx.equipment.iops(obj_id).get(held_op, "")
    # rsmod opHeld2: default action for held op 2 is equip whenever
    # the obj is equipable — regardless of the iop label.
    equipable = ctx.equipment.wearpos(obj_id)[0] is not None
    if held_op == 2 and equipable:
        equip_from_inv(ctx, session, sub)
        return
    # The op2 rule above is rsmod's opHeld2 default and covers 5249 of the
    # 5378 equipable objs in dump.obj. The remaining 129 carry the label on
    # another slot — 126 on iop1, 3 on iop4 — and had no way to be equipped
    # at all. Mostly the pre-2020 degradable crystal gear (crystal bow
    # 4213-4224, crystal halberd 13091-13102, the nzone copies 13080-13090).
    # Equip on the label wherever it sits.
    if equipable and iop_text.strip().lower() in ("wear", "wield", "equip"):
        equip_from_inv(ctx, session, sub)
        return
    # iop5 default: client ObjType initializes inventory ops to
    # {null, null, null, null, "Drop"} before decode — the dump
    # omits it, so default-Drop items resolve ''. Explicit non-Drop
    # iop5 labels (Destroy, Release) open the confirmdestroy dialog.
    if iop_text.lower() == "drop" or (held_op == 5 and not iop_text):
        drop_from_inv(ctx, session, sub)
        return
    if iop_text.lower() in ("destroy", "release"):
        _confirm_destroy(ctx, session, sub, obj_id, count)
        return
    logger.info(f"[{session.username}] held op {held_op} "
                f"'{iop_text}' on {ctx.equipment.name(obj_id)} — "
                f"unhandled")
    _msg(session, "Nothing interesting happens.")


# ------------------------------------------------------------------
# equip / unequip / drop
# ------------------------------------------------------------------

def equip_from_inv(ctx, session, inv_slot):
    """rsmod HeldEquipOp.equip — swap into the primary wearpos,
    unequip conflicting wearpos2/3 slots (and the 2h weapon when a
    shield goes on). Stat requirements are skipped on this offline
    sandbox (::master exists); documented simplification."""
    inv = _inv(session)
    obj = inv[inv_slot]
    obj_id, count = obj
    name = ctx.equipment.name(obj_id)
    wp1, wp2, wp3 = ctx.equipment.wearpos(obj_id)
    if wp1 is None:
        _msg(session, "You can't wear that.")
        return

    bus = getattr(ctx.server, "bus", None)
    if bus is not None:
        result = {"allow": True}
        bus.publish("can_equip", obj_id, session=session, item=obj, result=result)
        if not result["allow"]:
            return

    # conflict slots to clear (rsmod: wearpos2/3 unless client-only;
    # + RightHand when equipping to LeftHand over a 2h weapon)
    unequip_wearpos = []
    for wp in (wp2, wp3):
        if wp is not None and wp not in CLIENT_ONLY_WEARPOS:
            unequip_wearpos.append(wp)
    if wp1 == WEARPOS_LEFTHAND:
        weapon = session.worn[WEARPOS_RIGHTHAND]
        if (weapon is not None
                and ctx.equipment.is_two_handed(weapon[0])
                and WEARPOS_RIGHTHAND not in unequip_wearpos):
            unequip_wearpos.append(WEARPOS_RIGHTHAND)

    # space check: the primary occupant reuses inv_slot; every extra
    # unequip needs a free slot (minus the one freed if primary was
    # empty — rsmod: intoSlot = invSlot when !unequipPrimary)
    primary_occupied = session.worn[wp1] is not None
    extra = [wp for wp in unequip_wearpos if session.worn[wp] is not None]
    free_needed = len(extra) - (0 if primary_occupied else 1)
    if free_needed > 0:
        frees = sum(1 for s in inv if s is None) - 1 + 1  # inv_slot
        # inv_slot itself frees up; count holes excluding it:
        frees = sum(1 for i, s in enumerate(inv)
                    if s is None and i != inv_slot)
        if frees < free_needed:
            _msg(session, "You don't have enough free space to do that.")
            return

    # --- transaction ---
    inv[inv_slot] = None
    displaced = session.worn[wp1]
    session.worn[wp1] = obj
    if displaced is not None:
        from engine.game.inv import _stackable_ids
        if (displaced[0] == obj_id
                and obj_id in _stackable_ids(ctx.server)):
            # same STACKABLE item already worn (arrows, darts, bolts)
            # — merge counts. Non-stackables (whips, ...) swap like
            # any other item: same check unequip() below already
            # does; rsmod invtx merges stacks only for stackables.
            session.worn[wp1] = (obj_id, displaced[1] + count)
        else:
            inv[inv_slot] = displaced
    first_extra_into_slot = not primary_occupied
    for wp in extra:
        item = session.worn[wp]
        session.worn[wp] = None
        if first_extra_into_slot:
            inv[inv_slot] = item
            first_extra_into_slot = False
        else:
            free = _first_free(inv)
            inv[free] = item        # guaranteed by the space check

    logger.info(f"[{session.username}] equip {name} -> wearpos {wp1}"
                + (f" (unequipped {[w for w in extra]})" if extra else ""))
    after_equipment_change(ctx, session)


def handle_worn_click(ctx, session, wearpos, op):
    """IF_BUTTON on a wornitems slot. op1 = Remove (rsmod
    WornInteractions.wornOp1 -> unequip), op10 = Examine."""
    item = session.worn[wearpos] if wearpos < len(session.worn) else None
    if item is None:
        return
    if op == BUTTON_OP_EXAMINE:
        _msg(session, ctx.equipment.examine(item[0]))
        return
    # Bus-first (rsmod WornOpScript typed events). Worn op indexing:
    # op1=Remove; obj worn ops assumed to arrive at their raw index
    # (op2 = the item's first custom worn op, e.g. Tumeken Check) —
    # flagged for live verification.
    bus = getattr(ctx.server, "bus", None)
    if bus is not None and bus.publish(
            f"worn_op{op}", item[0],
            session=session, wearpos=wearpos, obj_id=item[0], op=op):
        return
    if op == 1:
        unequip(ctx, session, wearpos)
        return
    logger.info(f"[{session.username}] worn op {op} on wearpos "
                f"{wearpos} ({ctx.equipment.name(item[0])}) — unhandled")


def handle_equip_side_click(ctx, session, sub, op):
    """IF_BUTTONX on equipment_side:items (85:0) — the inventory grid
    beside the equipment-stats screen. rsmod
    EquipmentStats.opHeldSide.

    The ops here are NOT the shifted inventory:items ops: CS2 154
    interface_inv_draw_slot_big assigns op1 from the init string
    ("Equip") and hardcodes op10="Examine", so BUTTON_OP_TO_HELD_OP
    does not apply. op1 is rsmod's opHeld2 — the same held-op-2 path
    inventory:items reaches via client op3 — so plugin overrides keyed
    on "held_op2" (tumekens_charging, ...) still get first refusal.

    Returns True when the worn set changed, so the caller can rerun
    updateBonuses (rsmod does the same `obj != inv[invSlot]` check).
    """
    from engine.game.inv import inv_send
    inv = _inv(session)
    if not (0 <= sub < len(inv)) or inv[sub] is None:
        inv_send(session, inv)                   # rsmod resendSlot
        return False
    before = inv[sub]
    obj_id = before[0]
    if op == BUTTON_OP_EXAMINE:
        _msg(session, ctx.equipment.examine(obj_id))
        return False
    if op != 1:
        logger.info(f"[{session.username}] equipment_side op {op} on "
                    f"{ctx.equipment.name(obj_id)} — unhandled")
        return False
    if ctx.equipment.wearpos(obj_id)[0] is None:
        _msg(session, "You can't equip that.")
        return False
    bus = getattr(ctx.server, "bus", None)
    if bus is not None and bus.publish(
            "held_op2", obj_id,
            session=session, slot=sub, obj_id=obj_id, op=2):
        return False
    equip_from_inv(ctx, session, sub)
    return inv[sub] != before


def unequip(ctx, session, wearpos):
    """rsmod WornUnequipOp — worn item back to the first free
    inventory slot (merging onto an existing stack of the same id)."""
    item = session.worn[wearpos]
    if item is None:
        return
    obj_id, count = item
    inv = _inv(session)
    from engine.game.inv import _stackable_ids
    merged = False
    if obj_id in _stackable_ids(ctx.server):
        for i, slot in enumerate(inv):
            if slot is not None and slot[0] == obj_id:
                inv[i] = (obj_id, slot[1] + count)
                merged = True
                break
    if not merged:
        free = _first_free(inv)
        if free is None:
            _msg(session, "You don't have enough free space to do that.")
            return
        inv[free] = item
    session.worn[wearpos] = None
    logger.info(f"[{session.username}] unequip "
                f"{ctx.equipment.name(obj_id)} from wearpos {wearpos}")
    after_equipment_change(ctx, session)


def drop_from_inv(ctx, session, inv_slot):
    """Held 'Drop' — registry-backed ground item at the player's
    tile (engine/game/ground_obj owns the wire — same path as
    death drops and ::obj, so Take can find it) + inv update."""
    inv = _inv(session)
    obj = inv[inv_slot]
    obj_id, count = obj
    inv[inv_slot] = None
    from engine.game.ground_obj import get_ground_objs
    get_ground_objs().spawn_and_send(
        session, obj_id, count, session.cur_x, session.cur_z,
        level=session.cur_level, tick=getattr(ctx.server, "tick", 0), meta=item_meta(obj))
    from api.player_output.output import _send_inv, _synth_sound
    _send_inv(session, INV_INVENTORY, inv)
    _synth_sound(session, 2739)   # put_down (rsmod synth.sym)
    logger.info(f"[{session.username}] dropped "
                f"{ctx.equipment.name(obj_id)} x{count}")


def _confirm_destroy(ctx, session, slot, obj_id, count, *,
                     title="Are you sure you want to destroy this item?",
                     note="This action cannot be undone.", confirm=None):
    """Open the confirmdestroy dialog (interface 584) as a chat modal.

    OpenRune: HeldDropOp.attemptDestroy -> Dialogue.destroyWarning ->
    ProtectedAccess.confirmDestroy.  The title/desc come from synthetic
    server-side params (destroy_note_title 65481, destroy_note_desc
    65482) injected by OpenRune's items.toml.  We use the defaults
    here; per-item overrides are a data-file addition.

    The confirmdestroy CS2 (814) creates Yes/No buttons that send
    RESUME_PAUSEBUTTON with sub=1 (Yes) or sub=0 (No).  The handler
    is registered in dialogs.py via register_pausebutton_handler.
    """
    from api.player_output.dialogs import (
        CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND, CS2_CHAT_ONSETUPCHANGE,
        EV_PAUSEBUTTON, VARBIT_CHATMODAL_UNCLAMP,
        register_pausebutton_handler,
    )
    from api.player_output.output import _flush_varps
    from api.player_output.ui_api import (
        _open_sub, SUB_MODAL, if_set_events, run_client_script,
    )

    IFACE_CONFIRMDESTROY = 584
    COMP_UNIVERSE = (584, 0)
    CS2_CONFIRMDESTROY_INIT = 814

    # Stash the pending destroy so the pausebutton handler knows what
    # to delete.  Replaces any previous pending (only one dialog at a
    # time).
    session.pending_destroy = (slot, obj_id, _inv(session)[slot], confirm)

    # Open the chat modal — same sequence as choice_dialog in
    # dialogs.py.
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 0)
    _flush_varps(session)
    run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
    _open_sub(session, IFACE_CONFIRMDESTROY,
              CHAT_MODAL[0], CHAT_MODAL[1], SUB_MODAL, "confirmdestroy")
    run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

    # CS2 814: confirmdestroy_init(obj, count, header, message)
    run_client_script(session, CS2_CONFIRMDESTROY_INIT,
                      obj_id, count, title, note)

    # Grant PauseButton events on universe children 0 (No) and 1 (Yes)
    if_set_events(session, COMP_UNIVERSE, 0, 1, EV_PAUSEBUTTON)

    # Register the one-shot pausebutton handler (idempotent — same
    # iface key overwrites).
    register_pausebutton_handler(
        IFACE_CONFIRMDESTROY,
        lambda s, child, sub, _c=ctx: _on_destroy_confirm(s, child, sub, _c))

    logger.info(f"[{session.username}] confirm destroy: "
                f"{ctx.equipment.name(obj_id)} x{count} slot={slot}")


def _on_destroy_confirm(session, child, sub, ctx):
    """RESUME_PAUSEBUTTON handler for confirmdestroy (interface 584).
    sub=1 -> Yes (destroy), sub=0 -> No (cancel)."""
    from api.player_output.output import _send_inv
    from api.player_output.ui_api import _close_sub
    from api.player_output.dialogs import CHAT_MODAL

    pending = getattr(session, "pending_destroy", None)
    session.pending_destroy = None

    # Close the chat modal
    _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "confirmdestroy")

    if sub != 1 or pending is None:
        return   # No / dismissed / stale

    slot, obj_id, item, confirm = pending
    inv = _inv(session)
    if confirm is not None:
        owned_slot = next((index for index, held in enumerate(inv) if held is item), None)
        if owned_slot is not None:
            confirm(session, inv, owned_slot, item)
        return
    if not (0 <= slot < len(inv)) or inv[slot] is None or inv[slot][0] != obj_id:
        return
    _, cur_count = inv[slot]

    # Destroy: remove from inv, NO ground item.
    inv[slot] = None
    _send_inv(session, INV_INVENTORY, inv)
    logger.info(f"[{session.username}] destroyed "
                f"{ctx.equipment.name(obj_id)} x{cur_count}")


# ------------------------------------------------------------------
# equipment side effects: invs, appearance, bonuses, combat tab
# ------------------------------------------------------------------

# Weapon categories that support autocast (OpenRune AutocastWeapons.kt
# getVarBits: Staff and BladedStaff only).
_AUTOCAST_CATEGORIES = {"Staff", "BladedStaff"}


def after_equipment_change(ctx, session, *, preserve_special=False):
    _send_both_invs(session)
    _update_appearance(ctx, session)
    _update_combat_tab(ctx, session)
    _load_saved_magic_autocast(ctx, session)
    # OpenRune WearposScript.disableSpecialAttack: clear armed spec
    # when weapon changes (prevents cross-weapon spec exploits).
    if not preserve_special and session.varps.get_varp(301):  # varp sa_attack
        session.varps.set_varp(301, 0)
    # Broadcast the change (script_dsl on_wearpos_change subscribers
    # — runecrafting tiara varbits). Published BEFORE the flush so
    # varbits the handlers set ride these same VARP packets.
    # wearpos=None: "equipment changed, recheck what you care about"
    # — this call site covers equip, unequip and displacement swaps
    # without per-slot bookkeeping.
    bus = getattr(ctx.server, "bus", None)
    if bus is not None:
        bus.publish_unbound("wearpos_change", session=session,
                            wearpos=None)
    _flush_varps(session)


_VARP_AUTOCAST_SPELL_OBJ = 4720  # varp.autocast_spell_obj (-1 = none)


def _clear_active_autocast(session):
    """CombatTabScript.clearActiveAutocast."""
    session.varps.set_varbit(VARBIT_AUTOCAST_SET, 0)
    session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, 0)
    session.varps.set_varbit(VARBIT_AUTOCAST_DEFMODE, 0)
    session.varps.set_varp(_VARP_AUTOCAST_SPELL_OBJ, -1)


def _load_saved_magic_autocast(ctx, session):
    """OpenRune CombatTabScript.onWearposChange ->
    loadSavedMagicAutocast: restore the per-weapon-category saved
    autocast if the new weapon still supports it (staff + spellbook +
    rune checks), else clear. Falls back to the Phase-4 category-only
    clear when the autocast service is missing."""
    weapon = session.worn[WEARPOS_RIGHTHAND]
    aw = getattr(ctx.server, "autocast_weapons", None)
    registry = getattr(ctx.server, "magic_spell_registry", None)
    runes = getattr(ctx.server, "magic_rune_manager", None)
    if None in (aw, registry, runes):
        fx = ctx.equipment.weapon_fx(weapon[0] if weapon else None)
        if fx.category not in _AUTOCAST_CATEGORIES:
            session.varps.set_varbit(VARBIT_AUTOCAST_SET, 0)
            session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, 0)
            session.varps.set_varbit(VARBIT_AUTOCAST_DEFMODE, 0)
        return

    varbits = aw.get_var_bits_for(weapon)
    if weapon is None or varbits is None:
        _clear_active_autocast(session)
        return

    saved_id, saved_defensive = aw.get_saved(session, varbits)
    spell = registry.get_autocast_spell(saved_id)
    if saved_id == 0 or spell is None:
        _clear_active_autocast(session)
        return

    # Official behavior note (CombatTabScript): the spellbook param is
    # NOT rechecked against the current spellbook on weapon switch.

    if not aw.can_staff_autocast_silent(weapon, saved_id):
        _clear_active_autocast(session)
        return

    # has_runes sends the missing-requirement message itself.
    if not runes.has_runes(session, spell):
        aw.reset(session, varbits)
        _clear_active_autocast(session)
        return

    session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, saved_id)
    session.varps.set_varbit(VARBIT_AUTOCAST_DEFMODE,
                             1 if saved_defensive else 0)
    session.varps.set_varbit(VARBIT_AUTOCAST_SET,
                             1 if saved_id != 0 else 0)
    session.varps.set_varp(_VARP_AUTOCAST_SPELL_OBJ, spell.obj)


def _update_appearance(ctx, session):
    """Feed PlayerInfoState the rendered wearpos 0-11 + the identkit
    slots hidden by worn items' wearpos2/wearpos3 (rsprot
    PlayerAppearanceEncoder hiddenWearposFlag)."""
    pis = session.player_info_state
    pis.worn_objs = [
        session.worn[wp][0] if session.worn[wp] is not None else None
        for wp in range(12)
    ]
    hidden = set()
    for item in session.worn:
        if item is None:
            continue
        _, w2, w3 = ctx.equipment.wearpos(item[0])
        for wp in (w2, w3):
            if wp is not None:
                hidden.add(wp)
    pis.hidden_wearpos = hidden
    pis.needs_appearance = True


def _update_combat_tab(ctx, session):
    """Weapon category varbit + title/category texts (rsmod
    PlayerInterfaceUpdates.updateCombatTab)."""
    from api.player_output.interfaces import build_if_set_text
    from net.protocol_defs_r243 import ServerProt
    weapon = session.worn[WEARPOS_RIGHTHAND]
    category = ctx.equipment.combat_tab_category(weapon[0] if weapon else None)
    cat_id = WEAPON_CATEGORY_IDS.get(category, 0)
    cat_text = WEAPON_CATEGORY_TEXT.get(category, category)
    if ctx.varbit_weapon_category is not None:
        session.varps.set_varbit(ctx.varbit_weapon_category, cat_id)
    if ctx.comp_combat_title is not None:
        title = (ctx.equipment.name(weapon[0]) if weapon else "Unarmed")
        _send(session, ServerProt.IF_SETTEXT,
              build_if_set_text(*ctx.comp_combat_title, title),
              "IF_SETTEXT(combat title)")
    if ctx.comp_combat_category is not None:
        _send(session, ServerProt.IF_SETTEXT,
              build_if_set_text(*ctx.comp_combat_category,
                                f"Category: {cat_text}"),
              "IF_SETTEXT(combat category)")


def equipment_bonus_texts(ctx, session):
    """{component_name: text} for the equipment-stats interface (84)
    — consumed by equipment_tab.open_equipment_stats."""
    b = worn_bonuses(ctx.equipment, session)
    weapon = session.worn[WEARPOS_RIGHTHAND]
    speed = ctx.equipment.weapon_fx(weapon[0] if weapon else None).speed
    secs = speed * 0.6
    fmt = lambda v: f"+{v}" if v >= 0 else str(v)

    # --- Magic DMG % (OpenRune WornBonuses.calculate display logic) ---
    # Base: param-299 sum in 0.1% units (includes elite mage void +50).
    base_tenths = magic_damage_bonus_base(ctx.equipment, session)
    if is_tumekens_shadow(weapon):
        from api.combat.combat_formulas.pvn_formulas import _player_in_toa
        from content.items.tumekens_shadow import scaled_damage_bonus
        b[PARAM_ATTACK_MAGIC] = offensive_magic_bonus(ctx.equipment, session)
        base_tenths = scaled_damage_bonus(base_tenths, _player_in_toa(session))
    # Virtus additive: +3% per piece, untripled, always shown regardless
    # of the Ancients-only combat restriction.
    virtus_add = 0
    if is_virtus_mask(session.worn[WEARPOS_HAT]):
        virtus_add += 3
    if is_virtus_robe_top(session.worn[WEARPOS_TORSO]):
        virtus_add += 3
    if is_virtus_robe_bottom(session.worn[WEARPOS_LEGS]):
        virtus_add += 3
    magic_dmg_pct = base_tenths / 10.0 + virtus_add

    return {
        components.equipment_stabatt: f"Stab: {fmt(b[PARAM_ATTACK_STAB])}",
        components.equipment_slashatt: f"Slash: {fmt(b[PARAM_ATTACK_SLASH])}",
        components.equipment_crushatt: f"Crush: {fmt(b[PARAM_ATTACK_CRUSH])}",
        components.equipment_magicatt: f"Magic: {fmt(b[PARAM_ATTACK_MAGIC])}",
        components.equipment_rangeatt: f"Range: {fmt(b[PARAM_ATTACK_RANGED])}",
        components.equipment_attackspeedbase: f"Base: {secs:.1f}s",
        components.equipment_attackspeedactual: f"Actual: {secs:.1f}s",
        components.equipment_stabdef: f"Stab: {fmt(b[PARAM_DEFENCE_STAB])}",
        components.equipment_slashdef: f"Slash: {fmt(b[PARAM_DEFENCE_SLASH])}",
        components.equipment_crushdef: f"Crush: {fmt(b[PARAM_DEFENCE_CRUSH])}",
        # rsmod maps def_range -> magicdef component and vice versa
        # (see _EQUIP_BONUS_TEXTS comments in content/equipment_tab.py):
        components.equipment_magicdef: f"Range: {fmt(b[PARAM_DEFENCE_RANGED])}",
        components.equipment_rangedef: f"Magic: {fmt(b[PARAM_DEFENCE_MAGIC])}",
        components.equipment_meleestrength:
            f"Melee STR: {fmt(b[PARAM_MELEE_STRENGTH])}",
        components.equipment_rangestrength:
            f"Ranged STR: {fmt(b[PARAM_RANGED_STRENGTH])}",
        components.equipment_magicdamage: f"Magic DMG: +{magic_dmg_pct:.1f}%",
        components.equipment_prayer: f"Prayer: {fmt(b[PARAM_PRAYER_BONUS])}",
        components.equipment_typemultiplier: "Undead: +0%",
        components.equipment_slayermultiplier: "Slayer: +0%",
    }
