"""OSRS revision 243 desktop packet IDs and sizes.

Ported from RSProx (MIT), protocol/osrs-243 at 9dc96a78700f.
The wire tables are independent of the revision-specific payload codecs.
"""


import logging

from net.protocol_defs_r239 import ClientProt as ClientProt239
from net.protocol_defs_r239 import JagBuf, PacketWriter, VAR_BYTE, VAR_SHORT
from net.protocol_defs_r239 import ServerProt as ServerProt239


class ServerPacket(tuple):
    """A finalized revision 243 opcode and size."""

    def __new__(cls, opcode, size):
        return super().__new__(cls, (opcode, size))


class ServerProt:
    IF_RESYNC_V2 = ServerPacket(115, VAR_SHORT)
    IF_OPENTOP = ServerPacket(114, 2)
    IF_OPENSUB = ServerPacket(1, 7)
    IF_CLOSESUB = ServerPacket(79, 4)
    IF_MOVESUB = ServerPacket(77, 8)
    IF_CLEARINV = ServerPacket(53, 4)
    IF_SETEVENTS_V2 = ServerPacket(46, 16)
    IF_SETPOSITION = ServerPacket(50, 8)
    IF_SETSCROLLPOS = ServerPacket(82, 6)
    IF_SETROTATESPEED = ServerPacket(120, 8)
    IF_SETTEXT = ServerPacket(100, VAR_SHORT)
    IF_SETHIDE = ServerPacket(5, 5)
    IF_SETANGLE = ServerPacket(104, 10)
    IF_SETOBJECT = ServerPacket(52, 10)
    IF_SETCOLOUR = ServerPacket(64, 6)
    IF_SETANIM = ServerPacket(34, 6)
    IF_SETNPCHEAD = ServerPacket(127, 6)
    IF_SETNPCHEAD_ACTIVE = ServerPacket(71, 6)
    IF_SETPLAYERHEAD = ServerPacket(39, 4)
    IF_SETMODEL_V2 = ServerPacket(141, 8)
    IF_SETPLAYERMODEL_BASECOLOUR = ServerPacket(70, 6)
    IF_SETPLAYERMODEL_BODYTYPE = ServerPacket(59, 5)
    IF_SETPLAYERMODEL_OBJ = ServerPacket(27, 8)
    IF_SETPLAYERMODEL_SELF = ServerPacket(101, 5)
    MIDI_SONG_V2 = ServerPacket(35, 10)
    MIDI_SONG_WITHSECONDARY = ServerPacket(44, 12)
    MIDI_SWAP = ServerPacket(80, 8)
    MIDI_SONG_STOP = ServerPacket(78, 4)
    MIDI_JINGLE = ServerPacket(98, 5)
    SYNTH_SOUND = ServerPacket(55, 5)
    AMBIENTSOUND_START = ServerPacket(129, 3)
    AMBIENTSOUND_STOP = ServerPacket(135, 1)
    UPDATE_ZONE_FULL_FOLLOWS = ServerPacket(112, 3)
    UPDATE_ZONE_PARTIAL_FOLLOWS = ServerPacket(42, 3)
    UPDATE_ZONE_PARTIAL_ENCLOSED = ServerPacket(40, VAR_SHORT)
    LOC_ADD_CHANGE_V2 = ServerPacket(4, VAR_SHORT)
    LOC_ADD_CHANGE_V3 = ServerPacket(43, VAR_SHORT)
    LOC_DEL = ServerPacket(15, 2)
    LOC_ANIM = ServerPacket(26, 4)
    LOC_MERGE = ServerPacket(54, 14)
    OBJ_ADD = ServerPacket(-1, 14)
    OBJ_DEL = ServerPacket(-1, 7)
    OBJ_COUNT = ServerPacket(-1, 11)
    OBJ_ENABLED_OPS = ServerPacket(-1, 4)
    OBJ_CUSTOMISE = ServerPacket(-1, 17)
    OBJ_UNCUSTOMISE = ServerPacket(-1, 7)
    MAP_ANIM = ServerPacket(118, 6)
    MAP_PROJANIM_V2 = ServerPacket(-1, 24)
    SOUND_AREA = ServerPacket(47, 7)
    SCRIPTEDPROJ_ADD = ServerPacket(-1, 37)
    SCRIPTEDPROJ_CHANGE = ServerPacket(-1, 18)
    PROJANIM_SPECIFIC_V4 = ServerPacket(122, 27)
    MAP_ANIM_SPECIFIC = ServerPacket(62, 8)
    LOC_ANIM_SPECIFIC = ServerPacket(36, 6)
    NPC_HEADICON_SPECIFIC = ServerPacket(45, 9)
    NPC_SPOTANIM_SPECIFIC = ServerPacket(105, 9)
    NPC_ANIM_SPECIFIC = ServerPacket(81, 5)
    ANIM_SPECIFIC = ServerPacket(31, 3)
    PLAYER_SPOTANIM_SPECIFIC = ServerPacket(22, 9)
    OBJ_ADD_SPECIFIC = ServerPacket(37, 17)
    OBJ_DEL_SPECIFIC = ServerPacket(72, 10)
    OBJ_ENABLED_OPS_SPECIFIC = ServerPacket(117, 7)
    OBJ_UNCUSTOMISE_SPECIFIC = ServerPacket(146, 10)
    OBJ_COUNT_SPECIFIC = ServerPacket(106, 14)
    OBJ_CUSTOMISE_SPECIFIC_V1 = ServerPacket(108, 20)
    OBJ_CUSTOMISE_SPECIFIC_V2 = ServerPacket(149, VAR_SHORT)
    PLAYER_INFO = ServerPacket(32, VAR_SHORT)
    NPC_INFO_SMALL_V6 = ServerPacket(147, VAR_SHORT)
    NPC_INFO_LARGE_V6 = ServerPacket(145, VAR_SHORT)
    SET_NPC_UPDATE_ORIGIN = ServerPacket(75, 2)
    SET_ACTIVE_WORLD_V2 = ServerPacket(116, 3)
    WORLDENTITY_INFO_V7 = ServerPacket(144, VAR_SHORT)
    REBUILD_NORMAL_V2 = ServerPacket(25, VAR_SHORT)
    REBUILD_REGION_V2 = ServerPacket(99, VAR_SHORT)
    REBUILD_WORLDENTITY_V4 = ServerPacket(20, VAR_SHORT)
    VARP_SMALL = ServerPacket(83, 3)
    VARP_LARGE = ServerPacket(90, 6)
    VARP_LONG = ServerPacket(111, 10)
    VARP_RESET = ServerPacket(73, 0)
    VARP_SYNC = ServerPacket(10, 0)
    CAM_SHAKE = ServerPacket(94, 4)
    CAM_RESET = ServerPacket(18, 0)
    CAM_SMOOTHRESET = ServerPacket(91, 4)
    CAM_MOVETO_V3 = ServerPacket(133, 9)
    CAM_MOVETO_CYCLES_V3 = ServerPacket(151, 11)
    CAM_MOVETO_ARC_V3 = ServerPacket(138, 15)
    CAM_LOOKAT_V3 = ServerPacket(128, 9)
    CAM_LOOKAT_CYCLES = ServerPacket(143, 10)
    CAM_ROTATETO_COORDINATE_V3 = ServerPacket(142, 11)
    CAM_ROTATEBY = ServerPacket(124, 7)
    CAM_ROTATETO = ServerPacket(11, 7)
    CAM_MODE = ServerPacket(63, 1)
    CAM_TARGET_V3 = ServerPacket(109, 5)
    CAM_TARGET_V4 = ServerPacket(93, 5)
    OCULUS_SYNC = ServerPacket(19, 4)
    CAM_UNLOCK = ServerPacket(134, 1)
    CAM_SKYBOX = ServerPacket(140, 4)
    GROUP_FULL = ServerPacket(132, VAR_SHORT)
    GROUP_VAR = ServerPacket(139, VAR_SHORT)
    GROUP_VAR_INT = ServerPacket(130, 9)
    GROUP_VAR_LONG = ServerPacket(148, 13)
    UPDATE_INV_FULL = ServerPacket(17, VAR_SHORT)
    UPDATE_INV_PARTIAL = ServerPacket(24, VAR_SHORT)
    UPDATE_INV_STOPTRANSMIT = ServerPacket(67, 2)
    MESSAGE_PRIVATE = ServerPacket(69, VAR_SHORT)
    MESSAGE_PRIVATE_ECHO = ServerPacket(6, VAR_SHORT)
    FRIENDLIST_LOADED = ServerPacket(74, 0)
    UPDATE_FRIENDLIST = ServerPacket(29, VAR_SHORT)
    UPDATE_IGNORELIST = ServerPacket(121, VAR_SHORT)
    UPDATE_FRIENDCHAT_CHANNEL_FULL_V2 = ServerPacket(58, VAR_SHORT)
    UPDATE_FRIENDCHAT_CHANNEL_SINGLEUSER = ServerPacket(113, VAR_BYTE)
    MESSAGE_FRIENDCHANNEL = ServerPacket(38, VAR_BYTE)
    VARCLAN = ServerPacket(68, VAR_BYTE)
    VARCLAN_ENABLE = ServerPacket(95, 0)
    VARCLAN_DISABLE = ServerPacket(107, 0)
    CLANCHANNEL_FULL = ServerPacket(89, VAR_SHORT)
    CLANCHANNEL_DELTA = ServerPacket(61, VAR_SHORT)
    CLANSETTINGS_FULL = ServerPacket(28, VAR_SHORT)
    CLANSETTINGS_DELTA = ServerPacket(88, VAR_SHORT)
    MESSAGE_CLANCHANNEL = ServerPacket(97, VAR_BYTE)
    MESSAGE_CLANCHANNEL_SYSTEM = ServerPacket(41, VAR_BYTE)
    LOGOUT = ServerPacket(85, 0)
    LOGOUT_WITHREASON = ServerPacket(96, 1)
    LOGOUT_TRANSFER = ServerPacket(0, VAR_BYTE)
    UPDATE_RUNWEIGHT = ServerPacket(16, 2)
    UPDATE_RUNENERGY = ServerPacket(14, 2)
    SET_MAP_FLAG_V2 = ServerPacket(137, 4)
    SET_PLAYER_OP = ServerPacket(49, VAR_BYTE)
    UPDATE_STAT_V2 = ServerPacket(12, 7)
    RUNCLIENTSCRIPT = ServerPacket(86, VAR_SHORT)
    TRIGGER_ONDIALOGABORT = ServerPacket(84, 0)
    MESSAGE_GAME = ServerPacket(119, VAR_BYTE)
    CHAT_FILTER_SETTINGS = ServerPacket(21, 2)
    CHAT_FILTER_SETTINGS_PRIVATECHAT = ServerPacket(66, 1)
    UPDATE_TRADINGPOST_V1 = ServerPacket(65, VAR_SHORT)
    UPDATE_TRADINGPOST_V2 = ServerPacket(60, VAR_SHORT)
    UPDATE_STOCKMARKET_SLOT_V1 = ServerPacket(56, 20)
    UPDATE_STOCKMARKET_SLOT_V2 = ServerPacket(30, 34)
    ACCOUNT_FLAGS = ServerPacket(125, 8)
    HINT_ARROW = ServerPacket(92, 6)
    RESET_ANIMS = ServerPacket(8, 0)
    UPDATE_REBOOT_TIMER_V2 = ServerPacket(102, VAR_BYTE)
    SET_HEATMAP_ENABLED = ServerPacket(87, 1)
    MINIMAP_TOGGLE = ServerPacket(33, 1)
    SERVER_TICK_END = ServerPacket(23, 0)
    HIDENPCOPS = ServerPacket(7, 1)
    HIDEOBJOPS = ServerPacket(13, 1)
    HIDELOCOPS = ServerPacket(9, 1)
    SET_INTERACTION_MODE = ServerPacket(126, 4)
    RESET_INTERACTION_MODE = ServerPacket(51, 2)
    OBJUNLOCK_RESET = ServerPacket(150, 0)
    OBJUNLOCK_UPDATE = ServerPacket(131, VAR_SHORT)
    URL_OPEN = ServerPacket(48, VAR_SHORT)
    SITE_SETTINGS = ServerPacket(110, VAR_BYTE)
    SET_WEBSITE_TOKEN = ServerPacket(152, VAR_SHORT)
    UPDATE_UID192 = ServerPacket(57, 28)
    REFLECTION_CHECKER = ServerPacket(3, VAR_SHORT)
    SEND_PING = ServerPacket(2, 8)
    HISCORE_REPLY = ServerPacket(123, VAR_SHORT)
    PACKET_GROUP_START = ServerPacket(76, 2)
    UNKNOWN_STRING = ServerPacket(103, VAR_BYTE)
    UNHANDLED = ServerPacket(136, VAR_SHORT)
    PACKET_GROUP_END = ServerPacket(254, 0)
    RECONNECT = ServerPacket(255, VAR_SHORT)

    @classmethod
    def get_size_by_opcode(cls):
        return {
            value[0]: value[1]
            for value in vars(cls).values()
            if isinstance(value, ServerPacket) and value[0] >= 0
        }

