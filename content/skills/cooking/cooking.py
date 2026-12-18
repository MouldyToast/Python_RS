__all__ = ["CookingPlugin"]

import logging
from dataclasses import dataclass

from api.inv_plugin.inventory_api import inv_exchange
from api.player_output.dialogs import SkillOption, skill_menu
from api.player_output.ui_api import mes
from api.skills.skill_plugin import SkillPlugin
from api.skills import production_task
from api.skills.skill_xp import invisible_levels, stat_advance
from api.skills.success_rate import stat_random
from api.stats.stats import STAT_COOKING
from content.skills.cooking.cooking_defs import (ANIM_FIRE, ANIM_RANGE,
                                                CAPE_SYMS, FOODS,
                                                GAUNTLETS_SYM,
                                                KARAMBWAN_CHOICE_LEVEL,
                                                KARAMBWAN_POISON,
                                                SINEW_SYM, SURFACES)
from engine.game.inv import _get_inv, inv_count, inv_has

logger = logging.getLogger("rsprox.skills")

MODE_COOK = 6                   # enum_1809 op text "Cook"; quantity
                                # row on (enum_5178 default true),
                                # free X on (enum_1810 default true)

COOK_CYCLE = 4


@dataclass(frozen=True)
class _Food:
    """A CookFood with every sym turned into an id. Built once at
    registration; the click path only ever reads this."""
    food: object
    raw_id: int
    cooked_id: int
    burnt_id: int
    byproduct_id: int   # None for all but cake
    name: str           # cooked obj name, e.g. "Lobster"


