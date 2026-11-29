"""
OSRS Rev 239 Protocol Definitions - ported from RSProt (blurite/rsprot).

Source: protocol/osrs-239/ in https://github.com/blurite/rsprot
Licence: MIT (RSProt)

Based on protocol_defs_r237_v2.py. Changes for rev 239:
  - All opcode numbers updated to rev 239 values
  - REMOVED: REBUILD_NORMAL_V1, REBUILD_REGION_V1, REBUILD_WORLDENTITY_V3,
             IF_SETMODEL_V1, ZBUF (server side)
  - REMOVED: All *_V1 client opcodes for OPNPC/OPLOC/OPOBJ,
             EVENT_NATIVE_MOUSE_CLICK_V1/V2 (client side)
  - ADDED:   AMBIENCE_START/STOP, CAM_LOOKAT_V3, CAM_LOOKAT_CYCLES,
             CAM_MOVETO_V3, CAM_MOVETO_CYCLES_V3, CAM_MOVETO_ARC_V3,
             CAM_ROTATETO_COORDINATE_V3, CAM_SKYBOX, CAM_TARGET_V4,
             CAM_UNLOCK, GROUP_FULL/VAR/VAR_INT/VAR_LONG (server side)
  - ADDED:   EVENT_MOUSE_CLICK_V2 (client side)
  - CHANGED: REBUILD_NORMAL_V2 no longer sends XTEA keys inline
             (worldArea=p2Alt1, zoneZ=p2Alt2, zoneX=p2Alt2, NO key block)
  - CHANGED: encode_rebuild_login_v2 replaces encode_rebuild_login_v1

  Everything else (JagBuf, PacketWriter, PacketReader, GPI init,
  NPC info) is structurally identical - only the opcode→number
  mappings change.

  PlayerInfoState + build_tick_packets moved to net/player_info.py
  (audit move #4); PlayerRegistry moved from api/player/ to
  net/player_registry.py.
"""

import struct
import logging

logger = logging.getLogger("rsprox.gameserver")

# ---------------------------------------------------------------------------
# Size constants (from net.rsprot.protocol.Prot)
# ---------------------------------------------------------------------------
VAR_BYTE = -1
VAR_SHORT = -2

# PlayerInfo constants (from PlayerInfo.kt companion object)
PROTOCOL_CAPACITY = 2048    # max player slots (indices 1..2047)
WAS_STATIONARY = 0x1        # bit 0 - set after tick if player was stationary
IS_STATIONARY = 0x2         # bit 1 - set during tick for stationary players


# ===================================================================
#  SERVER PROT - server→client opcodes
#  Source: GameServerProtId.kt + GameServerProt.kt (osrs-239-desktop)
# ===================================================================