class ClientProt:
    IF_BUTTON = (28, 4)
    IF_BUTTONX = (36, 9)
    IF_SUBOP = (82, 10)
    IF_BUTTOND = (14, 16)
    IF_BUTTONT = (95, 16)
    IF_SCRIPT_TRIGGER = (52, VAR_SHORT)
    OPNPC1_V2 = (107, 4)
    OPNPC2_V2 = (38, 4)
    OPNPC3_V2 = (33, 4)
    OPNPC4_V2 = (94, 4)
    OPNPC5_V2 = (96, 4)
    OPNPC6 = (37, 2)
    OPNPCT = (83, 11)
    OPNPCU = (85, 11)
    OPLOC1_V2 = (0, 8)
    OPLOC2_V2 = (69, 8)
    OPLOC3_V2 = (101, 8)
    OPLOC4_V2 = (67, 8)
    OPLOC5_V2 = (4, 8)
    OPLOC1_V3 = (6, 9)
    OPLOC2_V3 = (102, 9)
    OPLOC3_V3 = (72, 9)
    OPLOC4_V3 = (62, 9)
    OPLOC5_V3 = (18, 9)
    OPLOC6_V1 = (41, 2)
    OPLOC6_V2 = (34, 3)
    OPLOCT_V1 = (109, 15)
    OPLOCT_V2 = (108, 16)
    OPLOCU_V1 = (53, 15)
    OPLOCU_V2 = (76, 16)
    OPOBJ1_V2 = (60, 8)
    OPOBJ2_V2 = (90, 8)
    OPOBJ3_V2 = (77, 8)
    OPOBJ4_V2 = (2, 8)
    OPOBJ5_V2 = (106, 8)
    OPOBJ6 = (55, 6)
    OPOBJT = (29, 15)
    OPOBJU = (92, 15)
    OPPLAYER1 = (25, 3)
    OPPLAYER2 = (98, 3)
    OPPLAYER3 = (86, 3)
    OPPLAYER4 = (99, 3)
    OPPLAYER5 = (105, 3)
    OPPLAYER6 = (46, 3)
    OPPLAYER7 = (45, 3)
    OPPLAYER8 = (104, 3)
    OPPLAYERT = (23, 11)
    OPPLAYERU = (84, 11)
    OPWORLDENTITY1 = (78, 3)
    OPWORLDENTITY2 = (5, 3)
    OPWORLDENTITY3 = (80, 3)
    OPWORLDENTITY4 = (50, 3)
    OPWORLDENTITY5 = (56, 3)
    OPWORLDENTITY6 = (40, 2)
    OPWORLDENTITYT = (79, 11)
    OPWORLDENTITYU = (16, 11)
    EVENT_APPLET_FOCUS = (44, 1)
    EVENT_CAMERA_POSITION = (51, 4)
    EVENT_KEYBOARD = (21, VAR_SHORT)
    EVENT_MOUSE_SCROLL = (68, 2)
    EVENT_MOUSE_MOVE = (19, VAR_BYTE)
    EVENT_NATIVE_MOUSE_MOVE = (63, VAR_BYTE)
    EVENT_NATIVE_MOUSE_CLICK = (54, 7)
    EVENT_MOUSE_CLICK_V1 = (43, 6)
    EVENT_MOUSE_CLICK_V2 = (17, 7)
    RESUME_PAUSEBUTTON = (12, 6)
    RESUME_P_NAMEDIALOG = (9, VAR_BYTE)
    RESUME_P_STRINGDIALOG = (11, VAR_BYTE)
    RESUME_P_COUNTDIALOG = (58, 4)
    RESUME_P_LONGDIALOG = (57, 8)
    RESUME_P_OBJDIALOG = (10, 2)
    FRIENDCHAT_KICK = (24, VAR_BYTE)
    FRIENDCHAT_SETRANK = (26, VAR_BYTE)
    FRIENDCHAT_JOIN_LEAVE = (30, VAR_BYTE)
    CLANCHANNEL_FULL_REQUEST = (75, 1)
    CLANSETTINGS_FULL_REQUEST = (66, 1)
    CLANCHANNEL_KICKUSER = (65, VAR_BYTE)
    AFFINEDCLANSETTINGS_ADDBANNED_FROMCHANNEL = (42, VAR_BYTE)
    AFFINEDCLANSETTINGS_SETMUTED_FROMCHANNEL = (97, VAR_BYTE)
    FRIENDLIST_ADD = (88, VAR_BYTE)
    FRIENDLIST_DEL = (70, VAR_BYTE)
    IGNORELIST_ADD = (48, VAR_BYTE)
    IGNORELIST_DEL = (89, VAR_BYTE)
    MESSAGE_PUBLIC = (20, VAR_BYTE)
    MESSAGE_PRIVATE = (27, VAR_SHORT)
    MOVE_GAMECLICK = (47, VAR_BYTE)
    MOVE_MINIMAPCLICK = (100, VAR_BYTE)
    CLIENT_CHEAT = (91, VAR_BYTE)
    SET_CHATFILTERSETTINGS = (49, 3)
    CLICKWORLDMAP = (8, 4)
    EXIT_FREECAM = (39, 0)
    CLOSE_MODAL = (7, 0)
    TELEPORT = (35, 9)
    BUG_REPORT = (32, VAR_SHORT)
    SEND_SNAPSHOT = (93, VAR_BYTE)
    HISCORE_REQUEST = (3, VAR_BYTE)
    IF_CRMVIEW_OP = (15, 22)
    UPDATE_PLAYER_MODEL_V2 = (31, 26)
    CONNECTION_TELEMETRY = (73, VAR_BYTE)
    SEND_PING_REPLY = (87, 10)
    DETECT_MODIFIED_CLIENT = (1, 4)
    REFLECTION_CHECK_REPLY = (103, VAR_BYTE)
    NO_TIMEOUT = (64, 0)
    IDLE = (71, 0)
    MAP_BUILD_COMPLETE = (61, 0)
    MEMBERSHIP_PROMOTION_ELIGIBILITY = (59, 2)
    SOUND_JINGLEEND = (74, 4)
    WINDOW_STATUS = (81, 5)
    SET_HEADING = (13, 1)
    RSEVEN_STATUS = (22, 1)

    @classmethod
    def get_size_by_opcode(cls):
        return {
            value[0]: value[1]
            for value in vars(cls).values()
            if isinstance(value, tuple) and len(value) == 2
            and isinstance(value[0], int) and isinstance(value[1], int)
            and value[0] >= 0
        }


