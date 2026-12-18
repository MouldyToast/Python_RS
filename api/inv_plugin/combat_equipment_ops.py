__all__ = [
    "EquipCtx",
    "inventory_blocked",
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

from api.combat.combat_commons import (
    VARBIT_AUTOCAST_DEFMODE, VARBIT_AUTOCAST_SET, VARBIT_AUTOCAST_SPELL,
    _inv,
)
from api.combat.combat_weapon.combat_equipment import (
    BUTTON_OP_EXAMINE, BUTTON_OP_TO_HELD_OP, CLIENT_ONLY_WEARPOS, INV_WORN, PARAM_ATTACK_CRUSH,
    PARAM_ATTACK_MAGIC, PARAM_ATTACK_RANGED, PARAM_ATTACK_SLASH,
    PARAM_ATTACK_STAB, PARAM_DEFENCE_CRUSH, PARAM_DEFENCE_MAGIC,
    PARAM_DEFENCE_RANGED, PARAM_DEFENCE_SLASH, PARAM_DEFENCE_STAB,
    PARAM_MELEE_STRENGTH, PARAM_PRAYER_BONUS, PARAM_RANGED_STRENGTH,
    WEARPOS_HAT, WEARPOS_LEFTHAND, WEARPOS_LEGS,
    WEARPOS_RIGHTHAND, WEARPOS_TORSO, WEAPON_CATEGORY_IDS, WEAPON_CATEGORY_TEXT,
    magic_damage_bonus_base, offensive_magic_bonus, worn_bonuses,
)
from api.config.refs import components
from api.player.worn.equipment_checks import (
    held_item, is_virtus_mask, is_virtus_robe_bottom, is_virtus_robe_top, worn_item,
)
from api.player_output.output import _flush_varps, _msg, _send
from engine.game.inv import INV_INVENTORY, inv_send
from engine.game.item import item_meta
from engine.game.player_queue import is_delayed
from net import interface_output

logger = logging.getLogger("rsprox.combat")

EquipCtx = namedtuple("EquipCtx", [
    "equipment", "server", "varbit_weapon_category", "comp_combat_title", "comp_combat_category",
])


def _send_both_invs(session):
    from api.player_output.output import _send_inv
    _send_inv(session, INV_INVENTORY, _inv(session))
    _send_inv(session, INV_WORN, session.worn)


def inventory_blocked(session):
    return (is_delayed(session) or session.hp <= 0 or session.combat is None
            or session.combat.dying_ticks >= 0)


def _dispatch_item_action(bus, session, container, slot, op, subop, *, from_overlay=True):
    from api.player_output.ui_api import clear_interaction, has_modal, if_close

    item = container[slot]
    if subop is None:
        event = f"worn_op{op}"
    else:
        event = f"worn_subop{op}" if container.inv_id == INV_WORN else f"held_subop{op}"
    if not bus.contains(event, item[0]):
        return
    if from_overlay:
        if inventory_blocked(session) or has_modal(session):
            inv_send(session, container, force_full=True)
            return
        if_close(session, bus, from_overlay=True)
    if inventory_blocked(session) or container[slot] is not item:
        inv_send(session, container, force_full=True)
        return
    if subop is None:
        bus.publish(event, item[0], session=session, wearpos=slot, obj_id=item[0], op=op)
    else:
        clear_interaction(session)
        bus.publish(event, item[0], session=session, container=container, slot=slot,
                    obj_id=item[0], op=op, subop=subop)


def handle_inventory_click(ctx, session, op, sub, obj, subop=None):
    from api.player_output.ui_api import clear_interaction, if_close

    inv = _inv(session)
    held_op = BUTTON_OP_TO_HELD_OP.get(op)
    if held_op is None and (op != BUTTON_OP_EXAMINE or subop is not None):
        return
    if not 0 <= sub < len(inv):
        return
    item = inv[sub]
    if item is None or item[0] != obj:
        inv_send(session, inv, force_full=True)
        return
    if op == BUTTON_OP_EXAMINE:
        _msg(session, ctx.equipment.examine(obj))
        return

    if subop is not None:
        _dispatch_item_action(ctx.server.bus, session, inv, sub, held_op, subop)
        return
    if_close(session, ctx.server.bus, from_overlay=True)
    if inventory_blocked(session) or inv[sub] is not item:
        inv_send(session, inv, force_full=True)
        return
    clear_interaction(session)
    _dispatch_held_op(ctx, session, sub, item, held_op)


def _dispatch_held_op(ctx, session, slot, item, held_op):
    obj, count = item
    if ctx.server.bus.publish(f"held_op{held_op}", obj, session=session, slot=slot, obj_id=obj, op=held_op):
        return
    label = ctx.equipment.iops(obj).get(held_op, "").strip().lower()
    if ctx.equipment.wearpos(obj)[0] is not None and (held_op == 2 or label in ("wear", "wield", "equip")):
        equip_from_inv(ctx, session, slot)
    elif label == "drop" or (held_op == 5 and not label):
        drop_from_inv(ctx, session, slot)
    elif label in ("destroy", "release"):
        _confirm_destroy(ctx, session, slot, obj, count)
    else:
        _msg(session, "Nothing interesting happens.")


def equip_from_inv(ctx, session, inv_slot):
    inv = _inv(session)
    obj = inv[inv_slot] if 0 <= inv_slot < len(inv) else None
    if obj is None or inventory_blocked(session):
        inv_send(session, inv, force_full=True)
        return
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

    primary_occupied = session.worn[wp1] is not None
    extra = [wp for wp in unequip_wearpos if session.worn[wp] is not None]
    slots_needed = len(extra) if primary_occupied else len(extra) - 1
    if slots_needed > inv.free_space():
        _msg(session, "You don't have enough free space to do that.")
        return

    inv[inv_slot] = None
    displaced = session.worn[wp1]
    session.worn[wp1] = worn_item(obj)
    if displaced is not None:
        from engine.game.inv import _stackable_ids
        if (displaced[0] == obj_id
                and obj_id in _stackable_ids(ctx.server)):
            session.worn[wp1] = (obj_id, displaced[1] + count)
        else:
            inv[inv_slot] = held_item(displaced)
    first_extra_into_slot = not primary_occupied
    for wp in extra:
        item = held_item(session.worn[wp])
        session.worn[wp] = None
        if first_extra_into_slot:
            inv[inv_slot] = item
            first_extra_into_slot = False
        else:
            free = inv.first_free()
            inv[free] = item

    logger.info(f"[{session.username}] equip {name} -> wearpos {wp1}"
                + (f" (unequipped {[w for w in extra]})" if extra else ""))
    after_equipment_change(ctx, session)


def handle_worn_click(ctx, session, wearpos, op, *, from_overlay=False, obj=-1, subop=None):
    from api.player_output.ui_api import if_close

    worn = session.worn
    item = worn[wearpos] if 0 <= wearpos < len(worn) else None
    if item is None or obj not in (-1, item[0]):
        inv_send(session, worn, force_full=True)
        return
    bus = ctx.server.bus
    if 2 <= op <= 9:
        _dispatch_item_action(bus, session, worn, wearpos, op, subop, from_overlay=from_overlay)
        return
    if subop is not None:
        return
    if op == BUTTON_OP_EXAMINE:
        _msg(session, ctx.equipment.examine(item[0]))
    elif op == 1:
        if from_overlay:
            if_close(session, bus, from_overlay=True)
        if inventory_blocked(session) or worn[wearpos] is not item:
            inv_send(session, worn, force_full=True)
        elif not bus.publish("worn_op1", item[0], session=session, wearpos=wearpos, obj_id=item[0], op=op):
            unequip(ctx, session, wearpos)


def handle_equip_side_click(ctx, session, sub, op):
    inv = _inv(session)
    before = inv[sub] if 0 <= sub < len(inv) else None
    if before is None or inventory_blocked(session):
        inv_send(session, inv, force_full=True)
        return False
    obj_id = before[0]
    if op == BUTTON_OP_EXAMINE:
        _msg(session, ctx.equipment.examine(obj_id))
        return False
    if op != 1:
        return False
    if ctx.equipment.wearpos(obj_id)[0] is None:
        _msg(session, "You can't equip that.")
        return False
    _dispatch_held_op(ctx, session, sub, before, 2)
    return inv[sub] != before


def unequip(ctx, session, wearpos):
    item = session.worn[wearpos]
    if item is None:
        return
    item = held_item(item)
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
        free = inv.first_free()
        if free is None:
            _msg(session, "You don't have enough free space to do that.")
            return
        inv[free] = item
    session.worn[wearpos] = None
    logger.info(f"[{session.username}] unequip "
                f"{ctx.equipment.name(obj_id)} from wearpos {wearpos}")
    after_equipment_change(ctx, session)


def drop_from_inv(ctx, session, inv_slot):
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

    session.pending_destroy = (slot, obj_id, _inv(session)[slot], confirm)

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
    weapon = session.worn[WEARPOS_RIGHTHAND]
    category = ctx.equipment.combat_tab_category(weapon[0] if weapon else None)
    cat_id = WEAPON_CATEGORY_IDS.get(category, 0)
    cat_text = WEAPON_CATEGORY_TEXT.get(category, category)
    if ctx.varbit_weapon_category is not None:
        session.varps.set_varbit(ctx.varbit_weapon_category, cat_id)
    if ctx.comp_combat_title is not None:
        title = (ctx.equipment.name(weapon[0]) if weapon else "Unarmed")
        _send(session, *interface_output.set_text(*ctx.comp_combat_title, title),
              "IF_SETTEXT(combat title)")
    if ctx.comp_combat_category is not None:
        _send(session, *interface_output.set_text(*ctx.comp_combat_category,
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
    from api.combat.combat_weapon.special_attack_registry import equipped_effects
    scaled_damage_bonus = equipped_effects(ctx.equipment, session).damage_bonus
    if scaled_damage_bonus:
        from api.combat.combat_formulas.pvn_formulas import _player_in_toa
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
        # (see _EQUIP_BONUS_TEXTS comments in content/interfaces/equipment_tab.py):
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