class ServerProt:
    IF_RESYNC_V2          = (25, VAR_SHORT)
    IF_OPENTOP            = (96, 2)
    IF_OPENSUB            = (7, 7)
    IF_CLOSESUB           = (23, 4)
    IF_MOVESUB            = (123, 8)
    IF_CLEARINV           = (94, 4)
    IF_SETEVENTS_V2       = (108, 16)
    IF_SETPOSITION        = (102, 8)
    IF_SETSCROLLPOS       = (82, 6)
    IF_SETROTATESPEED     = (14, 8)
    IF_SETTEXT            = (80, VAR_SHORT)
    IF_SETHIDE            = (63, 5)
    IF_SETANGLE           = (17, 10)
    IF_SETOBJECT          = (106, 10)
    IF_SETCOLOUR          = (55, 6)
    IF_SETANIM            = (59, 6)
    IF_SETNPCHEAD         = (84, 6)
    IF_SETNPCHEAD_ACTIVE  = (89, 6)
    IF_SETPLAYERHEAD      = (120, 4)
    IF_SETMODEL_V2        = (142, 8)
    IF_SETPLAYERMODEL_BASECOLOUR = (16, 6)
    IF_SETPLAYERMODEL_BODYTYPE   = (100, 5)
    IF_SETPLAYERMODEL_OBJ        = (98, 8)
    IF_SETPLAYERMODEL_SELF       = (121, 5)
    MIDI_SONG_V2          = (35, 10)
    MIDI_SONG_WITHSECONDARY = (99, 12)
    MIDI_SWAP             = (107, 8)
    MIDI_SONG_STOP        = (0, 4)
    MIDI_JINGLE           = (118, 5)
    SYNTH_SOUND           = (77, 5)
    AMBIENCE_START        = (145, 3)
    AMBIENCE_STOP         = (138, 1)
    UPDATE_ZONE_FULL_FOLLOWS    = (54, 3)
    UPDATE_ZONE_PARTIAL_FOLLOWS = (9, 3)
    UPDATE_ZONE_PARTIAL_ENCLOSED = (105, VAR_SHORT)
    LOC_ADD_CHANGE_V2 = (33, VAR_SHORT)
    LOC_DEL           = (10, 2)
    LOC_ANIM          = (110, 4)
    LOC_MERGE         = (34, 14)
    MAP_ANIM          = (86, 6)
    SOUND_AREA        = (32, 7)
    PROJANIM_SPECIFIC_V4      = (48, 27)
    MAP_ANIM_SPECIFIC         = (90, 8)
    LOC_ANIM_SPECIFIC         = (30, 6)
    NPC_HEADICON_SPECIFIC     = (4, 9)
    NPC_SPOTANIM_SPECIFIC     = (101, 9)
    NPC_ANIM_SPECIFIC         = (20, 5)
    ANIM_SPECIFIC             = (119, 3)
    PLAYER_SPOTANIM_SPECIFIC  = (72, 9)
    OBJ_ADD_SPECIFIC          = (78, 17)
    OBJ_DEL_SPECIFIC          = (41, 10)
    OBJ_ENABLED_OPS_SPECIFIC  = (70, 7)
    OBJ_UNCUSTOMISE_SPECIFIC  = (104, 10)
    OBJ_COUNT_SPECIFIC        = (13, 14)
    OBJ_CUSTOMISE_SPECIFIC    = (52, 20)
    PLAYER_INFO           = (28, VAR_SHORT)
    NPC_INFO_SMALL_V5     = (85, VAR_SHORT)
    NPC_INFO_LARGE_V5     = (2, VAR_SHORT)
    SET_NPC_UPDATE_ORIGIN = (116, 2)
    SET_ACTIVE_WORLD_V2    = (47, 3)
    WORLDENTITY_INFO_V7    = (122, VAR_SHORT)
    # V1 removed in 239 - only V2 remains
    REBUILD_NORMAL_V2      = (49, VAR_SHORT)
    REBUILD_REGION_V2      = (125, VAR_SHORT)
    REBUILD_WORLDENTITY_V4 = (109, VAR_SHORT)
    VARP_SMALL  = (97, 3)
    VARP_LARGE  = (12, 6)
    VARP_RESET  = (44, 0)
    VARP_SYNC   = (76, 0)
    CAM_SHAKE                  = (103, 4)
    CAM_RESET                  = (3, 0)
    CAM_SMOOTHRESET            = (29, 4)
    CAM_MOVETO_V2              = (146, 8)
    CAM_MOVETO_V3              = (147, 9)
    CAM_MOVETO_CYCLES_V2       = (134, 10)
    CAM_MOVETO_CYCLES_V3       = (130, 11)
    CAM_MOVETO_ARC_V2          = (129, 14)
    CAM_MOVETO_ARC_V3          = (128, 15)
    CAM_LOOKAT_V2              = (139, 8)
    CAM_LOOKAT_V3              = (144, 9)
    CAM_LOOKAT_CYCLES          = (137, 10)
    CAM_ROTATETO_COORDINATE_V2 = (141, 9)
    CAM_ROTATETO_COORDINATE_V3 = (148, 11)
    CAM_ROTATEBY               = (51, 7)
    CAM_ROTATETO               = (40, 7)
    CAM_MODE                   = (38, 1)
    CAM_TARGET_V3              = (1, 5)
    CAM_TARGET_V4              = (87, 5)
    OCULUS_SYNC                = (65, 4)
    CAM_UNLOCK                 = (131, 1)
    CAM_SKYBOX                 = (135, 4)
    GROUP_FULL                 = (132, VAR_SHORT)
    GROUP_VAR                  = (136, VAR_SHORT)
    GROUP_VAR_INT              = (140, 9)
    GROUP_VAR_LONG             = (133, 13)
    UPDATE_INV_FULL         = (22, VAR_SHORT)
    UPDATE_INV_PARTIAL      = (18, VAR_SHORT)
    UPDATE_INV_STOPTRANSMIT = (45, 2)
    MESSAGE_PRIVATE       = (19, VAR_SHORT)
    MESSAGE_PRIVATE_ECHO  = (15, VAR_SHORT)
    FRIENDLIST_LOADED     = (36, 0)
    UPDATE_FRIENDLIST     = (111, VAR_SHORT)
    UPDATE_IGNORELIST     = (42, VAR_SHORT)
    UPDATE_FRIENDCHAT_CHANNEL_FULL_V2      = (27, VAR_SHORT)
    UPDATE_FRIENDCHAT_CHANNEL_SINGLEUSER   = (112, VAR_BYTE)
    MESSAGE_FRIENDCHANNEL                  = (61, VAR_BYTE)
    VARCLAN             = (11, VAR_BYTE)
    VARCLAN_ENABLE      = (88, 0)
    VARCLAN_DISABLE     = (60, 0)
    CLANCHANNEL_FULL    = (69, VAR_SHORT)
    CLANCHANNEL_DELTA   = (95, VAR_SHORT)
    CLANSETTINGS_FULL   = (81, VAR_SHORT)
    CLANSETTINGS_DELTA  = (71, VAR_SHORT)
    MESSAGE_CLANCHANNEL        = (127, VAR_BYTE)
    MESSAGE_CLANCHANNEL_SYSTEM = (62, VAR_BYTE)
    LOGOUT             = (57, 0)
    LOGOUT_WITHREASON  = (58, 1)
    LOGOUT_TRANSFER    = (91, VAR_BYTE)
    UPDATE_RUNWEIGHT   = (31, 2)
    UPDATE_RUNENERGY   = (64, 2)
    SET_MAP_FLAG_V2    = (143, 4)
    SET_PLAYER_OP      = (6, VAR_BYTE)
    UPDATE_STAT_V2     = (46, 7)
    RUNCLIENTSCRIPT       = (114, VAR_SHORT)
    TRIGGER_ONDIALOGABORT = (117, 0)
    MESSAGE_GAME          = (74, VAR_BYTE)
    CHAT_FILTER_SETTINGS  = (124, 2)
    CHAT_FILTER_SETTINGS_PRIVATECHAT = (5, 1)
    UPDATE_TRADINGPOST    = (56, VAR_SHORT)
    UPDATE_STOCKMARKET_SLOT = (53, 20)
    ACCOUNT_FLAGS         = (68, 8)
    HINT_ARROW            = (50, 6)
    RESET_ANIMS           = (92, 0)
    UPDATE_REBOOT_TIMER_V2 = (37, VAR_BYTE)
    SET_HEATMAP_ENABLED   = (26, 1)
    MINIMAP_TOGGLE        = (43, 1)
    SERVER_TICK_END       = (83, 0)
    HIDENPCOPS            = (75, 1)
    HIDEOBJOPS            = (73, 1)
    HIDELOCOPS            = (21, 1)
    SET_INTERACTION_MODE  = (79, 4)
    RESET_INTERACTION_MODE = (66, 2)
    URL_OPEN            = (39, VAR_SHORT)
    SITE_SETTINGS       = (67, VAR_BYTE)
    UPDATE_UID192       = (113, 28)
    REFLECTION_CHECKER  = (8, VAR_SHORT)
    SEND_PING           = (115, 8)
    HISCORE_REPLY       = (126, VAR_SHORT)
    PACKET_GROUP_START  = (93, 2)
    UNKNOWN_STRING      = (24, VAR_BYTE)

    @classmethod
    def get_size_by_opcode(cls):
        return {v[0]: v[1] for k, v in vars(cls).items()
                if isinstance(v, tuple) and len(v) == 2 and v[0] >= 0}