def server_prot_for_revision(revision):
    """Select the desktop server packet table."""
    if revision == 243:
        return ServerProt
    return ServerProt239


# These packets keep their 239 handlers. Movement has a revision-specific prefix.
_MOVEMENT_OPCODES = {ClientProt.MOVE_GAMECLICK[0], ClientProt.MOVE_MINIMAPCLICK[0]}
_CLIENT_DISPATCH_OPCODES = {
    newer[0]: older[0]
    for newer, older in (
        (ClientProt.MOVE_GAMECLICK, ClientProt239.MOVE_GAMECLICK),
        (ClientProt.MOVE_MINIMAPCLICK, ClientProt239.MOVE_MINIMAPCLICK),
        (ClientProt.MAP_BUILD_COMPLETE, ClientProt239.MAP_BUILD_COMPLETE),
        (ClientProt.IDLE, ClientProt239.IDLE),
        (ClientProt.NO_TIMEOUT, ClientProt239.NO_TIMEOUT),
        (ClientProt.MESSAGE_PUBLIC, ClientProt239.MESSAGE_PUBLIC),
        (ClientProt.MESSAGE_PRIVATE, ClientProt239.MESSAGE_PRIVATE),
        (ClientProt.FRIENDLIST_ADD, ClientProt239.FRIENDLIST_ADD),
        (ClientProt.FRIENDLIST_DEL, ClientProt239.FRIENDLIST_DEL),
        (ClientProt.IGNORELIST_ADD, ClientProt239.IGNORELIST_ADD),
        (ClientProt.IGNORELIST_DEL, ClientProt239.IGNORELIST_DEL),
        (ClientProt.SET_CHATFILTERSETTINGS, ClientProt239.SET_CHATFILTERSETTINGS),
        (ClientProt.CLIENT_CHEAT, ClientProt239.CLIENT_CHEAT),
        (ClientProt.IF_BUTTOND, ClientProt239.IF_BUTTOND),
        (ClientProt.IF_BUTTONT, ClientProt239.IF_BUTTONT),
        (ClientProt.RESUME_PAUSEBUTTON, ClientProt239.RESUME_PAUSEBUTTON),
        (ClientProt.IF_SCRIPT_TRIGGER, ClientProt239.IF_SCRIPT_TRIGGER),
        (ClientProt.TELEPORT, ClientProt239.TELEPORT),
        (ClientProt.SET_HEADING, ClientProt239.SET_HEADING),
        (ClientProt.WINDOW_STATUS, ClientProt239.WINDOW_STATUS),
        (ClientProt.CLOSE_MODAL, ClientProt239.CLOSE_MODAL),
        (ClientProt.IF_BUTTON, ClientProt239.IF_BUTTON),
        (ClientProt.IF_BUTTONX, ClientProt239.IF_BUTTONX),
        (ClientProt.IF_SUBOP, ClientProt239.IF_SUBOP),
        (ClientProt.RESUME_P_COUNTDIALOG, ClientProt239.RESUME_P_COUNTDIALOG),
        (ClientProt.RESUME_P_OBJDIALOG, ClientProt239.RESUME_P_OBJDIALOG),
        (ClientProt.RESUME_P_STRINGDIALOG, ClientProt239.RESUME_P_STRINGDIALOG),
        (ClientProt.CLICKWORLDMAP, ClientProt239.CLICKWORLDMAP),
        (ClientProt.EVENT_MOUSE_CLICK_V2, ClientProt239.EVENT_MOUSE_CLICK_V2),
        (ClientProt.EVENT_MOUSE_MOVE, ClientProt239.EVENT_MOUSE_MOVE),
    )
}