class CookingPlugin(SkillPlugin):
    STAT = STAT_COOKING
    TABLE_KIND = "use"          # foods, keyed by raw obj id
    NODES = FOODS

    LEVEL_MSG = "You need a Cooking level of {level} to cook {name}."
    RANGE_ONLY_MSG = "You can only cook that on a range."
    NOTHING_MSG = "You have nothing to cook on this {surface}."
    FULL_MSG = "You don't have enough inventory space."
    SUCCESS_MSG = "You successfully cook the {name}."
    BURN_MSG = "You accidentally burn the {name}."
    UNKNOWN_MSG = "You can't cook on that."

    def __init__(self):
        super().__init__()
        self._surfaces = {}         # {loc_id: CookSurface}
        self._cape_ids = frozenset()
        self._gauntlets_id = None
        self._sinew_variants = {}   # {raw_id: _Food(cooked=sinew)}
        self._poison_karambwan = None   # _Food for the rushed cook

    # ── registration ────────────────────────────────────────────

    def _resolve_nodes(self, server):
        """Food table plus surfaces and equipment.

        Everything resolves HERE, once, loudly — a missing sym is a
        startup error naming it, never a silent wrong item at click
        time (same discipline as the gathering drivers)."""
        nodes = {}
        for food in self.NODES:
            raw_id = self.resolve(server, food.raw, "obj")
            if raw_id in nodes:
                raise ValueError(
                    f"{type(self).__name__}: duplicate raw obj "
                    f"{food.raw!r} (id {raw_id})")
            cooked_id = self.resolve(server, food.cooked, "obj")
            nodes[raw_id] = _Food(
                food=food,
                raw_id=raw_id,
                cooked_id=cooked_id,
                burnt_id=(self.resolve(server, food.burnt, "obj")
                          if food.burnt else None),
                byproduct_id=(self.resolve(server, food.byproduct, "obj")
                              if food.byproduct else None),
                name=self._obj_name(server, cooked_id, food.cooked),
            )
        # Variant _Foods share a FOODS raw, so they resolve here but
        # live OUTSIDE the nodes dict (its duplicate-raw check must
        # keep protecting the base table). _offers() merges them in.
        sinew_id = self.resolve(server, SINEW_SYM, "obj")
        sinew_name = self._obj_name(server, sinew_id, SINEW_SYM)
        for entry in nodes.values():
            if entry.food.sinew:
                # Same food row (level/xp/burn), product = sinew.
                self._sinew_variants[entry.raw_id] = _Food(
                    food=entry.food, raw_id=entry.raw_id,
                    cooked_id=sinew_id, burnt_id=entry.burnt_id,
                    byproduct_id=None, name=sinew_name)
        pk = KARAMBWAN_POISON
        pk_raw = self.resolve(server, pk.raw, "obj")
        pk_cooked = self.resolve(server, pk.cooked, "obj")
        self._poison_karambwan = _Food(
            food=pk, raw_id=pk_raw, cooked_id=pk_cooked,
            burnt_id=self.resolve(server, pk.burnt, "obj"),
            byproduct_id=None,
            name=self._obj_name(server, pk_cooked, pk.cooked))
        for surf in SURFACES:
            loc_id = self.resolve(server, surf.loc, "loc")
            if loc_id in self._surfaces:
                raise ValueError(
                    f"{type(self).__name__}: duplicate surface loc "
                    f"{surf.loc!r} (id {loc_id})")
            self._surfaces[loc_id] = surf
        self._cape_ids = frozenset(
            self.resolve(server, s, "obj") for s in CAPE_SYMS)
        self._gauntlets_id = self.resolve(server, GAUNTLETS_SYM, "obj")
        return nodes

    @staticmethod
    def _obj_name(server, obj_id, sym):
        defn = server.entity_defs.objs.get(obj_id)
        if defn is None or not defn.name:
            raise ValueError(f"CookingPlugin: obj {sym!r} ({obj_id}) "
                             f"has no definition/name")
        return defn.name

    def _register_hooks(self, bus, server):
        # Table 2: the surfaces, kind="loc". Claims every range/fire
        # against the other skills' loc tables at boot — two skills
        # cannot own one loc, same guarantee anvils and rocks get.
        self.registry.register_table(
            self.STAT, "loc", self._surfaces,
            source=type(self).__module__, plugin=self)
        # The Cook click. op1 only: the dump.loc sweep shows every
        # general-purpose surface carries Cook on op1 (POH stoves put
        # it on op2 and are out of scope with the rest of POH).
        self.registry.bind_verb(bus, "loc", 1, "Cook", self)
        # The use-item path: one subscription per raw food, keyed by
        # the used obj id (the applied OPLOCT dispatcher contract:
        # loc_u_obj -> loc_u -> loc_u_default). Keys are this
        # plugin's own table keys, so EventBus's duplicate check can
        # only trip on a genuine double-claim.
        for raw_id in self._nodes:
            bus.subscribe("loc_u_obj", raw_id, self._on_use)
        production_task.bind(bus, "cooking_task")

    def _register_bonuses(self, server):
        # No cooking outfit on live (chef's hat is cosmetic), no
        # invisible boosts. Registered as zero for uniformity.
        invisible_levels.register(self.STAT, lambda session: 0)

    # ── routing entry points ────────────────────────────────────

    def dispatch(self, session=None, type_id=None, node=None,
                 dispatcher=None, info=None, interaction=None, **_):
        """A "Cook" click on a surface in our loc table. `node` is the
        CookSurface the verb router pulled from the registry. No
        keep_alive: the interaction completes when the menu opens; the
        production loop takes over from the button click (Smithing)."""
        inv = _get_inv(session)
        cookable = [e for e in self._nodes.values()
                    if inv_has(inv, e.raw_id)
                    and (node.kind == "range" or e.food.fire_ok)]
        if not cookable:
            mes(session, self.NOTHING_MSG.format(surface=node.kind))
            return
        offers = []
        for e in cookable:
            offers.extend(self._offers(session, e, node))
        if (len(offers) == 1
                and inv_count(inv, offers[0].raw_id) == 1):
            # Live shortcut (OpenRune cookInstant): one raw of one
            # type — and no variant choice — skips the menu.
            self._begin_cooking(session, offers[0], node, 1)
            return
        self._open_cook_menu(session, offers, node)

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **_):
        """A "Cook" click on a loc outside the surface table (Gauntlet
        range, some minigame prop). Worklist it — ::skillgaps is how
        missing surfaces get found — and say something."""
        self.registry.note_unresolved(kind, type_id, verb)
        mes(session, self.UNKNOWN_MSG)

    def _on_use(self, session=None, info=None, interaction=None,
                dispatcher=None, **_):
        """Raw food (OPLOCT) used on some loc. The dispatcher routed
        by the USED obj id, so the loc can be anything — a
        non-surface gets the classic line and the flow ends."""
        entry = self._nodes.get(info.get("obj"))
        if entry is None:       # can't happen via our subscriptions
            return
        surface = self._surfaces.get(info["id"])
        if surface is None:
            mes(session, "Nothing interesting happens.")
            return
        inv = _get_inv(session)
        count = inv_count(inv, entry.raw_id)
        if count <= 0:
            return
        offers = self._offers(session, entry, surface)
        if count == 1 and len(offers) == 1:
            self._begin_cooking(session, offers[0], surface, 1)
            return
        self._open_cook_menu(session, offers, surface)

    def _offers(self, session, entry, surface):
        """The menu rows one raw contributes on this surface: the base
        entry plus variants. Two variant families exist (roadmap
        1d/1e):

          karambwan — below KARAMBWAN_CHOICE_LEVEL the rushed poison
              cook is the ONLY row (the base 30+ entry is withheld,
              so a low-level cook is never teased with a locked
              option); at 30+ both rows show. Applies on fires AND
              ranges (karambwan cooks on both).
          sinew meats — the sinew row appears on RANGES only (Zenyte
              isCooking filters SINEW out on fires).
        """
        pk = self._poison_karambwan
        if pk is not None and entry.raw_id == pk.raw_id:
            if session.stats[self.STAT][0] >= KARAMBWAN_CHOICE_LEVEL:
                return [entry, pk]
            return [pk]
        out = [entry]
        if surface.kind == "range":
            var = self._sinew_variants.get(entry.raw_id)
            if var is not None:
                out.append(var)
        return out

    def _open_cook_menu(self, session, entries, surface):
        title = "How many would you like to cook?" if len(entries) == 1 else "What would you like to cook?"
        skill_menu(
            session,
            title=title,
            mode=MODE_COOK,
            options=[
                SkillOption(item_id=item.cooked_id, label=item.name, recipe=item)
                for item in entries
            ],
            on_select=lambda player, food, quantity: self._begin_cooking(player, food, surface, quantity),
        )

    # ── the cook loop ───────────────────────────────────────────

    def _begin_cooking(self, session, entry, surface, count):
        """Gate once, then queue the run. The per-item step re-gates,
        so mid-run drains/unequips are caught too."""
        if not self._gate(session, entry, surface):
            return
        anim = ANIM_RANGE if surface.kind == "range" else ANIM_FIRE
        production_task.start(session, "cooking_task",
            count=count, cycle=COOK_CYCLE,
            step=lambda player: self._cook_step(player, entry, surface),
            anim=anim,
            guard=lambda player: inv_has(_get_inv(player), entry.raw_id))

    def _cook_step(self, session, entry, surface):
        if not inv_has(_get_inv(session), entry.raw_id) or not self._gate(session, entry, surface):
            return False
        burned = entry.burnt_id is not None and self._is_burned(session, entry.food, surface)
        outputs = [(entry.burnt_id if burned else entry.cooked_id, 1)]
        if entry.byproduct_id is not None:
            outputs.append((entry.byproduct_id, 1))
        if not inv_exchange(session, self.server, [(entry.raw_id, 1)], outputs):
            mes(session, self.FULL_MSG)
            return False
        name = self._display_name(entry)
        if burned:
            mes(session, self.BURN_MSG.format(name=name))
        else:
            stat_advance(session, self.STAT, entry.food.xp)
            mes(session, entry.food.msg or self.SUCCESS_MSG.format(name=name))
        return True

    def _gate(self, session, entry, surface):
        """Level + surface legality, with the reason mes'd. True = go."""
        if surface.kind == "fire" and not entry.food.fire_ok:
            mes(session, self.RANGE_ONLY_MSG)
            return False
        if session.stats[self.STAT][0] < entry.food.level:
            mes(session, self.LEVEL_MSG.format(
                level=entry.food.level,
                name=self._raw_name(entry)))
            return False
        return True

    def _worn(self, session, ids):
        for e in (getattr(session, "worn", None) or []):
            if e is not None and e[0] in ids:
                return True
        return False

    def _is_burned(self, session, food, surface):
        """OpenRune isBurned. False = cooked, True = burnt."""
        if self._worn(session, self._cape_ids):
            return False
        stop = (food.stop_range if surface.kind == "range"
                else food.stop_fire)
        stop -= surface.burn_reduction
        if food.gauntlets and self._worn(session,
                                         (self._gauntlets_id,)):
            stop -= 6
        if session.stats[self.STAT][0] >= stop:
            return False
        return not stat_random(
            session, self.STAT, food.low, food.high, self.rng,
            invisible_levels.get(session, self.STAT))

    # ── helpers ─────────────────────────────────────────────────

    def _display_name(self, entry):
        """Message name from the COOKED obj, minus any 'Cooked '
        prefix: 'Cooked meat' -> 'meat', 'Cooked karambwan' ->
        'karambwan', plain 'Shark' -> 'shark'. Matches the live
        "You successfully cook the shrimps." family without a
        per-food message column."""
        name = entry.name.lower()
        if name.startswith("cooked "):
            name = name[len("cooked "):]
        return name

    def _raw_name(self, entry):
        defn = self.server.entity_defs.objs.get(entry.raw_id)
        return (defn.name if defn and defn.name else "that").lower()