# ===================================================================
#  CLIENT PROT - client→server opcodes
#  Source: GameClientProtId.kt + GameClientProt.kt (osrs-239-desktop)
#
#  V1 variants removed in 239 (OPNPC*_V1, OPLOC*_V1, OPOBJ*_V1,
#  EVENT_NATIVE_MOUSE_CLICK_V1/V2 all gone)
# ===================================================================

class ClientProt:
    IF_BUTTON        = (51, 4)
    IF_BUTTONX       = (47, 9)
    IF_SUBOP         = (40, 10)
    IF_BUTTOND       = (48, 16)
    IF_BUTTONT       = (27, 16)
    IF_SCRIPT_TRIGGER = (56, VAR_SHORT)
    OPNPC1_V2 = (102, 4)
    OPNPC2_V2 = (13, 4)
    OPNPC3_V2 = (19, 4)
    OPNPC4_V2 = (45, 4)
    OPNPC5_V2 = (85, 4)
    OPNPC6    = (0, 2)
    OPNPCT    = (86, 11)
    OPNPCU    = (23, 11)
    OPLOC1_V2 = (73, 8)
    OPLOC2_V2 = (103, 8)
    OPLOC3_V2 = (104, 8)
    OPLOC4_V2 = (15, 8)
    OPLOC5_V2 = (116, 8)
    OPLOC6    = (78, 2)
    OPLOCT    = (62, 15)
    OPLOCU    = (52, 15)
    OPOBJ1_V2 = (46, 8)
    OPOBJ2_V2 = (74, 8)
    OPOBJ3_V2 = (7, 8)
    OPOBJ4_V2 = (31, 8)
    OPOBJ5_V2 = (43, 8)
    OPOBJ6    = (58, 6)
    OPOBJT    = (76, 15)
    OPOBJU    = (113, 15)
    OPPLAYER1 = (93, 3); OPPLAYER2 = (3, 3); OPPLAYER3 = (92, 3)
    OPPLAYER4 = (37, 3); OPPLAYER5 = (57, 3); OPPLAYER6 = (70, 3)
    OPPLAYER7 = (22, 3); OPPLAYER8 = (53, 3)
    OPPLAYERT = (79, 11); OPPLAYERU = (87, 11)
    OPWORLDENTITY1 = (14, 3); OPWORLDENTITY2 = (80, 3)
    OPWORLDENTITY3 = (100, 3); OPWORLDENTITY4 = (83, 3)
    OPWORLDENTITY5 = (106, 3); OPWORLDENTITY6 = (98, 2)
    OPWORLDENTITYT = (72, 11); OPWORLDENTITYU = (90, 11)
    EVENT_APPLET_FOCUS      = (29, 1)
    EVENT_CAMERA_POSITION   = (8, 4)
    EVENT_KEYBOARD          = (54, VAR_SHORT)
    EVENT_MOUSE_SCROLL      = (16, 2)
    EVENT_MOUSE_MOVE        = (110, VAR_BYTE)
    EVENT_NATIVE_MOUSE_MOVE = (6, VAR_BYTE)
    EVENT_MOUSE_CLICK_V1    = (66, 6)
    EVENT_MOUSE_CLICK_V2    = (35, 7)
    RESUME_PAUSEBUTTON        = (115, 6)
    RESUME_P_NAMEDIALOG       = (26, VAR_BYTE)
    RESUME_P_STRINGDIALOG     = (64, VAR_BYTE)
    RESUME_P_COUNTDIALOG      = (75, 4)
    RESUME_P_COUNTDIALOG_LONG = (63, 8)
    RESUME_P_OBJDIALOG        = (32, 2)
    FRIENDCHAT_KICK       = (101, VAR_BYTE)
    FRIENDCHAT_SETRANK    = (55, VAR_BYTE)
    FRIENDCHAT_JOIN_LEAVE = (20, VAR_BYTE)
    CLANCHANNEL_FULL_REQUEST  = (112, 1)
    CLANSETTINGS_FULL_REQUEST = (2, 1)
    CLANCHANNEL_KICKUSER      = (38, VAR_BYTE)
    AFFINEDCLANSETTINGS_ADDBANNED_FROMCHANNEL = (84, VAR_BYTE)
    AFFINEDCLANSETTINGS_SETMUTED_FROMCHANNEL  = (96, VAR_BYTE)
    FRIENDLIST_ADD  = (28, VAR_BYTE); FRIENDLIST_DEL = (65, VAR_BYTE)
    IGNORELIST_ADD  = (82, VAR_BYTE); IGNORELIST_DEL = (9, VAR_BYTE)
    MESSAGE_PUBLIC  = (69, VAR_BYTE); MESSAGE_PRIVATE = (111, VAR_SHORT)
    MOVE_GAMECLICK    = (114, VAR_BYTE)
    MOVE_MINIMAPCLICK = (67, VAR_BYTE)
    CLIENT_CHEAT           = (34, VAR_BYTE)
    SET_CHATFILTERSETTINGS = (59, 3)
    CLICKWORLDMAP   = (99, 4)
    EXIT_FREECAM    = (5, 0)
    CLOSE_MODAL     = (95, 0)
    TELEPORT        = (50, 9)
    BUG_REPORT      = (108, VAR_SHORT)
    SEND_SNAPSHOT   = (60, VAR_BYTE)
    HISCORE_REQUEST = (17, VAR_BYTE)
    IF_CRMVIEW_OP   = (91, 22)
    UPDATE_PLAYER_MODEL_V2 = (77, 26)
    SET_HEADING     = (44, 1)
    CONNECTION_TELEMETRY   = (97, VAR_BYTE)
    SEND_PING_REPLY        = (1, 10)
    DETECT_MODIFIED_CLIENT = (33, 4)
    REFLECTION_CHECK_REPLY = (12, VAR_BYTE)
    NO_TIMEOUT             = (89, 0)
    IDLE                   = (4, 0)
    MAP_BUILD_COMPLETE     = (24, 0)
    MEMBERSHIP_PROMOTION_ELIGIBILITY = (61, 2)
    SOUND_JINGLEEND = (39, 4)
    WINDOW_STATUS   = (10, 5)
    RSEVEN_STATUS   = (105, 1)

    @classmethod
    def get_size_by_opcode(cls):
        return {v[0]: v[1] for k, v in vars(cls).items()
                if isinstance(v, tuple) and len(v) == 2 and v[0] >= 0}


