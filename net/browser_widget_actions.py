"""Track widget mounts and operation masks from the native output stream."""

from api.config.refs import components, interfaces
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.player_output.interfaces import IfEvent
from api.net.rsprot.player.interface_events import InterfaceEvents
from engine.game.ui.user_interface_map import UserInterfaceMap
from net.interface_codecs import pack_combined, unpack_combined
from net.packet_framing import JagBuf


SAILING_INTERFACES = frozenset(
    value for name, value in vars(interfaces).items()
    if name.startswith(("sailing_", "port_task_")) and type(value) is int
)

CHAT_MODAL = pack_combined(*components.chatbox_chatmodal)
ACTION_INTERFACES = SAILING_INTERFACES | {interfaces.all_settings}


class BrowserWidgetActions(UserInterfaceMap):
    def __init__(self, dumps=None):
        super().__init__()
        self.dumps = dumps

    def record(self, packet_type, payload):
        buf = JagBuf(payload)
        if packet_type == "if_open_top":
            self.clear()
            self.top_level = buf.g2_alt3()
        elif packet_type == "if_open_sub":
            group, target = buf.g2(), buf.g4() & 0xffffffff
            self._unmount(target)
            self.mount(target, group, overlay=buf.g1_alt3() == 1)
        elif packet_type == "if_close_sub":
            self._unmount(buf.g4() & 0xffffffff)
        elif packet_type == "if_set_events_v2":
            flags = buf.g4_alt2() & 0xffffffff
            start = buf.g2_alt2()
            group, child = unpack_combined(buf.g4_alt1())
            end = buf.g2_alt1()
            ops = buf.g4_alt1() & 0xffffffff
            if group in ACTION_INTERFACES or self.modals.get(CHAT_MODAL) == group:
                self.events.add(group, child, -1 if start == 65535 else start,
                                -1 if end == 65535 else end, (ops << 32) | flags)

    def _unmount(self, target):
        group = self.remove(target)
        if group is not None:
            for key in tuple(self.overlays):
                if key >> 16 == group:
                    self._unmount(key)

    def allows_action(self, uid, op, slot, bus):
        if not (0 <= uid < 1 << 31 and 1 <= op <= 10 and -1 <= slot < 65535):
            return False
        group, child = unpack_combined(uid)
        if (group, child) == (593, 48):
            return self.contains_overlay(group) and op == 1 and slot == -1 and bus.keyed.contains("if_button", uid)
        if (group, child) == components.settings_side_settings_open:
            return self.is_open(group) and slot == -1 and op == 1 and bus.keyed.contains("if_button", uid)
        if group not in ACTION_INTERFACES or not self.is_open(group) or not bus.keyed.contains("if_button", uid):
            return False
        event = self.events.get(group, child, slot)
        mask = event.events if event is not None else None
        if mask is None and (group, child) == components.settings_close:
            return slot == -1 and op in (1, 2)
        # Static cache controls can transmit their primary action without a range packet.
        return bool(mask & (IfEvent.Op1 << (op - 1))) if mask is not None else slot == -1 and op == 1

    def allows_resume(self, uid, slot):
        if not (0 <= uid < 1 << 31 and -1 <= slot < 65535):
            return False
        group, child = unpack_combined(uid)
        component = self.dumps.components.get((group, child)) if self.dumps is not None else None
        if not InterfaceEvents.is_enabled(self, group, child, slot, IfEvent.PauseButton,
                                          component=component):
            return False
        if self.modals.get(CHAT_MODAL) == group:
            return True
        return group in SAILING_INTERFACES and self.is_open(group) and group in PAUSEBUTTON_HANDLERS

    def is_open(self, group):
        return self.contains_overlay(group) or self.contains_modal(group)
