"""
api/skills/skill_registry.py — registration hub for every skill table,
and the single owner of skill op-verb routing on the event bus.

Mirrors api/bosses/runtime/encounter_registry.py: duplicate registration
is a STARTUP ERROR, never last-writer-wins. Two skills claiming one loc
id is a content bug, and silently resolving it produces the worst kind
of report ("mining sometimes gives logs").

Attached to server.skill_registry in game_server.__init__, BEFORE
script startup, alongside packet_registry and persistence_registry.


WHY THE REGISTRY OWNS BUS REGISTRATION
──────────────────────────────────────
EventBus.subscribe raises ValueError on a duplicate (event_type, key).
Skill op verbs are NOT unique to one skill in rev-239:

    Search  2059 locs   Thieving chests, quests, general content
    Take     459 locs   Farming compost, general
    Pick     147 locs   Farming herbs, Cooking ingredients
    Cut       13 locs   Woodcutting (redwood) AND Farming/Hunter
                        (vines, sulliuscep, cactus)

If each plugin registered its own verbs, the second skill to want "Cut"
would crash the server at boot. So plugins call bind_verb() and the
registry installs exactly ONE bus handler per (kind, op, verb), routing
by type id across every registered table. The per-type-id collision
check in register_table still guarantees two skills cannot own the same
loc, so sharing a verb stays safe.


THE UNRESOLVED WORKLIST
───────────────────────
Skills register generically on op text and dispatch through the table.
A clicked type id with no table entry is recorded here rather than
silently doing nothing, so `::skillgaps` can tell you which of the 235
mining locs you have not filled in yet.
"""

__all__ = ["RegisteredTable", "SkillRegistry"]

import logging
from dataclasses import dataclass, field

logger = logging.getLogger("rsprox.skills")

KINDS = ("loc", "npc", "produce", "use")


@dataclass(frozen=True)
class RegisteredTable:
    stat_id: int
    kind: str
    nodes: dict = field(default_factory=dict)   # {type_id: node}
    source: str = "?"