# ===================================================================
#  JAGEX BUFFER - obfuscated read/write + bit access
#  Source: buffer/extensions/JagexByteBufExtensions.kt
#  (encoding logic is revision-independent)
# ===================================================================

class JagBuf:
    def __init__(self, data=None, capacity=4096):
        if data is not None:
            self.data = bytearray(data)
        else:
            self.data = bytearray(capacity)
        self.pos = 0
        self.bit_pos = 0

    def _ensure(self, n):
        while self.pos + n >= len(self.data):
            self.data.extend(b'\x00' * max(1024, n))

    def p1(self, value):
        self._ensure(1)
        self.data[self.pos] = value & 0xFF
        self.pos += 1

    def p2(self, value):
        self._ensure(2)
        self.data[self.pos] = (value >> 8) & 0xFF
        self.data[self.pos + 1] = value & 0xFF
        self.pos += 2

    def p4(self, value):
        self._ensure(4)
        struct.pack_into(">i", self.data, self.pos, value)
        self.pos += 4

    def p3(self, value):
        """Big-endian 24-bit medium (rsprot p3 = writeMedium)."""
        self._ensure(3)
        self.data[self.pos]     = (value >> 16) & 0xFF
        self.data[self.pos + 1] = (value >> 8) & 0xFF
        self.data[self.pos + 2] = value & 0xFF
        self.pos += 3

    def p3_alt1(self, value):
        """Little-endian 24-bit medium."""
        self.p1(value)
        self.p1(value >> 8)
        self.p1(value >> 16)

    def p3_alt3(self, value):
        """RSProt p3Alt3 (JagexByteBufExtensions.kt:311): byte order
        [8, 16, 0] - middle, high, low."""
        self._ensure(3)
        self.data[self.pos]     = (value >> 8) & 0xFF
        self.data[self.pos + 1] = (value >> 16) & 0xFF
        self.data[self.pos + 2] = value & 0xFF
        self.pos += 3

    def p3_alt2(self, value):
        """RSProt p3Alt2 (JagexByteBufExtensions.kt): byte order
        [16, 0, 8] - high, low, mid."""
        self._ensure(3)
        self.data[self.pos]     = (value >> 16) & 0xFF
        self.data[self.pos + 1] = value & 0xFF
        self.data[self.pos + 2] = (value >> 8) & 0xFF
        self.pos += 3

    def p2_alt1(self, value):
        """Little-endian short."""
        self._ensure(2)
        self.data[self.pos] = value & 0xFF
        self.data[self.pos + 1] = (value >> 8) & 0xFF
        self.pos += 2

    def p2_alt2(self, value):
        """Big-endian short, low byte + 128."""
        self._ensure(2)
        self.data[self.pos] = (value >> 8) & 0xFF
        self.data[self.pos + 1] = (value + 128) & 0xFF
        self.pos += 2

    def p2_alt3(self, value):
        """Little-endian short, low byte + 128."""
        self._ensure(2)
        self.data[self.pos] = (value + 128) & 0xFF
        self.data[self.pos + 1] = (value >> 8) & 0xFF
        self.pos += 2

    def p1_alt3(self, value):
        """Write (128 - value) & 0xFF. RSProt: p1Alt3."""
        self._ensure(1)
        self.data[self.pos] = (128 - value) & 0xFF
        self.pos += 1

    def p1_alt1(self, value):
        """Write (value + 128) & 0xFF. RSProt: p1Alt1."""
        self._ensure(1)
        self.data[self.pos] = (value + 128) & 0xFF
        self.pos += 1

    def pdata(self, src: bytes):
        """Write raw bytes verbatim. RSProt: pdata."""
        self._ensure(len(src))
        self.data[self.pos:self.pos + len(src)] = src
        self.pos += len(src)

    def pdata_alt2(self, src: bytes):
        """Write each byte as (byte + 128) & 0xFF. RSProt: pdataAlt2."""
        self._ensure(len(src))
        for b in src:
            self.data[self.pos] = (b + 128) & 0xFF
            self.pos += 1

    def pjstr(self, s: str):
        """Write a null-terminated string (ISO-8859-1). RSProt: pjstr."""
        encoded = s.encode("latin-1")
        self._ensure(len(encoded) + 1)
        for b in encoded:
            self.data[self.pos] = b
            self.pos += 1
        self.data[self.pos] = 0
        self.pos += 1

    def p4_alt2(self, value):
        """RSProt p4Alt2: byte order [8, 0, 24, 16]."""
        self._ensure(4)
        self.data[self.pos]     = (value >> 8) & 0xFF
        self.data[self.pos + 1] = value & 0xFF
        self.data[self.pos + 2] = (value >> 24) & 0xFF
        self.data[self.pos + 3] = (value >> 16) & 0xFF
        self.pos += 4

    def p4_alt3(self, value):
        """RSProt p4Alt3: byte order [16, 24, 0, 8]."""
        self._ensure(4)
        self.data[self.pos]     = (value >> 16) & 0xFF
        self.data[self.pos + 1] = (value >> 24) & 0xFF
        self.data[self.pos + 2] = value & 0xFF
        self.data[self.pos + 3] = (value >> 8) & 0xFF
        self.pos += 4

    def p4_alt1(self, value):
        """RSProt p4Alt1: little-endian int32 (writeIntLE)."""
        self._ensure(4)
        struct.pack_into("<i", self.data, self.pos, value)
        self.pos += 4

    def p1_alt2(self, value):
        """RSProt p1Alt2: write (-value) & 0xFF (negated byte)."""
        self._ensure(1)
        self.data[self.pos] = (-value) & 0xFF
        self.pos += 1

    def pboolean(self, value: bool):
        """RSProt pboolean: 1 if True, 0 if False."""
        self.p1(1 if value else 0)

    def p_smart_1or2(self, value):
        """RSProt pSmart1or2: 1 byte if 0..0x7F, else 2 bytes with 0x8000 flag."""
        if 0 <= value <= 0x7F:
            self.p1(value)
        elif 0 <= value <= 0x7FFF:
            self.p2(0x8000 | value)
        else:
            raise ValueError(f"Smart1or2 value out of range: {value}")

    def p_smart_2or4_null(self, value):
        """RSProt pSmart2or4null (JagexByteBufExtensions.kt): -1 -> p2(0x7FFF);
        0..32766 -> p2(value); >= 32767 -> p4 with the top bit set (writeInt
        then +0x80 on the leading byte). Used by the FACE_PATHINGENTITY
        extended-info blocks for the target entity index."""
        if value == -1:
            self.p2(0x7FFF)
        elif 0 <= value < 0x7FFF:
            self.p2(value)
        elif value >= 0x7FFF:
            self.p2(0x8000 | (value >> 16))     # top short with the flag bit
            self.p2(value & 0xFFFF)             # == p4(value | 0x80000000)
        else:
            raise ValueError(f"Smart2or4null value out of range: {value}")

    def init_bit_access(self):
        self.bit_pos = self.pos * 8

    def p_bits(self, count, value):
        byte_pos = self.bit_pos >> 3
        needed = byte_pos + ((count + 7) >> 3) + 1
        while needed >= len(self.data):
            self.data.extend(b'\x00' * 1024)
        self.bit_pos += count
        remaining = count
        bp = (self.bit_pos - count) >> 3
        bo = 8 - ((self.bit_pos - count) & 7)
        while remaining > 0:
            if remaining >= bo:
                mask = (1 << bo) - 1
                self.data[bp] = (self.data[bp] & ~mask) | ((value >> (remaining - bo)) & mask)
                self.data[bp] &= 0xFF
                remaining -= bo
                bp += 1
                bo = 8
            else:
                shift = bo - remaining
                mask = ((1 << remaining) - 1) << shift
                self.data[bp] = (self.data[bp] & ~mask) | ((value & ((1 << remaining) - 1)) << shift)
                self.data[bp] &= 0xFF
                remaining = 0

    def finish_bit_access(self):
        self.pos = (self.bit_pos + 7) >> 3

    def to_bytes(self):
        return bytes(self.data[:self.pos])

    # --- Read (g) methods - for decoding client→server packets ---

    def g1(self):
        """Read unsigned byte."""
        val = self.data[self.pos]
        self.pos += 1
        return val

    def g1s(self):
        """Read signed byte."""
        val = self.data[self.pos]
        self.pos += 1
        return val - 256 if val >= 128 else val

    def g1_alt1(self):
        """RSProt g1Alt1: (byte - 128) & 0xFF."""
        val = (self.data[self.pos] - 128) & 0xFF
        self.pos += 1
        return val

    def g1_alt2(self):
        """RSProt g1Alt2: (-byte) & 0xFF (negated)."""
        val = (-self.data[self.pos]) & 0xFF
        self.pos += 1
        return val

    def g1_alt3(self):
        """RSProt g1Alt3: (128 - byte) & 0xFF."""
        val = (128 - struct.unpack_from("b", self.data, self.pos)[0]) & 0xFF
        self.pos += 1
        return val

    def g2(self):
        """Read unsigned big-endian short."""
        val = struct.unpack_from(">H", self.data, self.pos)[0]
        self.pos += 2
        return val

    def g2s(self):
        """Read signed big-endian short."""
        val = struct.unpack_from(">h", self.data, self.pos)[0]
        self.pos += 2
        return val

    def g2_alt1(self):
        """RSProt g2Alt1: little-endian unsigned short."""
        val = struct.unpack_from("<H", self.data, self.pos)[0]
        self.pos += 2
        return val

    def g2_alt2(self):
        """RSProt g2Alt2: big-endian, low byte - 128."""
        raw = struct.unpack_from(">H", self.data, self.pos)[0]
        self.pos += 2
        return (raw & 0xFF00) | ((raw & 0xFF) - 128) & 0xFF

    def g2_alt3(self):
        """RSProt g2Alt3: little-endian, high byte - 128."""
        raw = struct.unpack_from(">H", self.data, self.pos)[0]
        self.pos += 2
        return (((raw >> 8) - 128) & 0xFF) | ((raw & 0xFF) << 8)

    def g3(self):
        return (self.g1() << 16) | (self.g1() << 8) | self.g1()

    def g3_alt2(self):
        return (self.g1() << 16) | self.g1() | (self.g1() << 8)

    def g3_alt3(self):
        return (self.g1() << 8) | (self.g1() << 16) | self.g1()

    def g4(self):
        """Read signed big-endian int32."""
        val = struct.unpack_from(">i", self.data, self.pos)[0]
        self.pos += 4
        return val

    def g4_alt1(self):
        """RSProt g4Alt1: little-endian int32 (readIntLE)."""
        val = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return val

    def g4_alt2(self):
        """RSProt g4Alt2: byte order [8, 0, 24, 16]."""
        d = self.data
        p = self.pos
        val = ((d[p] & 0xFF) << 8) | (d[p+1] & 0xFF) | ((d[p+2] & 0xFF) << 24) | ((d[p+3] & 0xFF) << 16)
        self.pos += 4
        # Sign extend
        if val >= 0x80000000:
            val -= 0x100000000
        return val

    def g4_alt3(self):
        """RSProt g4Alt3: byte order [16, 24, 0, 8]."""
        d = self.data
        p = self.pos
        val = ((d[p] & 0xFF) << 16) | ((d[p+1] & 0xFF) << 24) | (d[p+2] & 0xFF) | ((d[p+3] & 0xFF) << 8)
        self.pos += 4
        if val >= 0x80000000:
            val -= 0x100000000
        return val

    def gjstr(self):
        """Read null-terminated string (ISO-8859-1)."""
        end = self.data.index(0, self.pos)
        val = self.data[self.pos:end].decode("latin-1")
        self.pos = end + 1
        return val


