"""Mining registration, pickaxe delays, outfit bonuses and side drops."""

__all__ = ["MiningPlugin"]

from api.parsers.sym_resolve import resolve_sym
from api.player_output.ui_api import mes
from api.skills.gathering_loc import GatheringLocPlugin
from api.stats.stats import STAT_MINING
from engine.game.inv import _get_inv, inv_add
from engine.world import current_world
from content.skills.mining.mining_defs import PICKAXES, ROCKS

# Synths.
#   2277  pillory_wrong — VERIFIED against rsmod .data/symbols/
#         synth.sym; the same inventory-full sound Woodcutting uses,
#         and what OpenRune Mining.kt plays (synth.pillory_wrong).
#   3600  ore obtained — OpenRune Mining.kt ORE_OBTAINED_SOUND. A raw
#         constant there too; rsmod's curated synth.sym (187 names)
#         does not cover it.
SYNTH_INV_FULL = 2277
SYNTH_ORE_OBTAINED = 3600
TRAHAEARN_REGION = 13250

# Dragon-tier pickaxes: 1-in-6 chance of a 2-tick gather cycle
# (OpenRune pickaxeActionDelay). The trailblazer (or) variants are
# added beyond OpenRune's list — they are infernal/dragon reskins and
# mine at the base pickaxe's speed in the live game; OpenRune omitting
# them looks like an oversight, not a mechanic.
_FAST_ROLL_6 = (
    "dragon_pickaxe", "dragon_pickaxe_pretty", "zalcano_pickaxe",
    "infernal_pickaxe", "infernal_pickaxe_empty", "3a_pickaxe",
    "crystal_pickaxe_inactive",
    "trailblazer_pickaxe", "trailblazer_pickaxe_empty",
    "trailblazer_pickaxe_no_infernal",
    "trailblazer_reloaded_pickaxe", "trailblazer_reloaded_pickaxe_empty",
    "trailblazer_reloaded_pickaxe_no_infernal",
)
# Active crystal pickaxe: 1-in-4.
_FAST_ROLL_4 = ("crystal_pickaxe",)


class MiningPlugin(GatheringLocPlugin):
    STAT = STAT_MINING
    TOOLS = PICKAXES
    NODES = ROCKS

    # TWO verbs. Verified against rev-239 dump.loc across all 95 table
    # entries:
    #     Mine  x94
    #     Chip  x1   arceuus_runestone_base_mine (Dense runestone)
    # "Chip" is carried by exactly one loc in the whole cache, so the
    # extra binding cannot collide with anything.
    OP_TEXT = ("Mine", "Chip")

    # op1 only. Every rock carries the gather op on op1; op3 is the
    # placeholder text "hidden" shared with trees — see gathering_loc's
    # OP SLOTS note. rev-239 has no Prospect op (removed from the live
    # game); the two locs with Mine on op2 (herorockslide,
    # rock_of_dalgroth) are quest content, out of scope.
    OPS = (1,)

    # Depleted rocks that no table entry references as its `depleted`:
    # rocks1 (the gem rocks' empty — gem rocks are deferred) and
    # rocks3 (a third generic empty placed as static scenery). Both
    # still carry op1=Mine in the cache, so without this they would
    # pour into the unresolved worklist forever. rocks2 and the 20
    # specific *_empty forms are auto-inerted via node depleted ids.
    INERT = ("rocks1", "rocks3")

    LEVEL_MSG = ("You need a Mining level of {level} to mine this "
                 "rock.")
    TOOL_MSG = ("You need a pickaxe to mine this rock.",
                "You do not have a pickaxe which you have the Mining "
                "level to use.")
    FULL_MSG = "Your inventory is too full to hold any more {product}."
    SWING_MSG = "You swing your pickaxe at the rock."
    SUCCESS_MSG = "You manage to mine some {product}."
    DEPLETED_MSG = "There is currently no ore available in this rock."
    FULL_SOUND = SYNTH_INV_FULL
    SUCCESS_SOUND = SYNTH_ORE_OBTAINED
    DEPLETE_SOUND = None    # OpenRune's depleteRock plays nothing —
                            # unlike Woodcutting's tree fall.

    def __init__(self):
        super().__init__()
        # Populated in _register_bonuses; empty until then so
        # _pick_delay is safe even if bonus registration fails.
        self._fast_roll_6 = frozenset()
        self._fast_roll_4 = frozenset()

    def _pick_delay(self, tool):
        """OpenRune pickaxeActionDelay: dragon-tier rolls 1-in-6 for a
        2-tick cycle, the active crystal pickaxe 1-in-4; everything
        else keeps the fixed 3-tick cycle."""
        obj_id = tool.obj_id
        if obj_id in self._fast_roll_4:
            return 2 if self.rng.randint(1, 4) == 1 else 3
        if obj_id in self._fast_roll_6:
            return 2 if self.rng.randint(1, 6) == 1 else 3
        return 3

    def _on_gather(self, session, product_id):
        from content.pets.pet import try_skilling_pet
        try_skilling_pet(session, self.server, self.STAT, product_id)

        # MiningSideDropsScript rolls only for a primary yield in Trahaearn.
        region = (session.cur_x >> 6) << 8 | (session.cur_z >> 6)
        if region == TRAHAEARN_REGION and self.rng.randrange(65) == 0:
            if inv_add(_get_inv(session), self.server, self._crystal_shard, 1):
                mes(session, "You have obtained a crystal shard!")

    def _register_bonuses(self, server):
        self._crystal_shard = resolve_sym("obj", "prif_crystal_shard")
        self._fast_roll_6 = frozenset(
            resolve_sym("obj", sym) for sym in _FAST_ROLL_6)
        self._fast_roll_4 = frozenset(
            resolve_sym("obj", sym) for sym in _FAST_ROLL_4)

        # Prospector / golden prospector outfit — additive, matching
        # the live game and OpenRune MiningProspectorXpModifiers
        # (hat 0.4%, top 0.8%, legs 0.6%, boots 0.2%). Cache sym names:
        # the set is motherlode_reward_* in dump.obj, not prospector_*.
        # NOT modelled: the +0.5% full-set completion bonus —
        # xp_modifiers has no set-completion hook (Woodcutting's
        # forestry set bonus is missing for the same reason).
        current_world().xp_modifiers.register_outfit(self.STAT, {
            resolve_sym("obj", sym): pct
            for sym, pct in (
                ("motherlode_reward_hat", 0.4),
                ("motherlode_reward_hat_gold", 0.4),
                ("motherlode_reward_top", 0.8),
                ("motherlode_reward_top_gold", 0.8),
                ("motherlode_reward_legs", 0.6),
                ("motherlode_reward_legs_gold", 0.6),
                ("motherlode_reward_boots", 0.2),
                ("motherlode_reward_boots_gold", 0.2),
            )
        })

        # TODO(mining-boosts) — mirrors TODO(woodcutting-boosts):
        #   * Mining Guild area check -> +7 invisible levels
        #   * celestial ring / signet -> +4 (item itself deferred)
        current_world().invisible_levels.register(self.STAT, lambda session: 0)
