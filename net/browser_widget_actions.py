from api.config.refs import FRAME_TARGETS, client_scripts, components, interfaces
from api.player_output.ui_api import CS2_CONFIRM_OVERLAY, POPUPOVERLAY
from api.script.script_dsl import modal_open
from engine.events.event_bus import EventBus
from engine.game.inv import BLANK_OBJECT, INV_BANK, INV_INVENTORY, INV_LOOTING_BAG, INV_WORN
from content.interfaces.bank import bank_tabs, bank_worn, bank_reorder, bank_incinerator
from content.interfaces.tournament_supplies.tournament_supplies import WORN_SLOT_COMPS
from api.player_output.interfaces import IfEvent, InterfaceState
from net.interface_codecs import pack_combined, unpack_combined
from net.packet_framing import JagBuf


BANK_PAIR = (interfaces.bankmain, interfaces.bankside)
SHOP_PAIR = (interfaces.shopmain, interfaces.shopside)
PRODUCTION_INTERFACES = {
    interfaces.smithing, interfaces.crafting_gold, interfaces.silver_crafting, interfaces.tanner,
}
BANK_HIGHLIGHT = pack_combined(*components.bankmain_bank_highlight)
BANK_GRIDS = {
    components.bankmain_items: INV_BANK,
    components.bankside_items: INV_INVENTORY,
    components.bankside_wornops: INV_INVENTORY,
    components.bankside_lootingbag_items: INV_LOOTING_BAG,
}
CHAT_MODAL = pack_combined(*components.chatbox_chatmodal)

SAILING_INTERFACES = frozenset(
    value for name, value in vars(interfaces).items()
    if name.startswith(("sailing_", "port_task_")) and type(value) is int
)

ACTION_INTERFACES = SAILING_INTERFACES | {
    interfaces.equipment_side, interfaces.music, interfaces.settings_side, interfaces.all_settings,
    interfaces.poh_options, interfaces.gravestone_retrieval,
    interfaces.prayerbook, interfaces.quickprayer, interfaces.account_summary,
}


OVERLAY_OPS = {
    components.wornitems_equipment: (1,),
    components.wornitems_pricechecker: (1,),
    components.wornitems_deathkeep: (1,),
    components.wornitems_call_follower: (1,),
    components.logout_logout: (1,),
    components.logout_world_switcher: (1,),
    components.orbs_prayerbutton: (1, 2),
    components.orbs_nomap_prayerbutton: (1, 2),
    components.orbs_specbutton: (1, 2),
    components.orbs_nomap_specbutton: (1, 2),
    components.orbs_xp_drops: (1, 2),
    components.orbs_nomap_xp_drops: (1, 2),
    components.orbs_runbutton: (1,),
    components.orbs_nomap_runbutton: (1,),
    components.orbs_worldmap: (2,),
    components.orbs_nomap_worldmap: (2,),
    components.worldmap_close: (1,),
    components.worldmap_esckey: (1,),
    components.worldmap_key_toggle: (1,),
}


