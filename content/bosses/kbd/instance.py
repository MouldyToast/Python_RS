from api.instances.instance_script import InstanceScript

LOC_KBD_ENTER = 1816


class KbdInstanceScript(InstanceScript):
    key = "kbd"

    def configure(self, bus, server):
        bus.subscribe_if_absent("loc_op2", LOC_KBD_ENTER, self._peek)
        bus.subscribe_if_absent("loc_op5", LOC_KBD_ENTER, self.default_instance_entry)

    def _peek(self, session, info, **_):
        self.peek_public_room(session)
