"""
content/skills/farming/leprechaun_defs.py — Tool Leprechaun storage tables.

PURE DATA. No logic, no engine imports. Same contract as farming_defs.py /
woodcutting_defs.py: every line is reviewable against the cache without
reading any code.

SOURCES  (all rev-239 osrs-dumps, machine-verified this session)
    config/dump.varbit ......... the 24 storage varbits -> (varp, bits)
                                 (all 24 confirmed: id, basevar, startbit,
                                  endbit — 24/24 exact match)
    symbols/varp.sym ........... the 7 parent varp ids
    config/dump.enum ........... enum_2193 (per-item capacity == the "/N"
                                 denominator the client prints)
                                 enum_136  (watering-can charge ladder)
    symbols/component.sym ...... interface 125 (main) / 126 (side) children
    symbols/obj.sym ............ slot display objs + can-ladder objs
    script/[proc,farming_tools_getstored].cs2  (script 1063)
                                 THE packing authority. Every formula in
                                 PACK below is transcribed from this proc
                                 and round-trip tested against the real
                                 PlayerVarps masking
                                 (leprechaun_storage_roundtrip_test_v1.py).

WHY THE COUNTS ARE SPLIT ACROSS UNRELATED VARPS
    The originals were 1-bit flags. The 2019 "store 100 / store 1000"
    update bolted high bits onto whatever varps had spare room, so a
    single logical count (e.g. buckets) is reconstructed from up to three
    varbits living on three different varps. getstored(1063) is the
    authority; PACK reproduces it exactly.

    CRITICAL — two of the seven parent varps carry LIVE ENGINE STATE:
        alternate_spells (439) also holds `spellbook` (varbit 4070) and
                               `autocast_defmode` (2668) — written by the
                               magic / combat-tab systems.
        lotr_region      (967) also holds `bank_fillermode` (6281) —
                               written by bank.py.
    The ONLY safe write path is masked set_varbit; a set_varp on either
    of these varps would wipe the player's spellbook or the bank filler
    setting. leprechaun_storage owns every access to these 24 varbits.
"""

from api.config import refs

# ── NPCs (npc.sym) ── op1 Talk-to, op3 Exchange (opens 125+126),
#    op4 Deposit-all. myarm_leprechaun additionally has op5 Trade.
NPC_TOOL_LEPRECHAUN           = 0      # farming_tools_leprechaun
NPC_TOOL_LEPRECHAUN_DRAYNOR   = 12109  # farming_tools_leprechaun_draynor
NPC_TOOL_LEPRECHAUN_VARLAMORE = 12765  # farming_tools_leprechaun_varlamore
NPC_FOSSIL_LEPRECHAUN         = 7757   # fossil_leprechaun_underwater
NPC_MYARM_LEPRECHAUN          = 757    # myarm_leprechaun
STORAGE_NPCS = (0, 12109, 12765, 7757, 757)

OP_EXCHANGE    = 3   # opens the storage interface
OP_DEPOSIT_ALL = 4   # one-click deposit-all

# ── interfaces (component.sym) ──
IFACE_MAIN = refs.interfaces.farming_tools     # farming_tools       (main modal)
IFACE_SIDE = refs.interfaces.farming_tools_side     # farming_tools_side  (side panel)

# 125 non-slot children
CMP_MAIN_ITEMS     = refs.components.farming_tools_items
CMP_QUANTITY_1     = refs.components.farming_tools_quantity_1    # op1 "Default quantity: 1"
CMP_QUANTITY_5     = refs.components.farming_tools_quantity_5    # op1 "Default quantity: 5"
CMP_QUANTITY_X     = refs.components.farming_tools_quantity_x    # op1 "Default quantity: X"
CMP_QUANTITY_ALL   = refs.components.farming_tools_quantity_all    # op1 "Default quantity: All"
CMP_DEPOSIT_ALL    = refs.components.farming_tools_deposit_all   # op1 "Deposit inventory" — BAKED into the .if3
CMP_DEPOSITINV     = refs.components.farming_tools_depositinv

# quantity-selector child -> value written to selectedquantity (varbit 7792).
# (script1648 also supports a "10"/value-4 button, but this interface passes
#  null for it, so there is no case 4 — do not add one.)
QUANTITY_BUTTON = {
    (125, 4): 0,   # 1
    (125, 5): 1,   # 5
    (125, 7): 2,   # All
    (125, 6): 3,   # X
}

# ── the 7 parent varps (REFERENCE ONLY — never set_varp these) ──
VARP_FARMING_TOOLS    = refs.varps.farming_tools
VARP_FARMING_TOOLS2   = refs.varps.farming_tools2
VARP_ALTERNATE_SPELLS = refs.varps.alternate_spells    # ALSO spellbook (4070) + autocast_defmode (2668)
VARP_LOTR_REGION      = refs.varps.lotr_region    # ALSO bank_fillermode (6281)
VARP_MY2ARM_PERM_1    = refs.varps.my2arm_perm_1
VARP_OSB5             = refs.varps.osb5
VARP_CANOEING_MENU    = refs.varps.canoeing_menu

# ── the 12 storage slots, in interface order ──
# side_child == main_child - 7 (verified). display_obj drives the "/N" cap
# lookup (enum_2193) and the slot icon.
#   (kind, main_child, side_child, display_obj_id, capacity)
SLOTS = (
    ("rake",          8,  1,  5341,  100),
    ("dibber",        9,  2,  5343,  100),
    ("spade",        10,  3,   952,  100),
    ("secateurs",    11,  4,  5329,  100),
    ("wateringcan",  12,  5,  6797,    1),   # SPECIAL: charge index, not a count
    ("trowel",       13,  6,  5325,  100),
    ("plantcure",    14,  7,  6036, 1000),
    ("bottomless",   15,  8, 22994,    1),   # SPECIAL: type + charge, not a count
    ("buckets",      16,  9,  1925, 1000),
    ("compost",      17, 10,  6032, 1000),
    ("supercompost", 18, 11,  6034, 1000),
    ("ultracompost", 19, 12, 21483, 1000),
)