_CLIENT_LAYOUTS = {
    ClientProt.IF_BUTTOND[0]: (('4alt3', '2alt2', '4alt1', '2alt1', '2alt2', '2alt3'), ((2, '4alt1'), (5, '2alt1'), (4, '2alt3'), (0, '4'), (3, '2alt2'), (1, '2alt2'))),
    ClientProt.IF_BUTTONT[0]: (('2alt3', '4alt1', '2alt1', '4', '2', '2'), ((1, '4'), (2, '2alt2'), (4, '2alt3'), (0, '2alt1'), (5, '2alt2'), (3, '4alt2'))),
    ClientProt.RESUME_PAUSEBUTTON[0]: (('4alt1', '2alt3'), ((0, '4alt3'), (1, '2'))),
    ClientProt.IF_SCRIPT_TRIGGER[0]: (('2', '2alt2', '4alt3', '4alt2'), ((1, '2alt3'), (0, '2'), (2, '4alt1'), (3, '4alt1'))),
    ClientProt.TELEPORT[0]: (('2alt3', '2alt1', '4', '1'), ((2, '4'), (3, '1alt1'), (1, '2'), (0, '2alt2'))),
    ClientProt.SET_HEADING[0]: (('1alt3',), ((0, '1'),)),
}


def normalize_client_packet(opcode, payload):
    """Return the equivalent packet for a ported input handler."""
    dispatch_opcode = _CLIENT_DISPATCH_OPCODES.get(opcode)
    if dispatch_opcode is None:
        return None
    if opcode in _MOVEMENT_OPCODES and len(payload) >= 5:
        source = JagBuf(payload)
        x = source.g2()
        z = source.g2_alt3()
        key_combination = source.g1_alt1()
        target = JagBuf(capacity=6)
        target.p2_alt1(x)
        target.p2_alt1(z)
        target.p1_alt3(key_combination)
        payload = target.to_bytes() + payload[5:]
    elif opcode == ClientProt.CLICKWORLDMAP[0]:
        packed = JagBuf(payload).g4_alt3()
        payload = packed.to_bytes(4, "little", signed=True)
    elif opcode == ClientProt.EVENT_MOUSE_CLICK_V2[0]:
        source = JagBuf(payload)
        x = source.g2_alt1()
        y = source.g2_alt2()
        code = source.g1_alt1()
        packed = source.g2_alt2()
        target = JagBuf(capacity=8)
        target.p2_alt2(x)
        target.p2_alt3(packed)
        target.p2_alt2(y)
        target.p1_alt3(code)
        payload = target.to_bytes()
    elif opcode in _CLIENT_LAYOUTS:
        reader = JagBuf(payload)
        payload = _convert_layout(reader, _CLIENT_LAYOUTS[opcode]) + payload[reader.pos:]
    return dispatch_opcode, payload