# ===================================================================
#  PACKET WRITER - ISAAC-encrypted server→client headers
#  Source: OutgoingMessageEncoder.kt :: pSmart1Or2Enc()
# ===================================================================

class PacketWriter:
    def __init__(self, isaac_cipher, *, revision=239):
        self.cipher = isaac_cipher
        self.revision = revision
        self.packet_count = 0   # every packet through this writer, in order
        self.byte_offset = 0    # cumulative bytes this writer has produced

    def write_packet(self, opcode, size_type, payload, context: str = ""):
        # Size-class guard: a VAR_BYTE length prefix is ONE byte - a
        # payload over 255 wraps the prefix (306 & 0xFF = 50), the
        # client reads the wrong frame length, and every packet after
        # it misparses (permanent ISAAC/stream desync: interactions
        # dead, eventual crash + GAMERECONNECT). Fail loudly instead.
        if size_type == VAR_BYTE and len(payload) > 0xFF:
            raise ValueError(
                f"VAR_BYTE packet opcode={opcode}"
                f"{f' ({context})' if context else ''} payload is "
                f"{len(payload)}B - max 255. Split or shorten it.")
        if size_type == VAR_SHORT and len(payload) > 0xFFFF:
            raise ValueError(
                f"VAR_SHORT packet opcode={opcode}"
                f"{f' ({context})' if context else ''} payload is "
                f"{len(payload)}B - max 65535.")
        if size_type >= 0 and len(payload) != size_type:
            raise ValueError(
                f"Fixed-size packet opcode={opcode}"
                f"{f' ({context})' if context else ''} expects "
                f"{size_type}B, got {len(payload)}B.")
        buf = bytearray()
        call_start = getattr(self.cipher, "call_count", None)
        if opcode < 0x80:
            buf.append((opcode + self.cipher.next_int()) & 0xFF)
        else:
            buf.append((((opcode >> 8) | 0x80) + self.cipher.next_int()) & 0xFF)
            buf.append(((opcode & 0xFF) + self.cipher.next_int()) & 0xFF)
        if size_type == VAR_BYTE:
            buf.append(len(payload) & 0xFF)
        elif size_type == VAR_SHORT:
            buf.extend(struct.pack(">H", len(payload)))
        buf.extend(payload)

        self.packet_count += 1
        start_offset = self.byte_offset
        self.byte_offset += len(buf)
        call_end = getattr(self.cipher, "call_count", None)
        isaac_range = (
            f"#{call_start+1}..#{call_end}" if call_start is not None and call_end != call_start
            else f"#{call_end}" if call_end is not None else "?"
        )
        logger.info(
            f"[PKT #{self.packet_count}] opcode={opcode}"
            f"{f' ({context})' if context else ''} "
            f"isaac_call={isaac_range} "
            f"bytes={start_offset}..{self.byte_offset} "
            f"len={len(buf)} hex={bytes(buf).hex()}"
        )
        return bytes(buf)

    def send_raw(self, prot_tuple, payload, context: str = ""):
        opcode, size_type = prot_tuple
        return self.write_packet(opcode, size_type, payload, context=context)


