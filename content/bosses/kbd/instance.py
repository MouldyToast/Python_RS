"""
content/bosses/kbd/instance.py — KBD lair via the instance system.

Replaces the Wave-0 direct-telejump stub.  Mirrors OpenRune
KingBlackDragonInstance.kt:

  loc 1816 (dragonkinginlever)  op1 Pull → enter the server-owned
      public KBD lair instance (created on first pull; persists and
      resets rather than being destroyed — design decision #2).
  loc 1817 (dragonkingoutlever) op1 Pull → leave → real-world exit
      (3067, 10253).

OpenRune's op5 (Private-instance dialog menu) and op2 (Peek) on the
entry lever are wired where the client offers those ops; the private
dialog itself is Wave 5 (needs the chatbox choice-dialog system), so
op5 currently runs the dialog-free create-or-rejoin flow.

The KBD (npc 239) spawns inside the copy at the translated
(2271, 4694) — settings row npc_spawns — and fights through the
existing encounter system untouched: the combat spec doesn't know
about instances (design decision #1).

Enter/exit loc subscriptions come from the settings row via the
InstanceScript base; loads before content.generic (alphabetical:
bosses < generic) so subscribe_if_absent claims the slots before
paired_transitions sees them.
"""
import logging

from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, DEFAULT_INSTANCE_GRACE_TICKS

logger = logging.getLogger("rsprox.content.bosses.kbd")

LOC_KBD_ENTER = 1816   # dragonkinginlever
LOC_KBD_EXIT = 1817    # dragonkingoutlever

# Destination coords (verified against OpenRune region 9033 / live cache)
KBD_LAIR_X, KBD_LAIR_Z, KBD_LAIR_LEVEL = 2271, 4680, 0
KBD_EXIT_X, KBD_EXIT_Z, KBD_EXIT_LEVEL = 3067, 10253, 0

class KbdInstanceScript(InstanceScript):
    key = "kbd"

    @staticmethod
    def build_spec():
        return InstanceSettings(
            key="kbd",
            region_ids=[9033],          # mapsquare (35, 73)
            src_level=0,
            enter_coord=(KBD_LAIR_X, KBD_LAIR_Z),
            exit_coord=(KBD_EXIT_X, KBD_EXIT_Z, KBD_EXIT_LEVEL),
            fee=50000,
            max_players=5,
            grace_ticks=DEFAULT_INSTANCE_GRACE_TICKS,
            boss_npcs=[239],
            respawn_npcs=True,          # lair behavior: the KBD comes back
            boss_name="King Black Dragon",
            recommended_combat=(80, 90),
            team_size=1,
            description="King of the dragons.",
            npc_spawns=[(239, 2271, 4694)],
            enter_objects=(LOC_KBD_ENTER,),      # dragonkinginlever
            exit_objects=(LOC_KBD_EXIT,),       # dragonkingoutlever
        )

    def configure(self, bus):
        # op2 Peek / op5 Private on the entry lever, where offered.
        bus.subscribe_if_absent("loc_op2", LOC_KBD_ENTER, self._peek)
        bus.subscribe_if_absent("loc_op5", LOC_KBD_ENTER, self._private)

    # op1 default → enter_public_room (base class) — OpenRune
    # onEnterObject { enterPublicRoom(INSTANCE) }.
    # exit op1 default → default_leave_flow.

    def _peek(self, session, info, **_):
        self.peek_public_room(session)

    def _private(self, session, info, **_):
        # Wave 5: defaultInstanceEntry dialog menu. Until then:
        # rejoin-or-create private, no dialog.
        self.default_instance_entry(session)