from api.config.refs import components, interfaces
from api.player_output.interfaces import IfEvent, InterfaceState
from net.interface_codecs import pack_combined, unpack_combined
from net.packet_framing import JagBuf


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

    def record(self, packet_type, payload):
        buf = JagBuf(payload)
        if packet_type == "if_open_top":
            self.set_root(payload)
        elif packet_type == "if_open_sub":
            group = buf.g2()
            target = unpack_combined(buf.g4())
            open_interface = self.open_overlay if buf.g1_alt3() == 1 else self.open_modal
            open_interface(group, *target)
        elif packet_type == "if_close_sub":
            self.close_at_target(buf.g4())
        elif packet_type == "if_set_events_v2":
            flags = buf.g4_alt2() & 0xffffffff
            start = buf.g2_alt2()
            group, child = unpack_combined(buf.g4_alt1())
            end = buf.g2_alt1()
            ops = buf.g4_alt1() & 0xffffffff
            if group in ACTION_INTERFACES or self.modals.get(CHAT_MODAL) == group:
                self.set_events(group, child, -1 if start == 65535 else start,
                                -1 if end == 65535 else end, (ops << 32) | flags)

    def pair_open(self, main_group, side_group):
        main = pack_combined(*components.toplevel_osrs_stretch_mainmodal)
        side = pack_combined(*components.toplevel_osrs_stretch_sidemodal)
        return self.modals.get(main) == main_group and self.modals.get(side) == side_group

    def allows_equipment_move(self, uid, source, target):
        side = components.equipment_side_items
        return (uid == pack_combined(*side) and self.pair_open(interfaces.equipment, interfaces.equipment_side)
                and all(self.has_event(*side, slot, IfEvent.DragTarget) for slot in (source, target)))

    def allows_action(self, uid, op, slot, bus, session):
        if not (0 <= uid < 1 << 31 and 1 <= op <= 10 and -1 <= slot < 65535):
            return False
        group, child = unpack_combined(uid)
        ops = OVERLAY_OPS.get((group, child))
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

    def allows_resume(self, uid, slot, bus):
        if not (0 <= uid < 1 << 31 and -1 <= slot < 65535):
            return False
        group, child = unpack_combined(uid)
        if not self.has_event(group, child, slot, IfEvent.PauseButton) or not bus.contains("pause_button", group):
            return False
        return self.modals.get(CHAT_MODAL) == group or (group in SAILING_INTERFACES and self.is_open(group))

    def is_open(self, group):
        return self.contains_overlay(group) or self.contains_modal(group)