# ===================================================================
#  PACKET READER - ISAAC-decrypted client→server with TCP reassembly
# ===================================================================

class PacketReader:
    def __init__(self, isaac_cipher, client_prot=ClientProt):
        self.cipher = isaac_cipher
        self._size_table = client_prot.get_size_by_opcode()
        self._buffer = bytearray()
        self._pending_opcode = None

    def feed(self, data):
        """Add raw bytes from a TCP read. Call decode_next() to get packets."""
        self._buffer.extend(data)

    def decode_next(self):
        if len(self._buffer) == 0:
            return None
        if self._pending_opcode is None:
            raw_byte = self._buffer[0]
            isaac_val = self.cipher.next_int()
            self._pending_opcode = (raw_byte - isaac_val) & 0xFF
        opcode = self._pending_opcode
        if opcode not in self._size_table:
            import logging
            logging.getLogger("rsprox.gameserver").warning(
                f"Unknown client opcode {opcode} "
                f"(raw=0x{raw_byte:02x} isaac=0x{isaac_val:08x}) "
                f"buffer={len(self._buffer)}B remaining={self._buffer[:16].hex()}"
            )
            self._buffer.clear()
            self._pending_opcode = None
            return None
        size = self._size_table[opcode]
        header_len = 1
        if size == VAR_BYTE:
            if len(self._buffer) < 2:
                return None
            size = self._buffer[1]
            header_len = 2
        elif size == VAR_SHORT:
            if len(self._buffer) < 3:
                return None
            size = struct.unpack_from(">H", self._buffer, 1)[0]
            header_len = 3
        total = header_len + size
        if len(self._buffer) < total:
            return None
        payload = bytes(self._buffer[header_len:total])
        del self._buffer[:total]
        self._pending_opcode = None
        return (opcode, payload)

    def decode_all(self, data):
        self.feed(data)
        packets = []
        while True:
            pkt = self.decode_next()
            if pkt is None:
                break
            packets.append(pkt)
        return packets


