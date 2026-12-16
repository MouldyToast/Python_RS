"""
api/skills/skill_plugin.py — base class for all skill content.

This is the piece that makes "add a skill" a two-file operation.
PluginClasspathScan walks api/, content/ and their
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

__all__ = ["SkillPlugin"]

import logging
import random

from abc import abstractmethod
from engine.plugin.scripts.plugin_script import PluginScript

logger = logging.getLogger("rsprox.skills")


class SkillPlugin(PluginScript):
    # ── subclass contract ───────────────────────────────────────
    @property
    @abstractmethod
    def STAT(self):
        """Concrete plugins declare STAT as a class attribute."""

    TABLE_KIND = None       # required: 'loc' | 'npc' | 'produce' | 'use'
    NODES = ()              # required: the data table
    TOOLS = ()              # optional: tool table (gathering skills)
    INERT = ()              # optional: extra recognised-but-no-op syms

    def __init__(self):
        self.server = None
        self.rng = random.Random()
        self.registry = None
        self._nodes = {}    # {resolved_type_id: resolved node}
        self._tools = []    # [(obj_id, level, anim), ...] best first

    # ── startup ─────────────────────────────────────────────────

    def startup(self, context, server):
        bus = context.event_bus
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
        self._tools = self._resolve_tools(server)

        self.registry.register_table(
            self.STAT, self.TABLE_KIND, self._nodes,
            source=type(self).__module__, plugin=self)
        if self.INERT:
            self.registry.register_inert(
                self.TABLE_KIND,
                [self.resolve(server, s, self.TABLE_KIND)
                 for s in self.INERT],
                plugin=self)

        self._register_hooks(bus, server)
        self._register_bonuses(server)

        logger.info(f"{name}: {len(self._nodes)} node(s), "
                    f"{len(self._tools)} tool(s)")

    # ── hooks for drivers / subclasses ──────────────────────────

    def _resolve_nodes(self, server):
        """Return {resolved_type_id: resolved node}. Driver-specific."""
        raise NotImplementedError(
            f"{type(self).__name__}: no driver — subclass one of the "
            f"api.skills drivers, not SkillPlugin directly")

    def _resolve_tools(self, server):
        """Return the resolved tool list. Skills without tools (most
        production skills) inherit this no-op."""
        return []

    def _register_hooks(self, bus, server):
        """Bus registration, via registry.bind_verb. Driver-specific."""
        raise NotImplementedError

    def _register_bonuses(self, server):
        """Optional: outfit XP bonuses and invisible level boosts.

            server.xp_modifiers.register_outfit(self.STAT, {...})
            server.invisible_levels.register(self.STAT, fn)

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

    # ── shared helpers ──────────────────────────────────────────

    @staticmethod
    def resolve(server, sym, kind):
        """sym name (or already-numeric id) -> numeric id.

        Uses script_dsl's resolver, which is the codebase's existing
        sym machinery and raises KeyError on an unknown name. NOTE:
        entity_defs only builds objs_by_sym — there is no locs_by_sym or
        npcs_by_sym — so do not try to resolve locs through entity_defs.

        A startup failure naming the sym beats a silently wrong product
        item, and the table validator relies on this raising rather than
        returning None.
        """
        if isinstance(sym, int):
            return sym
        from api.script.script_dsl import resolve_sym
        return resolve_sym(kind, sym)