class BrowserWidgetActions(InterfaceState):
    def __init__(self):
        super().__init__()
        self.mount_id = 0
        self.last_request = 0
        self.modal = None
        self.prompt_id = 0
        self.prompt = None

    def set_root(self, payload, transfers=()):
        root = JagBuf(payload).g2_alt3()
        if not transfers:
            self.clear()
        else:
            retained = set()
            moved = {}
            for source, dest in transfers:
                if dest >> 16 != root:
                    continue
                for mounts in (self.overlays, self.modals):
                    if source in mounts:
                        moved[source] = dest
                        retained.add(mounts[source])
            # Keep child mounts of transferred panes, never children of a dropped pane.
            children = {**self.overlays, **self.modals}
            while True:
                nested = {uid for uid in children if uid not in moved and uid >> 16 in retained}
                if not nested:
                    break
                moved.update((uid, uid) for uid in nested)
                retained.update(children[uid] for uid in nested)
            for mounts in (self.overlays, self.modals):
                updated = {dest: mounts[src] for src, dest in moved.items() if src in mounts}
                mounts.clear()
                mounts.update(updated)
            for group in self.events.keys() - retained:
                self.clear_events(group)
        self.set_top_level(root)

    def record(self, packet_type, payload, session=None):
        buf = JagBuf(payload)
        if packet_type == "if_open_top":
            self.set_root(payload)
        elif packet_type == "if_open_sub":
            group = buf.g2()
            target = unpack_combined(buf.g4())
            open_interface = self.open_overlay if buf.g1_alt3() == 1 else self.open_modal
            open_interface(group, *target)
            if self.main_open(group):
                self.modal = getattr(session, "open_modal_ifaces", None)
            if group in BANK_PAIR:
                if group == BANK_PAIR[0]:
                    self.mount_id += 1
                return {"mountId": self.mount_id}
        elif packet_type == "run_client_script" and int.from_bytes(payload[-4:], "big") in (
                client_scripts.meslayer_mode7, CS2_CONFIRM_OVERLAY):
            self.prompt_id += 1
            self.prompt = getattr(session, "pending_input", None)
            return {"promptId": self.prompt_id}
        elif packet_type == "if_close_sub":
            self.close_at_target(buf.g4())
        elif packet_type == "if_set_events_v2":
            flags = buf.g4_alt2() & 0xffffffff
            start = buf.g2_alt2()
            group, child = unpack_combined(buf.g4_alt1())
            end = buf.g2_alt1()
            ops = buf.g4_alt1() & 0xffffffff
            if self.is_open(group):
                self.set_events(group, child, -1 if start == 65535 else start,
                                -1 if end == 65535 else end, (ops << 32) | flags)

    def main_open(self, group):
        root = 161 if self.top_level == -1 else self.top_level
        child = FRAME_TARGETS.get(root, {}).get("mainmodal")
        return child is not None and self.modals.get(pack_combined(root, child)) == group

    def owns_main(self, session, group):
        return (self.main_open(group) and self.modal is not None
                and self.modal is getattr(session, "open_modal_ifaces", None)
                and modal_open(session, (group,)))

    def pair_open(self, main_group, side_group):
        root = 161 if self.top_level == -1 else self.top_level
        targets = FRAME_TARGETS.get(root, {})
        if "mainmodal" not in targets or "sidemodal" not in targets:
            return False
        main = pack_combined(root, targets["mainmodal"])
        side = pack_combined(root, targets["sidemodal"])
        return self.modals.get(main) == main_group and self.modals.get(side) == side_group

    def allows_equipment_move(self, uid, source, target):
        side = components.equipment_side_items
        return (uid == pack_combined(*side) and self.pair_open(interfaces.equipment, interfaces.equipment_side)
                and all(self.has_event(*side, slot, IfEvent.DragTarget) for slot in (source, target)))

    def accept_count(self, message, session):
        prompt = self.prompt
        if (type(message.get("promptId")) is not int or message["promptId"] != self.prompt_id
                or prompt is None or prompt is not getattr(session, "pending_input", None)
                or prompt.session is not session or prompt.kind != "count" or not session.logged_in
                or prompt.modal is not getattr(session, "open_modal_ifaces", None)):
            return False
        if prompt.target is not None and (self.overlays.get(pack_combined(*prompt.target)) != POPUPOVERLAY
                                          or message["amount"] not in (0, 1)):
            return False
        if tuple(prompt.modal or ()) == BANK_PAIR and not self.owns_pair(session):
            return False
        self.prompt = None
        return True

    def tutorial_open(self, session):
        # The tutorial deliberately makes both bank panels read-only.
        return (session is not None and self.overlays.get(BANK_HIGHLIGHT) == interfaces.screenhighlight
                and session.ui.overlays.get(BANK_HIGHLIGHT) == interfaces.screenhighlight
                and self.pair_open(*BANK_PAIR) and session.main_modal_read_only
                and self.modal is session.open_modal_ifaces and tuple(self.modal or ()) == BANK_PAIR
                and session.logged_in)

    def owns_pair(self, session):
        return (self.modal is not None and self.modal is getattr(session, "open_modal_ifaces", None)
                and modal_open(session, BANK_PAIR) and self.pair_open(*BANK_PAIR)
                and session.main_modal_inventories.get(INV_BANK) is session.invs.get(INV_BANK)
                and INV_BANK in session.invs)

    def accept_request(self, message, session):
        request = message.get("requestId")
        mount = message.get("mountId")
        if (type(request) is not int or not self.last_request < request < 1 << 53
                or type(mount) is not int or mount != self.mount_id
                or not self.owns_pair(session)):
            return False
        self.last_request = request
        return True

    def granted(self, session, component, slot, bit):
        return self.has_event(*component, slot, bit) and session.ui.has_event(*component, slot, bit)

    def allows_bank_action(self, uid, op, slot, item, bus, session):
        component = unpack_combined(uid)
        group, child = component
        if group not in BANK_PAIR or not (1 <= op <= 32 and -1 <= slot < 65535 and -1 <= item < 65535):
            return False
        if slot == -1:
            if not bus.contains("if_button", uid) or component in (
                    components.bankmain_tabs, components.bankmain_gim_storage,
                    components.bankmain_locks):
                return False
            if group == interfaces.bankmain and child in bank_worn.COMP_WORN_SLOTS:
                worn = session.invs.get(INV_WORN)
                return op in (1, 2, 10) and worn is not None and worn.matches(bank_worn.COMP_WORN_SLOTS[child], item)
            return item == -1 and (op == 1 or component == components.bankmain_quantityx and op == 2
                                   or component == components.bankmain_popup_button_out and op == 3)
        if not self.granted(session, component, slot, IfEvent.Op1 << (op - 1)):
            return False
        if component == components.bankmain_tabs:
            return (bus.contains("if_button", uid) and bank_tabs.TAB_MAIN <= slot <= bank_tabs.TAB_OTHER_LAST
                    and bank_reorder.matches_icon(session, session.invs[INV_BANK], slot - bank_tabs.TAB_MAIN, item))
        if not bus.contains("if_buttonx", uid):
            return False
        if component == components.bankmain_incinerator_confirm:
            slot -= bank_incinerator.INCINERATOR_SUB_OFFSET
            component = components.bankmain_items
        source = session.invs.get(BANK_GRIDS.get(component))
        if source is None:
            return False
        if component == components.bankside_items and item == BLANK_OBJECT:
            return op == 10 and source.matches_drop(slot, item)
        return source.matches(slot, item)

    def allows_drag(self, session, bus, uid, source, item, target_uid, target, other):
        if not (0 <= uid < 1 << 31 and 0 <= target_uid < 1 << 31 and 0 <= source < 65535
                and 0 <= target < 65535 and -1 <= item < 65535 and -1 <= other < 65535
                and (uid != target_uid or source != target)
                and bus.contains("if_drag", EventBus.compose_key(uid, target_uid))):
            return False
        start, end = unpack_combined(uid), unpack_combined(target_uid)
        if not (start[0] in BANK_PAIR and end[0] in BANK_PAIR
                and self.granted(session, start, source, IfEvent.DragTarget)
                and self.granted(session, end, target, IfEvent.DragTarget)):
            return False
        bank = session.invs.get(INV_BANK)
        if bank is None:
            return False
        if start == components.bankmain_tabs:
            if (end != components.bankmain_tabs or source <= bank_tabs.TAB_MAIN or target <= bank_tabs.TAB_MAIN
                    or not bank_reorder.matches_icon(session, bank, source - bank_tabs.TAB_MAIN, item)):
                return False
        else:
            inv = session.invs.get(BANK_GRIDS.get(start))
            if inv is None or not inv.matches(source, item):
                return False
        if end == components.bankmain_tabs:
            return bank_reorder.matches_icon(session, bank, target - bank_tabs.TAB_MAIN, other)
        if start != end:
            return False
        if end == components.bankmain_items and target >= bank.size:
            return (bank_tabs.EXT_TAB_OFFSET_FIRST <= target - bank.size + 1 <= bank_tabs.EXT_TAB_OFFSET_LAST
                    and other in (-1, BLANK_OBJECT))
        return inv.matches_drop(target, other)

    def allows_action(self, uid, op, slot, bus, session):
        if not (0 <= uid < 1 << 31 and 1 <= op <= 10 and -1 <= slot < 65535):
            return False
        group, child = unpack_combined(uid)
        component = group, child
        if group == interfaces.screenhighlight:
            return (self.tutorial_open(session)
                    and op == 1 and bus.contains("if_button", uid)
                    and self.granted(session, component, slot, IfEvent.Op1))
        if (group in SHOP_PAIR and self.pair_open(*SHOP_PAIR) and modal_open(session, SHOP_PAIR)
                and self.modal is session.open_modal_ifaces):
            if slot == -1:
                return op == 1 and bus.contains("if_button", uid)
            return (bus.contains("if_buttonx", uid)
                    and self.granted(session, component, slot, IfEvent.Op1 << (op - 1)))
        if bus.contains("configured_button", uid):
            if not self.owns_main(session, group) or session.main_modal_data is None:
                return False
            if slot == -1:
                if component == components.tournament_supplies_loadout_apply:
                    return op == 1
                return component in WORN_SLOT_COMPS.values() and op == 10
            return self.granted(session, component, slot, IfEvent.Op1 << (op - 1))
        if group in PRODUCTION_INTERFACES or group == interfaces.teleport_other:
            return (slot == -1 and op == 1 and self.owns_main(session, group)
                    and bus.contains("if_button", uid))
        ops = OVERLAY_OPS.get(component)
        if ops:
            return slot == -1 and op in ops and self.contains_overlay(group) and bus.contains("if_button", uid)
        if group in (interfaces.fairyrings, interfaces.fairyrings_log):
            label = group == interfaces.fairyrings_log and (
                child in range(12, 139, 2) or child in range(141, 151)
            )
            return (slot == -1 and (op == 1 or op == 2 and label)
                    and self.pair_open(interfaces.fairyrings, interfaces.fairyrings_log)
                    and bus.contains("if_button", uid))
        if (group, child) == components.equipment_side_items:
            return (self.pair_open(interfaces.equipment, interfaces.equipment_side) and op in (1, 10) and slot >= 0
                    and self.has_event(group, child, slot, IfEvent.Op1 << (op - 1))
                    and bus.contains("if_buttonx", uid))
        if (group, child) in (components.worldswitcher_close, components.worldswitcher_logout):
            side = pack_combined(*components.toplevel_osrs_stretch_sidemodal)
            return slot == -1 and op == 1 and self.modals.get(side) == group and bus.contains("if_button", uid)
        if (group, child) in (components.xpdrops_setup_cancel, components.xpdrops_setup_save):
            return slot == -1 and op == 1 and self.contains_modal(group) and bus.contains("if_button", uid)
        if group in (interfaces.music, interfaces.settings_side, interfaces.prayerbook, interfaces.quickprayer,
                     interfaces.side_journal, interfaces.account_summary):
            if op != 1 or not self.contains_overlay(group) or not bus.contains("if_button", uid):
                return False
            if (group, child) in (components.settings_side_display_dynamic_setting_1_buttons,
                                  components.settings_side_display_dynamic_setting_2):
                return False
            if (group, child) in (components.music_jukebox, components.prayerbook_filtermenu, components.quickprayer_buttons,
                                  components.account_summary_sidepanel_summary_click_layer,
                                  components.settings_side_attack_priority_player_buttons,
                                  components.settings_side_attack_priority_npc_buttons,
                                  components.settings_side_brightness_bobble_container,
                                  components.settings_side_master_bobble_container,
                                  components.settings_side_music_bobble_container,
                                  components.settings_side_sound_bobble_container,
                                  components.settings_side_areasounds_bobble_container):
                return slot >= 0 and self.has_event(group, child, slot, IfEvent.Op1)
            return slot == -1
        if group == interfaces.magic_spellbook or (group, child) == components.combat_interface_switch_button:
            if slot != -1 or not self.contains_overlay(group) or not bus.contains("if_button", uid):
                return False
            if bus.contains("spellbook_destination", uid):
                return bus.publish_claimable("spellbook_destination", uid, session=session, op=op)
            return op == 1
        if group not in ACTION_INTERFACES or not self.is_open(group):
            return False
        mask = self.events.get(group, {}).get((uid, slot))
        if not bus.contains("if_button", uid) and not (mask is not None and bus.contains("if_buttonx", uid)):
            return False
        if mask is None and (group, child) in (
            components.sailing_sidepanel_switch_button,
            components.sailing_sidepanel_facilities_content_clicklayer,
        ):
            return False
        if mask is None and (group, child) == components.settings_close:
            return slot == -1 and op in (1, 2)
        if mask is None:
            return slot == -1 and op == 1
        return bool(mask & (IfEvent.Op1 << (op - 1)))

    def allows_trigger(self, uid, slot, bus):
        if not (0 <= uid < 1 << 31 and -1 <= slot < 65535):
            return False
        group, child = unpack_combined(uid)
        mounted = (group == interfaces.settings_side and self.contains_overlay(group)
                   or group == interfaces.all_settings and self.contains_modal(group))
        return (mounted and self.has_event(group, child, slot, IfEvent.IfScriptTrigger)
                and bus.contains("if_script_trigger", uid))

    def allows_resume(self, uid, slot, bus, session=None):
        if not (0 <= uid < 1 << 31 and -1 <= slot < 65535):
            return False
        group, child = unpack_combined(uid)
        if not bus.contains("pause_button", group):
            return False
        # Tele Other uses the same two static buttons for IF_BUTTON and resume.
        if group == interfaces.teleport_other:
            return slot == -1 and self.allows_action(uid, 1, slot, bus, session)
        if not self.has_event(group, child, slot, IfEvent.PauseButton):
            return False
        if session is None:
            return self.modals.get(CHAT_MODAL) == group or (group in SAILING_INTERFACES and self.is_open(group))
        if self.modals.get(CHAT_MODAL) == group:
            return (session.ui.modals.get(CHAT_MODAL) == group
                    and session.ui.has_event(group, child, slot, IfEvent.PauseButton))
        if group == interfaces.screenhighlight:
            return self.tutorial_open(session) and session.ui.has_event(group, child, slot, IfEvent.PauseButton)
        if self.main_open(group):
            return self.owns_main(session, group) and session.ui.has_event(group, child, slot, IfEvent.PauseButton)
        return group in SAILING_INTERFACES and self.is_open(group)

    def is_open(self, group):
        return self.contains_overlay(group) or self.contains_modal(group)