# Layouts compared against RSProx desktop decoders 239 and 243.
_UNCHANGED_SERVER_LAYOUTS = (
    "CAM_RESET",
    "CAM_SHAKE",
    "CHAT_FILTER_SETTINGS_PRIVATECHAT",
    "FRIENDLIST_LOADED",
    "HIDELOCOPS",
    "HIDENPCOPS",
    "HIDEOBJOPS",
    "HINT_ARROW",
    "IF_CLOSESUB",
    "LOC_DEL",
    "LOGOUT",
    "MESSAGE_GAME",
    "MESSAGE_PRIVATE",
    "MESSAGE_PRIVATE_ECHO",
    "MINIMAP_TOGGLE",
    "RESET_ANIMS",
    "RESET_INTERACTION_MODE",
    "RUNCLIENTSCRIPT",
    "SET_ACTIVE_WORLD_V2",
    "SET_INTERACTION_MODE",
    "SET_MAP_FLAG_V2",
    "SYNTH_SOUND",
    "UPDATE_FRIENDLIST",
    "UPDATE_IGNORELIST",
    "UPDATE_INV_PARTIAL",
    "UPDATE_RUNENERGY",
    "UPDATE_RUNWEIGHT",
    "VARP_RESET",
    "VARP_SMALL",
)

