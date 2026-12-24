"""
api/skills/skill_plugin.py — base class for all skill content.

This is the piece that makes "add a skill" a two-file operation.
PluginScan walks api/, content/ and their
sub-packages and instantiates every PluginScript subclass DEFINED in the
module it finds (imported base classes are explicitly skipped), so a
subclass dropped in content/skills/<name>/ registers itself with no
wiring anywhere.

Subclasses declare DATA. The drivers (gathering_loc, gathering_npc,
production, instant_use) supply the behaviour.

    class MiningPlugin(GatheringLocPlugin):
        STAT    = STAT_MINING
        OP_TEXT = ("Mine",)
        TOOLS   = PICKAXES
        NODES   = ROCKS

Startup errors propagate so the world cannot serve a partially loaded skill.
"""

__all__ = ["SkillPlugin", "action_due"]

import logging
import random

from abc import abstractmethod
from collections.abc import Callable
from api.parsers.sym_resolve import resolve_sym
from engine.events.event_bus import PluginScript
from engine.interact.interaction_state import InteractionDelay, InteractionState

logger = logging.getLogger("rsprox.skills")


def action_due(session, interaction: InteractionState, tick: int,
               start: Callable[[], int | None], *, target=None) -> bool:
    """Run start once for a delay in ticks, or stop if it refuses the action.

    A fresh click must wait out the shared clock before starting its own cycle.
    Consume the due pass before gameplay can request another cycle.
    """
    if interaction is None or session.interaction is not interaction:
        return False

    combat = session.combat
    delay = interaction.skill_delay
    if delay is None:
        delay = interaction.skill_delay = InteractionDelay(target)
    elif delay.target is not target:
        return False

    # Extending the combat clock postpones payment. Clearing it cannot pay early.
    due = max(combat.action_delay, delay.due_tick or 0)
    if delay.due_tick is not None and tick == due:
        interaction.skill_delay = None
        return True

    # Start a fresh cycle once free, including after a missed deadline.
    if tick >= due:
        ticks = start()
        if ticks is None or session.interaction is not interaction:
            interaction.skill_delay = None
            return False
        delay.due_tick = combat.action_delay = tick + ticks
    interaction.keep_alive()
    return False


class SkillPlugin(PluginScript):
    # ── subclass contract ───────────────────────────────────────
    @property
    @abstractmethod
    def STAT(self):
        """Concrete plugins declare STAT as a class attribute."""

    TABLE_KIND = None       # required: 'loc' | 'npc' | 'produce' | 'use'
    NODES = ()              # required: the data table
    INERT = ()              # optional: extra recognised-but-no-op syms

    def __init__(self):
        self.server = None
        self.rng = random.Random()
        self.registry = None
        self._nodes = {}    # {resolved_type_id: resolved node}

    # ── startup ─────────────────────────────────────────────────

    def startup(self, bus, server):
        name = type(self).__name__
        if self.STAT is None or self.TABLE_KIND is None:
            raise ValueError(f"{name}: STAT / TABLE_KIND not set")

        self.server = server
        self.registry = getattr(server, "skill_registry", None)
        if self.registry is None:
            logger.warning(f"{name}: server.skill_registry missing — "
                           f"skill disabled")
            return

        # Resolve sym names -> ids ONCE, here. Never in the click path.
        self._nodes = self._resolve_nodes(server)

        self.registry.register_table(
            self.STAT, self.TABLE_KIND, self._nodes,
            source=type(self).__module__, plugin=self)
        if self.INERT:
            self.registry.register_inert(
                self.TABLE_KIND,
                [resolve_sym(self.TABLE_KIND, s)
                 for s in self.INERT],
                plugin=self)

        self._register_hooks(bus, server)
        self._register_bonuses(server)

        logger.info("%s: %d node(s)", name, len(self._nodes))

    def _resolve_nodes(self, server):
        """Return {resolved_type_id: resolved node}. Driver-specific."""
        raise NotImplementedError(
            f"{type(self).__name__}: no driver — subclass one of the "
            f"api.skills drivers, not SkillPlugin directly")

    def _register_hooks(self, bus, server):
        """Bus registration, via registry.bind_verb. Driver-specific."""
        raise NotImplementedError

    def _register_bonuses(self, server):
        """Optional: outfit XP bonuses and invisible level boosts.

            current_world().xp_modifiers.register_outfit(self.STAT, {...})
            current_world().invisible_levels.register(self.STAT, fn)

        Default is no bonuses.
        """
        return

    # ── routing entry points (called by SkillRegistry) ──────────

    def dispatch(self, session=None, type_id=None, node=None, **kw):
        """A click landed on a type id THIS plugin owns."""
        raise NotImplementedError

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **kw):
        """A click landed on a type id no skill has in its table.

        Only the FIRST plugin to claim a given (kind, op, verb) receives
        these. Default: record it for ::skillgaps and say nothing, so an
        unmapped node is discoverable without being noisy.
        """
        if self.registry is not None:
            self.registry.note_unresolved(kind, type_id, verb)