# ===================================================================
#  GPI INIT BLOCK - 30-bit local position + 18-bit for all others
#  (bit layout is revision-independent)
# ===================================================================

def build_gpi_init_block(player_index, coord_x, coord_z, level=0,
                         registry=None):
    """Build GPI init block. If registry is provided, write real
    low-res positions for other logged-in players (rsprot
    handleAbsolutePlayerPositions)."""
    buf = JagBuf(capacity=8192)
    buf.init_bit_access()
    buf.p_bits(30, (coord_z & 0x3FFF) | ((coord_x & 0x3FFF) << 14) | (level << 28))
    for i in range(1, PROTOCOL_CAPACITY):
        if i == player_index:
            continue
        if registry is not None:
            buf.p_bits(18, registry.get_low_res_packed(i))
        else:
            buf.p_bits(18, 0)
    buf.finish_bit_access()
    return buf.to_bytes()


# PlayerInfoState (the ~1,050-line PLAYER_INFO avatar/bitstream
# subsystem) moved to net/player_info.py - audit move #4.


# ===================================================================
#  NPC INFO - empty world format
# ===================================================================

def encode_npc_info_empty():
    """NPC_INFO_SMALL_V5 payload for a world with zero NPCs."""
    buf = JagBuf(capacity=8)
    buf.init_bit_access()
    buf.p_bits(8, 0)
    buf.finish_bit_access()
    return buf.to_bytes()


# ===================================================================
#  REBUILD_LOGIN - GPI block + REBUILD_NORMAL_V2 footer (no XTEA keys)
#
#  Encoder writes:
#    p2Alt1(worldArea), p2Alt2(zoneZ), p2Alt2(zoneX)
#  No XTEA key block - keys removed from REBUILD_NORMAL in V2.
#  Source: RebuildNormalV2Encoder.kt
# ===================================================================

def encode_rebuild_login_v2(player_index, coord_x, coord_z, level=0,
                            world_area=0, registry=None, *, revision=239):
    """Build the GPI initialization block followed by the static rebuild."""
    gpi = build_gpi_init_block(player_index, coord_x, coord_z, level,
                               registry=registry)
    return gpi + encode_rebuild_normal_v2(coord_x, coord_z, world_area, revision=revision)


encode_rebuild_login = encode_rebuild_login_v2


def encode_rebuild_normal_v2(coord_x, coord_z, world_area=0, *, revision=239):
    """Encode the six-byte static rebuild payload."""
    zone_x = coord_x >> 3
    zone_z = coord_z >> 3
    footer = JagBuf(capacity=6)
    if revision == 243:
        # RSProx v243 StaticRebuildV2Decoder.
        footer.p2_alt3(world_area)
        footer.p2_alt2(zone_x)
        footer.p2_alt3(zone_z)
    else:
        footer.p2_alt1(world_area)
        footer.p2_alt2(zone_z)
        footer.p2_alt2(zone_x)
    return footer.to_bytes()