# Source field order followed by destination (source field index, encoding).
_SERVER_LAYOUTS = {
    "CAM_LOOKAT_V3": (('1alt3', '1alt2', '2', '2alt3', '2', '1alt3'), ((3, '2'), (4, '2'), (2, '2'), (5, '1'), (1, '1alt1'), (0, '1alt1'))),
    "CAM_MOVETO_V3": (('2', '1', '1', '2alt2', '2alt1', '1alt1'), ((2, '1alt2'), (5, '1alt2'), (1, '1alt1'), (4, '2alt1'), (3, '2alt1'), (0, '2alt2'))),
    "CAM_UNLOCK": (('1',), ((0, '1alt2'),)),
    "CHAT_FILTER_SETTINGS": (('1alt1', '1alt3'), ((0, '1alt2'), (1, '1'))),
    "IF_MOVESUB": (('4alt1', '4'), ((0, '4'), (1, '4'))),
    "IF_OPENSUB": (('2alt3', '4alt3', '1'), ((0, '2'), (1, '4'), (2, '1alt3'))),
    "IF_OPENTOP": (('2alt2',), ((0, '2alt3'),)),
    "IF_SETANIM": (('4alt1', '2alt1'), ((0, '4'), (1, '2alt1'))),
    "IF_SETEVENTS_V2": (('2alt2', '4', '4alt2', '2', '4alt3'), ((2, '4alt2'), (3, '2alt2'), (4, '4alt1'), (0, '2alt1'), (1, '4alt1'))),
    "IF_SETHIDE": (('4alt3', '1alt1'), ((0, '4alt3'), (1, '1'))),
    "IF_SETNPCHEAD": (('4', '2alt3'), ((0, '4'), (1, '2'))),
    "IF_SETOBJECT": (('4alt2', '2alt2', '4'), ((2, '4alt3'), (0, '4alt1'), (1, '2alt2'))),
    "IF_SETPOSITION": (('2alt3', '4alt2', '2alt3'), ((2, '2alt1'), (1, '4alt1'), (0, '2alt3'))),
    "IF_SETTEXT": (('str', '4alt2'), ((1, '4'), (0, 'str'))),
    "MIDI_SONG_STOP": (('2alt3', '2alt3'), ((1, '2alt1'), (0, '2alt3'))),
    "MIDI_SONG_V2": (('2alt1', '2', '2alt3', '2', '2alt3'), ((2, '2alt1'), (4, '2alt3'), (0, '2alt3'), (3, '2alt3'), (1, '2alt2'))),
    "NPC_SPOTANIM_SPECIFIC": (('1alt1', '2', '2', '4alt2'), ((1, '2alt3'), (3, '4'), (2, '2'), (0, '1alt3'))),
    "PLAYER_SPOTANIM_SPECIFIC": (('2alt2', '4', '1alt3', '2'), ((2, '1alt3'), (0, '2alt1'), (1, '4alt3'), (3, '2alt1'))),
    "UPDATE_INV_STOPTRANSMIT": (('2alt2',), ((0, '2alt1'),)),
    "UPDATE_STAT_V2": (('1', '1', '1alt1', '4alt2'), ((2, '1alt3'), (3, '4'), (0, '1alt3'), (1, '1alt2'))),
    "UPDATE_ZONE_FULL_FOLLOWS": (('1alt3', '1alt2', '1'), ((0, '1alt2'), (1, '1alt1'), (2, '1alt2'))),
    "UPDATE_ZONE_PARTIAL_FOLLOWS": (('1alt1', '1', '1alt2'), ((2, '1alt1'), (1, '1alt1'), (0, '1alt3'))),
    "LOC_ANIM": (('1', '1alt3', '2alt3'), ((1, '1alt2'), (0, '1alt1'), (2, '2alt3'))),
    "MAP_ANIM": (('1', '2alt1', '2alt1', '1'), ((0, '1'), (1, '2alt3'), (3, '1alt2'), (2, '2alt1'))),
    "MAP_ANIM_SPECIFIC": (('1alt2', '2alt2', '3alt2', '2alt2'), ((2, '3alt3'), (0, '1'), (3, '2'), (1, '2alt3'))),
    "MIDI_JINGLE": (('3', '2alt3'), ((0, '3alt3'), (1, '2alt1'))),
    "OBJ_ADD_SPECIFIC": (('2', '2alt1', '2alt1', '1alt3', '1', '1alt2', '4alt2', '4alt3'), ((0, '2alt3'), (2, '2'), (4, '1alt2'), (5, '1alt2'), (7, '4'), (6, '4'), (3, '1alt1'), (1, '2'))),
    "OBJ_DEL_SPECIFIC": (('2alt2', '4', '4'), ((0, '2alt1'), (2, '4alt1'), (1, '4alt3'))),
    "PROJANIM_SPECIFIC_V4": (('2alt2', '2alt2', '2alt3', '2alt3', '1alt3', '4alt1', '2alt3', '2alt1', '4alt1', '3alt3', '3'), ((8, '4alt1'), (5, '4'), (4, '1alt1'), (10, '3alt2'), (0, '2'), (7, '2alt3'), (2, '2alt3'), (9, '3alt1'), (1, '2alt3'), (3, '2alt3'), (6, '2alt2'))),
    "VARP_LARGE": (('2alt2', '4alt1'), ((1, '4alt3'), (0, '2alt2'))),
}