class SkillRegistry:
    def __init__(self):
        self._tables = {}       # {(stat_id, kind): RegisteredTable}
        self._by_type = {}      # {(kind, type_id): (stat_id, node, plugin)}
        self._inert = {}        # {(kind, type_id): plugin}
        self._verbs = {}        # {(kind, op, verb): [plugin, ...]}
        self._unresolved = {}   # {(kind, type_id, verb): count}

    # ── table registration (startup) ────────────────────────────

    def register_table(self, stat_id, kind, nodes, source, plugin=None):
        """nodes: {resolved_type_id: node}. Ids must already be resolved
        from sym names — resolution happens once, at registration, never
        in the click path (same discipline as boss_combat.register)."""
        if kind not in KINDS:
            raise ValueError(f"{source}: unknown table kind {kind!r} "
                             f"(expected one of {KINDS})")
        key = (stat_id, kind)
        prior = self._tables.get(key)
        if prior is not None:
            raise ValueError(
                f"stat {stat_id} kind {kind!r} already registered by "
                f"{prior.source} — duplicate from {source}")

        for type_id, node in nodes.items():
            owner = self._by_type.get((kind, type_id))
            if owner is not None:
                raise ValueError(
                    f"{source}: {kind} {type_id} already claimed by "
                    f"stat {owner[0]} — two skills cannot own one type")
            self._by_type[(kind, type_id)] = (stat_id, node, plugin)

        self._tables[key] = RegisteredTable(
            stat_id=stat_id, kind=kind, nodes=dict(nodes), source=source)
        logger.debug(f"  skill table: stat {stat_id} {kind} "
                     f"({len(nodes)} nodes) from {source}")

    def register_inert(self, kind, type_ids, plugin=None):
        """Type ids that are RECOGNISED but do nothing — depleted nodes.

        Critical for Mining: rocks1/rocks2/rocks3 (11391-11393) are the
        depleted rocks and they STILL carry op1=Mine in the cache,
        because the real game answers "there is currently no ore
        available in this rock" from the SERVER rather than hiding the
        option. Without this set they would pour into the unresolved
        worklist forever and the player would get silence.
        """
        for type_id in type_ids:
            self._inert.setdefault((kind, type_id), plugin)

    # ── op-verb binding (startup) ───────────────────────────────

    def bind_verb(self, bus, kind, op, verb, plugin):
        """Claim `verb` on `op` for `plugin`.

        The FIRST claimant causes the single bus handler to be
        installed; later claimants simply join the routing table. The
        first claimant also owns the fallback for type ids no skill has
        in its table (the "nothing here" message + worklist entry).
        """
        from api.script.script_dsl import (on_op_loc_generic,
                                           on_op_npc_generic)

        key = (kind, op, verb.lower())
        claimants = self._verbs.setdefault(key, [])
        claimants.append(plugin)
        if len(claimants) > 1:
            logger.debug(f"  verb {verb!r} op{op} {kind}: joined by "
                         f"{type(plugin).__name__} "
                         f"({len(claimants)} claimants)")
            return

        router = self._make_router(kind, key, verb)
        if kind == "loc":
            on_op_loc_generic(bus, op, verb, router)
        elif kind == "npc":
            on_op_npc_generic(bus, op, verb, router)
        else:
            raise ValueError(f"bind_verb: kind {kind!r} has no generic "
                             f"op-text registration")
        logger.debug(f"  verb {verb!r} op{op} {kind}: bound by "
                     f"{type(plugin).__name__}")

    def _make_router(self, kind, key, verb):
        """One handler per (kind, op, verb); dispatches by type id."""
        def _route(session=None, **kw):
            info = kw.get("info") or {}
            npc = kw.get("npc")
            if kind == "npc" and npc is not None:
                type_id = getattr(npc, "type_id", None)
            else:
                type_id = info.get("id")

            entry = self._by_type.get((kind, type_id))
            if entry is not None and entry[2] is not None:
                entry[2].dispatch(session=session, type_id=type_id,
                                  node=entry[1], **kw)
                return
            # No table entry — first claimant owns the fallback.
            owner = self._verbs[key][0]
            owner.dispatch_unknown(session=session, type_id=type_id,
                                   verb=verb, kind=kind, **kw)
        return _route

    # ── lookup (click path — keep it O(1)) ──────────────────────

    def node(self, kind, type_id):
        entry = self._by_type.get((kind, type_id))
        return entry[1] if entry is not None else None

    def is_inert(self, kind, type_id):
        return (kind, type_id) in self._inert

    def table(self, stat_id, kind):
        return self._tables.get((stat_id, kind))

    def tables(self):
        return dict(self._tables)

    def verbs(self):
        return {k: list(v) for k, v in self._verbs.items()}

    # ── the build-out worklist ──────────────────────────────────

    def note_unresolved(self, kind, type_id, verb):
        """A player clicked something carrying a skill verb that has no
        table entry. Counted, not logged per click — a player spamming
        a rock should not flood the log."""
        if (kind, type_id) in self._inert:
            return
        if self._by_type.get((kind, type_id)) is not None:
            return
        k = (kind, type_id, verb)
        self._unresolved[k] = self._unresolved.get(k, 0) + 1

    def unresolved(self):
        """[(kind, type_id, verb, clicks), ...] most-clicked first.
        Drained by ::skillgaps."""
        return sorted(
            ((k, t, v, c) for (k, t, v), c in self._unresolved.items()),
            key=lambda r: -r[3])

    def clear_unresolved(self):
        self._unresolved.clear()

    # ── startup summary ─────────────────────────────────────────

    def summary(self):
        total = sum(len(t.nodes) for t in self._tables.values())
        return (f"{len(self._tables)} skill table(s), {total} node(s), "
                f"{len(self._inert)} inert type(s), "
                f"{len(self._verbs)} verb binding(s)")
