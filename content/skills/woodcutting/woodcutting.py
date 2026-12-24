"""
content/skills/woodcutting/woodcutting.py — Woodcutting.

The shared scenery driver handles swings and awards. The plugin owns
registration, outfit bonuses and the pet roll for a paid log.

rsmod equivalent: content/skills/woodcutting/scripts/Woodcutting.kt
(306 lines) + WoodcuttingModule.kt + WoodcuttingOutfit.kt.
"""

__all__ = ["WoodcuttingPlugin"]

from api.parsers.sym_resolve import resolve_sym
from api.skills.gathering_loc import GatheringLocPlugin
from engine.world import current_world
from api.stats.stats import STAT_WOODCUTTING
from content.skills.woodcutting.woodcutting_defs import AXES, TREES

# Synths. VERIFIED against rsmod .data/symbols/synth.sym:
#   2277  pillory_wrong
#   2734  tree_fall_sound
SYNTH_INV_FULL = 2277
SYNTH_TREE_FALL = 2734


class WoodcuttingPlugin(GatheringLocPlugin):
    STAT = STAT_WOODCUTTING
    TOOLS = AXES
    NODES = TREES

    # FIVE verbs, not one. Verified against rev-239 dump.loc across all
    # 74 table entries:
    #     Chop down  x68
    #     Chop-down  x2   mm_bush_kharazi_jungle_tree1 / _tree2
    #     Cut        x2   redwoodtree_l / redwoodtree_r
    #     Chop       x1   achey_tree
    #     Cut down   x1   arctic_pine
    # Registering only "Chop down" leaves six trees as dead clicks.
    OP_TEXT = ("Chop down", "Chop-down", "Cut", "Chop", "Cut down")

    # op1 only. All 74 trees carry the gather op on op1; op3 is the
    # placeholder text "hidden", which rocks share — registering it
    # would collide with Mining at boot. See gathering_loc's OP SLOTS
    # note.
    OPS = (1,)

    LEVEL_MSG = ("You need a Woodcutting level of {level} to chop down "
                 "this tree.")
    TOOL_MSG = ("You need an axe to chop down this tree.",
                "You do not have an axe which you have the woodcutting "
                "level to use.")
    FULL_MSG = "Your inventory is too full to hold any more {product}."
    SWING_MSG = "You swing your axe at the tree."
    SUCCESS_MSG = "You get some {product}."
    DEPLETED_MSG = "There is no tree here to chop."
    FULL_SOUND = SYNTH_INV_FULL
    DEPLETE_SOUND = SYNTH_TREE_FALL

    def _on_gather(self, session, product_id):
        from content.pets.pet import try_skilling_pet
        try_skilling_pet(session, self.server, self.STAT, product_id)

    def _register_bonuses(self, server):
        # Lumberjack / Forestry outfit — additive, +20% for the full
        # set, matching the live game (not compounding).
        # Cache sym names. rsmod's lumberjack_* / forestry_* do not
        # exist in dump.obj: the Temple Trekking set is ramble_* and
        # the Forestry set is forestry_lumberjack_*.
        current_world().xp_modifiers.register_outfit(self.STAT, {
            resolve_sym("obj", sym): pct
            for sym, pct in (
                ("ramble_lumberjack_hat", 4),
                ("forestry_lumberjack_hat", 4),
                ("ramble_lumberjack_top", 8),
                ("forestry_lumberjack_top", 8),
                ("ramble_lumberjack_legs", 6),
                ("forestry_lumberjack_legs", 6),
                ("ramble_lumberjack_boots", 2),
                ("forestry_lumberjack_boots", 2),
            )
        })

        # TODO(woodcutting-boosts) — both are rsmod TODOs too
        # (WoodcuttingLevelBoosts.calculateBoost returns 0):
        #   * Woodcutting Guild area check -> +7
        #   * each additional player chopping the same tree -> +1,
        #     capped at +10. The data for the second is already to
        #     hand: _NodeTimers keys on the node's tile, so a per-key
        #     cutter set would give the count directly.
        def _wc_cape_boost(session):
            from content.items.skillcapes import is_wearing_cape
            return 1 if is_wearing_cape(session, "woodcutting") else 0
        current_world().invisible_levels.register(self.STAT, _wc_cape_boost)