_READ_FIELDS = {
    "1": JagBuf.g1, "1alt1": JagBuf.g1_alt1, "1alt2": JagBuf.g1_alt2, "1alt3": JagBuf.g1_alt3,
    "2": JagBuf.g2, "2alt1": JagBuf.g2_alt1, "2alt2": JagBuf.g2_alt2, "2alt3": JagBuf.g2_alt3,
    "3": JagBuf.g3, "3alt2": JagBuf.g3_alt2, "3alt3": JagBuf.g3_alt3,
    "4": JagBuf.g4, "4alt1": JagBuf.g4_alt1, "4alt2": JagBuf.g4_alt2, "4alt3": JagBuf.g4_alt3,
    "str": JagBuf.gjstr,
}
_WRITE_FIELDS = {
    "1": JagBuf.p1, "1alt1": JagBuf.p1_alt1, "1alt2": JagBuf.p1_alt2, "1alt3": JagBuf.p1_alt3,
    "2": JagBuf.p2, "2alt1": JagBuf.p2_alt1, "2alt2": JagBuf.p2_alt2, "2alt3": JagBuf.p2_alt3,
    "3": JagBuf.p3, "3alt1": JagBuf.p3_alt1, "3alt2": JagBuf.p3_alt2, "3alt3": JagBuf.p3_alt3,
    "4": JagBuf.p4, "4alt1": JagBuf.p4_alt1, "4alt2": JagBuf.p4_alt2, "4alt3": JagBuf.p4_alt3,
    "str": JagBuf.pjstr,
}
_SERVER_PACKETS = {
    getattr(ServerProt239, name): (getattr(ServerProt, name), _SERVER_LAYOUTS.get(name))
    for name in (*_UNCHANGED_SERVER_LAYOUTS, *_SERVER_LAYOUTS)
    if getattr(ServerProt239, name)[0] >= 0 and getattr(ServerProt, name)[0] >= 0
}

