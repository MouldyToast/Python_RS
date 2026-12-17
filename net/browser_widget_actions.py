"""Track widget mounts and operation masks from the native output stream."""

from api.config.refs import components, interfaces
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import IfEvent, InterfaceState
from net.interface_codecs import pack_combined, unpack_combined
from net.packet_framing import JagBuf


SAILING_INTERFACES = frozenset(
    value for name, value in vars(interfaces).items()
    if name.startswith(("sailing_", "port_task_")) and type(value) is int
)

ACTION_INTERFACES = SAILING_INTERFACES | {interfaces.all_settings}


class BrowserWidgetActions(InterfaceState):
    def record(self, packet_type, payload):
        buf = JagBuf(payload)
        if packet_type == "if_open_top":
            self.overlays.clear()
            self.modals.clear()
            self.events.clear()
            self.set_top_level(buf.g2_alt3())
        elif packet_type == "if_open_sub":
            group = buf.g2()
            target = unpack_combined(buf.g4())
            open_interface = self.open_overlay if buf.g1_alt3() == 1 else self.open_modal
            open_interface(group, *target)
        elif packet_type == "if_close_sub":
            self._close_at_target(buf.g4())
        elif packet_type == "if_set_events_v2":
            flags = buf.g4_alt2() & 0xffffffff
            start = buf.g2_alt2()
            group, child = unpack_combined(buf.g4_alt1())
            end = buf.g2_alt1()
            ops = buf.g4_alt1() & 0xffffffff
            if group in ACTION_INTERFACES or (group, child) == components.chatmenu_options:
                self.set_events(group, child, -1 if start == 65535 else start,
                                -1 if end == 65535 else end, (ops << 32) | flags)

    def allows_action(self, uid, op, slot, bus):
        if not (0 <= uid < 1 << 31 and 1 <= op <= 10 and -1 <= slot < 65535):
            return False
        group, child = unpack_combined(uid)
        if (group, child) in (
            (593, 48), components.magic_spellbook_charge,
            components.magic_spellbook_cure_me, components.magic_spellbook_cure_group,
            components.magic_spellbook_dream, components.magic_spellbook_magic_imbue,
            components.magic_spellbook_vengeance, components.magic_spellbook_heal_group,
            components.magic_spellbook_mark_of_darkness, components.magic_spellbook_ward_of_arceuus,
            components.magic_spellbook_lesser_corruption, components.magic_spellbook_greater_corruption,
            components.magic_spellbook_demonic_offering, components.magic_spellbook_sinister_offering,
            components.magic_spellbook_degrime, components.magic_spellbook_shadow_veil,
            components.magic_spellbook_vile_vigour, components.magic_spellbook_death_charge,
        ):
            return self.contains_overlay(group) and op == 1 and slot == -1 and bus.contains("if_button", uid)
        if (group, child) == components.settings_side_settings_open:
            return self.is_open(group) and slot == -1 and op == 1 and bus.contains("if_button", uid)
        if group not in ACTION_INTERFACES or not self.is_open(group) or not bus.contains("if_button", uid):
            return False
        mask = self.events.get(group, {}).get((uid, slot))
        if mask is None and (group, child) == components.settings_close:
            return slot == -1 and op in (1, 2)
        # Static cache controls can transmit their primary action without a range packet.
        return bool(mask & (IfEvent.Op1 << (op - 1))) if mask is not None else slot == -1 and op == 1

    def allows_resume(self, uid, slot):
        if not (0 <= uid < 1 << 31 and -1 <= slot < 65535):
            return False
        group, child = unpack_combined(uid)
        if not self.has_event(group, child, slot, IfEvent.PauseButton):
            return False
        if (group, child) == components.chatmenu_options:
            return self.modals.get(pack_combined(*components.chatbox_chatmodal)) == group
        return group in SAILING_INTERFACES and self.is_open(group) and group in PAUSEBUTTON_HANDLERS

    def is_open(self, group):
        return self.contains_overlay(group) or self.contains_modal(group)