def encode_rebuild_region_v2(coord_x, coord_z, zone_lookup,
                              xtea_provider=None, reload=True, *, revision=239):
    """
    REBUILD_REGION_V2 encodes a dynamic map built from zone copies.

    zone_lookup(zone_x, zone_z, level) → (src_zx, src_zz, src_level,
    rotation) or None.  Pass InstanceRegionManager.zone_copy_at.

    xtea_provider(mapsquare_id) → (k0, k1, k2, k3) or None.
    The client needs XTEA keys to decrypt template mapsquares from
    its cache.  Pass XteaKeyStore.get_by_mapsquare, or None for
    all-zero keys.

    Wire:
      239: p2(zoneZ) p2(zoneX) p1Alt1(reload)
      243: p1Alt3(reload) p2Alt2(zoneX) p2(zoneZ)
      p2(distinct source mapsquare count)
      bitbuf, zone order level 0..3 / zx c-6..c+6 / zz c-6..c+6:
        null zone  → 1 bit: 0
        mapped     → 1 bit: 1, then 26 bits packed:
                     (rot&3)<<1 | (src_zz&0x7FF)<<3 |
                     (src_zx&0x3FF)<<14 | (src_level&3)<<24
      FOR EACH distinct mapsquare:
        p4(key[0]) p4(key[1]) p4(key[2]) p4(key[3])
    """
    center_zx = coord_x >> 3
    center_zz = coord_z >> 3

    zones = []
    mapsquare_list = []
    mapsquare_seen = set()
    for level in range(4):
        for zx in range(center_zx - 6, center_zx + 7):
            for zz in range(center_zz - 6, center_zz + 7):
                ref = zone_lookup(zx, zz, level)
                zones.append(ref)
                if ref is not None:
                    src_zx, src_zz, _src_level, _rot = ref
                    ms_id = ((src_zx >> 3) << 8) | (src_zz >> 3)
                    if ms_id not in mapsquare_seen:
                        mapsquare_seen.add(ms_id)
                        mapsquare_list.append(ms_id)

    xtea_bytes = len(mapsquare_list) * 16
    buf = JagBuf(capacity=16 + ((27 * len(zones) + 7) >> 3) + xtea_bytes)
    if revision == 243:
        # RSProx v243 RebuildRegionV2Decoder.
        buf.p1_alt3(1 if reload else 0)
        buf.p2_alt2(center_zx)
        buf.p2(center_zz)
    else:
        buf.p2(center_zz)
        buf.p2(center_zx)
        buf.p1_alt1(1 if reload else 0)
    buf.p2(len(mapsquare_list))
    buf.init_bit_access()
    for ref in zones:
        if ref is None:
            buf.p_bits(1, 0)
            continue
        src_zx, src_zz, src_level, rot = ref
        packed = (((rot & 0x3) << 1) |
                  ((src_zz & 0x7FF) << 3) |
                  ((src_zx & 0x3FF) << 14) |
                  ((src_level & 0x3) << 24))
        buf.p_bits(1, 1)
        buf.p_bits(26, packed)
    buf.finish_bit_access()

    for ms_id in mapsquare_list:
        keys = xtea_provider(ms_id) if xtea_provider else (0, 0, 0, 0)
        if keys is None:
            keys = (0, 0, 0, 0)
        for k in keys:
            buf.p4(k)

    return buf.to_bytes()



# build_tick_packets moved to net/player_info.py - audit move #4.


# ===================================================================
#  SELF-TEST
# ===================================================================

if __name__ == "__main__":
    print("=== Rev 239 Protocol Definitions ===\n")

    server_table = ServerProt.get_size_by_opcode()
    client_table = ClientProt.get_size_by_opcode()
    print(f"Server→Client: {len(server_table)} opcodes")
    print(f"Client→Server: {len(client_table)} opcodes")

    # Verify key opcodes match RSProt osrs-239
    assert ServerProt.REBUILD_NORMAL_V2[0] == 49
    assert ServerProt.PLAYER_INFO[0] == 28
    assert ServerProt.NPC_INFO_SMALL_V5[0] == 85
    assert ServerProt.SERVER_TICK_END[0] == 83
    assert ServerProt.SET_ACTIVE_WORLD_V2[0] == 47
    assert ServerProt.SET_NPC_UPDATE_ORIGIN[0] == 116
    assert ServerProt.IF_OPENTOP[0] == 96
    assert ClientProt.IDLE[0] == 4
    assert ClientProt.MAP_BUILD_COMPLETE[0] == 24
    assert ClientProt.MOVE_GAMECLICK[0] == 114
    assert ClientProt.NO_TIMEOUT[0] == 89
    assert ClientProt.WINDOW_STATUS[0] == 10
    print("Opcode assertions passed.\n")

    # Test GPI init block
    gpi = build_gpi_init_block(1, 3222, 3218, 0)
    expected_gpi_bits = 30 + (2046 * 18)
    expected_gpi_bytes = (expected_gpi_bits + 7) // 8
    print(f"GPI init: {len(gpi)} bytes (expected {expected_gpi_bytes})")
    assert len(gpi) == expected_gpi_bytes

    # Test NPC info empty
    ni = encode_npc_info_empty()
    print(f"NpcInfo empty: {len(ni)} bytes, hex={ni.hex()}")
    assert len(ni) == 1
    assert ni[0] == 0

    # Test rebuild login V2 (no XTEA keys)
    rebuild = encode_rebuild_login_v2(1, 3222, 3218)
    # GPI = 4605 bytes + footer = 6 bytes (3 x p2) = 4611 bytes
    print(f"RebuildLogin V2: {len(rebuild)} bytes (GPI={expected_gpi_bytes} + footer=6)")
    assert len(rebuild) == expected_gpi_bytes + 6

    # Test pSmart1Or2Enc for opcode >= 128
    class FakeIsaac:
        def next_int(self): return 0
    pw = PacketWriter(FakeIsaac())
    pkt = pw.write_packet(128, 8, b'\x00' * 8)
    assert pkt[0] == 0x80
    assert pkt[1] == 0x80
    print(f"pSmart1Or2Enc opcode=128: {hex(pkt[0])} {hex(pkt[1])} ✓")

    pkt2 = pw.write_packet(148, 11, b'\x00' * 11)  # CAM_ROTATETO_COORDINATE_V3
    assert pkt2[0] == 0x80
    assert pkt2[1] == 0x94  # 148 & 0xFF = 0x94
    print(f"pSmart1Or2Enc opcode=148: {hex(pkt2[0])} {hex(pkt2[1])} ✓")

    print("\nAll tests passed.")