# Python_RS uses the older unversioned name for the unchanged V1 packet.
_SERVER_PACKETS[ServerProt239.UPDATE_STOCKMARKET_SLOT] = (ServerProt.UPDATE_STOCKMARKET_SLOT_V1, None)

logger = logging.getLogger("rsprox.protocol243")


class PacketWriter243(PacketWriter):
    """Routes revision 243 packets and converts supported legacy payload builders."""

    def __init__(self, isaac_cipher):
        super().__init__(isaac_cipher, revision=243)
        self._unsupported_packets = set()

    def send_raw(self, prot_tuple, payload, context=""):
        if isinstance(prot_tuple, ServerPacket):
            return super().send_raw(prot_tuple, payload, context)
        if prot_tuple == ServerProt239.UPDATE_ZONE_PARTIAL_ENCLOSED:
            target = ServerProt.UPDATE_ZONE_PARTIAL_ENCLOSED
            return super().send_raw(target, _convert_zone_partial_enclosed(payload), context)
        if prot_tuple == ServerProt239.UPDATE_INV_FULL:
            return super().send_raw(ServerProt.UPDATE_INV_FULL, _convert_inventory(payload), context)
        target = _SERVER_PACKETS.get(prot_tuple)
        if target is None:
            if prot_tuple not in self._unsupported_packets:
                logger.warning("Revision 243 packet %s is unported (%s)", prot_tuple[0], context)
                self._unsupported_packets.add(prot_tuple)
            return b""
        wire_prot, layout = target
        if layout is not None:
            reader = JagBuf(payload)
            converted = _convert_layout(reader, layout)
            if reader.pos != len(payload):
                raise ValueError(f"Unexpected bytes in {context} payload")
            payload = converted
        return super().send_raw(wire_prot, payload, context)


def _convert_inventory(payload):
    source = JagBuf(payload)
    source.pos = 6
    count = source.g2()
    target = JagBuf(capacity=len(payload) + 1)
    target.pdata(payload[:8])
    for _ in range(count):
        quantity = source.g1_alt3()
        target.p1_alt2(quantity)
        if quantity == 255:
            target.p4(source.g4_alt3())
        target.p2_alt3(source.g2_alt1())
    if source.pos != len(payload):
        raise ValueError("Unexpected bytes in inventory payload")
    return target.to_bytes()


def _convert_layout(reader, layout):
    source, destination = layout
    fields = [_READ_FIELDS[encoding](reader) for encoding in source]
    writer = JagBuf(capacity=32)
    for index, encoding in destination:
        _WRITE_FIELDS[encoding](writer, fields[index])
    return writer.to_bytes()


def _convert_zone_partial_enclosed(payload):
    # The enclosed zone producer emits SOUND_AREA using nested index 14 in 239.
    # In 243 SOUND_AREA has index 15 and the zone header also changes.
    source = JagBuf(payload)
    level = source.g1_alt2()
    zone_z = source.g1_alt1()
    zone_x = source.g1_alt1()
    target = JagBuf(capacity=len(payload) + 1)
    target.p1_alt2(zone_z)
    target.p1_alt2(zone_x)
    target.p1(level)
    while source.pos < len(payload):
        opcode = source.g1()
        if opcode != 14:
            raise ValueError(f"Unported nested zone opcode {opcode}")
        target.p1(15)
        target.pdata(_convert_layout(source, _SOUND_AREA_LAYOUT))
    return target.to_bytes()


_SOUND_AREA_LAYOUT = (('1alt3', '1alt2', '1', '1alt2', '1alt1', '2'), ((5, '2alt2'), (1, '1alt1'), (4, '1alt1'), (2, '1alt3'), (0, '1'), (3, '1')))
