"""
engine/interact/distanced_npcs.py — NPCs reachable through barriers.

NPCs behind counters, booth walls, or other thin barriers use Chebyshev
distance ≤ 1 for op-range instead of the wall-aware ReachStrategy.
Matches Zenyte's DistancedEntityStrategy(npc, 1).

To add a new NPC: append its ID to DISTANCED_NPCS below.
No other files need to change.

IDs verified against rev-239 npc.sym.
"""

# fmt: off
DISTANCED_NPCS = frozenset({
    # GE clerks (npc.sym: ge_clerk_1 .. ge_clerk_4)
    2148, 2149, 2150, 2151, 1633, 1613, 1618, 1634, 3089, 2897,
	2898, 3904, 3227, 3090, 3091, 4762, 14847, 7982, 14778, 14671,
	6860, 6863, 6942, 6940, 6969, 6970, 7058, 7060, 7082, 7080,
	6084, 3093, 1479, 1480, 15363
})
# fmt: on