# ── PACKING (counted kinds only) — transcribed from getstored (1063) ──
# Each entry is an ordered LOW -> HIGH list of (varbit_id, bit_width). The
# stored count is reconstructed as  Σ  get_varbit(vid) << offset , where
# offset accumulates by each chunk's width. Because the widths are the
# varbits' real bit-widths, the implied multipliers equal getstored's
# pow(2, N) EXACTLY:
#   rake     = 2·extrarakes + rake              -> (1435,1)(8357,6)  mult 2^1
#   buckets  = 256·extra2buckets                -> (1441,5)(4731,3)(6265,2)
#              + 32·extrabuckets + buckets          mults 2^5, 2^8
#   compost  = 256·extracompost + compost       -> (1442,8)(6266,2)  mult 2^8
PACK = {
    "rake":         ((1435, 1), (8357, 6)),                 # rake, extrarakes
    "dibber":       ((1436, 1), (8358, 6)),                 # dibber, extradibbers
    "spade":        ((1437, 1), (8361, 6)),                 # spade, extraspades
    "secateurs":    ((1438, 1), (8359, 6)),                 # secateurs, extrasecateurs
    "trowel":       ((1440, 1), (8360, 6)),                 # trowel, extratrowels
    "buckets":      ((1441, 5), (4731, 3), (6265, 2)),      # buckets, extrabuckets, extra2buckets
    "compost":      ((1442, 8), (6266, 2)),                 # compost, extracompost
    "supercompost": ((1443, 8), (6267, 2)),                 # supercompost, extrasupercompost
    "ultracompost": ((5732, 10),),                          # single varbit
    "plantcure":    ((6268, 10),),                          # single varbit
}

COUNTED_KINDS = tuple(PACK.keys())
CAP = {kind: cap for (kind, _mc, _sc, _obj, cap) in SLOTS}
MAIN_CHILD = {kind: mc for (kind, mc, _sc, _obj, _cap) in SLOTS}
SIDE_CHILD = {kind: sc for (kind, _mc, sc, _obj, _cap) in SLOTS}
DISPLAY_OBJ = {kind: obj for (kind, _mc, _sc, obj, _cap) in SLOTS}

# ── SPECIAL slot: watering can (varbit 1439, 4 bits) ──
# NOT a count. Holds an index into enum_136: 0 = empty slot; 1..10 = a
# specific can (remembers its charge). getstored returns (0, null) when 0,
# else (1, enum_136[value]). watering_can_K carries K doses; its enum key
# is K + 1 (so key 1 == empty can, key 9 == full 8-dose can). zeah = 10.
VARBIT_WATERINGCAN = refs.varbits.farming_tools_wateringcan
WATERING_CAN_LADDER = {   # enum_136 key -> obj id
    1: 5331,    # watering_can_0  (0 doses)
    2: 5333,    # watering_can_1
    3: 5334,    # watering_can_2
    4: 5335,    # watering_can_3
    5: 5336,    # watering_can_4
    6: 5337,    # watering_can_5
    7: 5338,    # watering_can_6
    8: 5339,    # watering_can_7
    9: 5340,    # watering_can_8  (8 doses, full)
    10: 13353,  # zeah_wateringcan
}
WATERING_CAN_KEY = {obj: key for key, obj in WATERING_CAN_LADDER.items()}

# ── SPECIAL slot: secateurs type flag (varbit 1848, 1 bit) ──
# The secateurs slot uses ONE shared count (PACK["secateurs"]) plus a type
# flag. flag == 1 -> the stored pair is fairy-enchanted and the display obj
# becomes fairy_enchanted_secateurs. Storing enchanted secateurs while
# normal ones are already stored (or vice-versa) must be REFUSED, not
# summed — the leprechaun will not mix the two. (Enforcement lives in the
# store handler, step 7; these are the raw fields it reads/writes.)
VARBIT_FAIRYSECATEURS = refs.varbits.farming_tools_fairysecateurs
OBJ_SECATEURS         = 5329   # secateurs
OBJ_FAIRY_SECATEURS   = 7409   # fairy_enchanted_secateurs

# ── SPECIAL slot: bottomless compost bucket (farming_tools2) ──
# type (7915, 3 bits) + quantity (7916, 14 bits). The quantity is the
# compost CHARGE, not an item count. type == 0 -> nothing stored; type == 1
# -> empty bucket; type > 1 -> filled bucket. getstored returns a count of
# 0 or 1 only.
VARBIT_BOTTOMLESS_TYPE = refs.varbits.farming_tools_bottomless_bucket_type
VARBIT_BOTTOMLESS_QTY  = refs.varbits.farming_tools_bottomless_bucket_quantity
OBJ_BOTTOMLESS_EMPTY   = 22994  # bottomless_compost_bucket
OBJ_BOTTOMLESS_FILLED  = 22997  # bottomless_compost_bucket_filled

# ── quantity selector (varbit 7792, 2 bits, on canoeing_menu) ──
# 0=1, 1=5, 2=All, 3=X. Drives the op-reordering in getstored / main_update.
# On a spare-bits varp nothing else in this tree writes, so persisting it
# across logins is harmless and matches OSRS.
VARBIT_SELECTEDQUANTITY = refs.varbits.farming_tools_selectedquantity
QUANTITY_VALUES = {0: 1, 1: 5, 2: "All", 3: "X"}
