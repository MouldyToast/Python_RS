"""content/social/social.py — Friends, ignores, and private messaging.

Mirrors OpenRune's social subsystem:
  - CentralSocialClientPackets.kt  (login snapshot packets)
  - FriendListAddHandler.kt        (add friend)
  - FriendListDeleteHandler.kt     (remove friend)
  - IgnoreListAddHandler.kt        (add ignore)
  - IgnoreListDeleteHandler.kt     (remove ignore)
  - MessagePrivateHandler.kt       (send PM)
  - SocialOutput.kt                (writeSocialMessage)
  - SetChatFilterSettingsHandler.kt (filter changes)

Persistence: friends/ignores live under the "social" save-file key via
SocialPersistence (api/account/character/persistence_registry.py) —
registered by SocialPlugin.startup(), loaded before send_login_packets
so the login init reads the restored SocialState and sends populated
UPDATE_FRIENDLIST/UPDATE_IGNORELIST packets (not always empty).

Wire formats verified against rsprot osrs-239 encoders/decoders:
  - FRIENDLIST_LOADED     (36, 0)   — zero-length, marks load complete
  - CHAT_FILTER_SETTINGS_PRIVATECHAT (5, 1) — p1(filter)
  - UPDATE_FRIENDLIST     (111, VAR_SHORT) — per-entry: p1(added) +
        pjstr(name) + pjstr(prev) + p2(world) + p1(rank) + p1(props)
        [+ pjstr(worldName) + p1(platform) + p4(flags) if online]
        + pjstr(notes)
  - UPDATE_IGNORELIST     (42, VAR_SHORT)  — per-entry: p1(added/removed) +
        pjstr(name) + pjstr(prev) + pjstr(note)
  - MESSAGE_PRIVATE       (19, VAR_SHORT)  — pjstr(sender) + p2(world) +
        p3(counter) + p1(crown) + huffman(message)
  - MESSAGE_PRIVATE_ECHO  (15, VAR_SHORT)  — pjstr(recipient) +
        huffman(message)

Revision 243 client→server social packets:
  - FRIENDLIST_ADD  (88, VAR_BYTE)  — gjstr(name)
  - FRIENDLIST_DEL  (70, VAR_BYTE)  — gjstr(name)
  - IGNORELIST_ADD  (48, VAR_BYTE)  — gjstr(name)
  - IGNORELIST_DEL  (89, VAR_BYTE)   — gjstr(name)
  - MESSAGE_PRIVATE (27, VAR_SHORT) — gjstr(name) + huffman(message)
  - SET_CHATFILTERSETTINGS (49, 3)  — g1(public) + g1(private) + g1(trade)
"""
import logging
from net.packet_framing import JagBuf
from net.protocol_defs_r239 import ServerProt
from net.protocol_defs_r243 import ClientProt
from net.player_info import PlayerInfoState
from api.player_output.output import _build_message_game
from engine.events.event_bus import PluginScript
from api.account.character.persistence_registry import PersistenceSegment

logger = logging.getLogger("rsprox.social")

# Private message counter — OpenRune seeds from hour-of-year × 50k,
# then increments globally. For a local server, a simple counter
# wrapped at 24 bits is fine.
_pm_counter = 0

WORLD_ID = 1                  # our world id (world_list.py default)
WORLD_NAME = "rsprox-py 1"    # display name for online friends
OSRS_PLATFORM = 8             # desktop client


# ===================================================================
#  Per-session social state
# ===================================================================

class SocialState:
    """In-memory friend/ignore lists for one session."""
    __slots__ = ("friends", "ignores", "private_filter")

    def __init__(self):
        self.friends: dict[str, bool] = {}   # name → True (stored)
        self.ignores: dict[str, bool] = {}   # name → True (stored)
        self.private_filter: int = 0         # 0=on, 1=friends, 2=off


def get_social(session) -> SocialState:
    """Lazy-init social state on the session."""
    s = getattr(session, "_social", None)
    if s is None:
        s = SocialState()
        session._social = s
    return s


# ===================================================================
#  Packet builders — server → client
# ===================================================================

def _jstr(name: str) -> bytes:
    """Null-terminated CESU-8 string (pjstr)."""
    return name.encode("latin-1", "replace") + b"\x00"


def build_friendlist_loaded() -> bytes:
    """FRIENDLIST_LOADED — zero-length packet. Tells the client
    the friends list is done loading (FriendListLoadedEncoder)."""
    return b""


def build_chat_filter_privatechat(mode: int = 0) -> bytes:
    """CHAT_FILTER_SETTINGS_PRIVATECHAT — p1(filter).
    0=on, 1=friends, 2=off (ChatFilterSettingsPrivateChatEncoder)."""
    return bytes([mode & 0xFF])


def build_update_friendlist_empty() -> bytes:
    """UPDATE_FRIENDLIST with zero entries (empty list body).
    The encoder iterates entries — empty list = empty payload."""
    return b""


def build_update_ignorelist_empty() -> bytes:
    """UPDATE_IGNORELIST with zero entries."""
    return b""


def _build_friend_entry(name: str, world_id: int = 0,
                        added: bool = True) -> bytes:
    """One friend entry for UPDATE_FRIENDLIST.

    Wire (UpdateFriendListEncoder):
        p1(added) + pjstr(name) + pjstr(previousName) +
        p2(worldId) + p1(rank) + p1(properties)
        [if online: pjstr(worldName) + p1(platform) + p4(worldFlags)]
        + pjstr(notes)

    world_id=0 means offline; >0 means online on that world.
    """
    parts = bytearray()
    parts.append(1 if added else 0)
    parts.extend(_jstr(name))
    parts.extend(_jstr(""))      # previousName (empty)
    parts.extend(world_id.to_bytes(2, "big"))
    parts.append(0)              # rank
    parts.append(0)              # properties
    if world_id > 0:
        parts.extend(_jstr(WORLD_NAME))
        parts.append(OSRS_PLATFORM)
        parts.extend((0).to_bytes(4, "big"))  # worldFlags
    parts.extend(_jstr(""))      # notes
    return bytes(parts)


def _build_ignore_entry(name: str, added: bool = True) -> bytes:
    """One AddedIgnoredEntry for UPDATE_IGNORELIST.

    Wire (UpdateIgnoreListEncoder):
        p1(0x00 or 0x01) + pjstr(name) + pjstr(prev) + pjstr(note)
    """
    parts = bytearray()
    parts.append(0x01 if added else 0x00)
    parts.extend(_jstr(name))
    parts.extend(_jstr(""))      # previousName
    parts.extend(_jstr(""))      # note
    return bytes(parts)


def build_message_private(sender: str, world_id: int, counter: int,
                          crown: int, message: str) -> bytes:
    """MESSAGE_PRIVATE — incoming PM to the recipient.

    Wire (MessagePrivateEncoder):
        pjstr(sender) + p2(worldId) + p3(worldMessageCounter) +
        p1(chatCrownType) + huffman(message)
    """
    parts = bytearray()
    parts.extend(_jstr(sender))
    parts.extend(world_id.to_bytes(2, "big"))
    parts.extend((counter & 0xFFFFFF).to_bytes(3, "big"))
    parts.append(crown & 0xFF)
    codec = PlayerInfoState.huffman
    if codec is not None:
        parts.extend(codec.encode(message))
    return bytes(parts)


def build_message_private_echo(recipient: str, message: str) -> bytes:
    """MESSAGE_PRIVATE_ECHO — echo of the PM back to the sender.

    Wire (MessagePrivateEchoEncoder):
        pjstr(recipient) + huffman(message)
    """
    parts = bytearray()
    parts.extend(_jstr(recipient))
    codec = PlayerInfoState.huffman
    if codec is not None:
        parts.extend(codec.encode(message))
    return bytes(parts)


def _next_pm_counter() -> int:
    """Global PM counter, wraps at 24 bits. Sent as
    (worldId + counter) & 0xFFFFFF by the client for dedup."""
    global _pm_counter
    _pm_counter = (_pm_counter + 1) & 0xFFFFFF
    if _pm_counter <= 0:
        _pm_counter = 1
    return (WORLD_ID + _pm_counter) & 0xFFFFFF


# ===================================================================
#  Login initialisation — OpenRune writeCentralSocialSnapshot
# ===================================================================

def send_social_login(session, send):
    """Send the social-init packet sequence at login.

    OpenRune LoginScript.sendHighPriority → sendSocial →
    writeCentralSocialSnapshot / writeCentralSocialSnapshotEmpty.

    Subscribed to the "session_login" event, fired inside
    send_login_packets at the sendHighPriority position (item 1b);
    `send` is the login sequence's _send(prot, payload, ctx) callable,
    so these packets land in the login buffer in sequence order.

    If the session has a restored SocialState (from the persistence
    registry), this sends populated friend/ignore lists with correct
    online status. Otherwise sends empty lists.

    Packet order (matches OpenRune commit bbf8e6a31):
        1. FRIENDLIST_LOADED
        2. CHAT_FILTER_SETTINGS_PRIVATECHAT(0)
        3. UPDATE_FRIENDLIST (with entries if any)
        4. UPDATE_IGNORELIST (with entries if any)
    """
    _send = send   # body below is unchanged from the pw-wrapping version

    social = get_social(session)

    _send(ServerProt.FRIENDLIST_LOADED, build_friendlist_loaded(),
          "FRIENDLIST_LOADED")
    _send(ServerProt.CHAT_FILTER_SETTINGS_PRIVATECHAT,
          build_chat_filter_privatechat(social.private_filter),
          "CHAT_FILTER_PRIVATECHAT")

    # Friends — build a single UPDATE_FRIENDLIST with all entries.
    # Online check is deferred to notify_friends_login (runs after
    # fully_ready), so all friends are sent as offline here. The
    # presence push immediately after corrects any that are online.
    if social.friends:
        friend_payload = bytearray()
        for name in social.friends:
            friend_payload.extend(_build_friend_entry(
                name, world_id=0, added=False))
        _send(ServerProt.UPDATE_FRIENDLIST, bytes(friend_payload),
              f"UPDATE_FRIENDLIST({len(social.friends)} friends)")
    else:
        _send(ServerProt.UPDATE_FRIENDLIST,
              build_update_friendlist_empty(), "UPDATE_FRIENDLIST(empty)")

    # Ignores
    if social.ignores:
        ignore_payload = bytearray()
        for name in social.ignores:
            ignore_payload.extend(_build_ignore_entry(name, added=False))
        _send(ServerProt.UPDATE_IGNORELIST, bytes(ignore_payload),
              f"UPDATE_IGNORELIST({len(social.ignores)} ignores)")
    else:
        _send(ServerProt.UPDATE_IGNORELIST,
              build_update_ignorelist_empty(), "UPDATE_IGNORELIST(empty)")


# ===================================================================
#  Presence — notify friends when a player logs in / out
# ===================================================================

def _find_session_by_name(players_dict, name: str):
    """Look up a session by username (case-insensitive).
    players_dict is GameServer._players: dict[int, PlayerSession]."""
    target = name.lower()
    for sess in players_dict.values():
        if getattr(sess, "fully_ready", False) and \
           getattr(sess, "username", "").lower() == target:
            return sess
    return None


def notify_friends_login(session, players_dict):
    """When `session` logs in, send an online UPDATE_FRIENDLIST to
    every other player who has `session.username` on their friend
    list. Also send online status of already-connected friends to
    this session."""
    my_name = session.username
    my_social = get_social(session)

    for other in players_dict.values():
        if other is session or not getattr(other, "fully_ready", False):
            continue
        other_social = get_social(other)

        # Other has me as a friend → tell them I'm online
        if my_name.lower() in (k.lower() for k in other_social.friends):
            _send_friend_presence(other, my_name, world_id=WORLD_ID)

        # I have them as a friend → tell me they're online
        other_name = other.username
        if other_name.lower() in (k.lower() for k in my_social.friends):
            _send_friend_presence(session, other_name, world_id=WORLD_ID)


def notify_friends_logout(session, players_dict):
    """When `session` logs out, send an offline UPDATE_FRIENDLIST to
    every other player who has `session.username` on their friend list."""
    my_name = session.username
    for other in players_dict.values():
        if other is session or not getattr(other, "fully_ready", False):
            continue
        other_social = get_social(other)
        if my_name.lower() in (k.lower() for k in other_social.friends):
            _send_friend_presence(other, my_name, world_id=0)


def _send_friend_presence(session, friend_name: str, world_id: int):
    """Push a single-entry UPDATE_FRIENDLIST (online or offline)."""
    payload = _build_friend_entry(
        friend_name, world_id=world_id, added=False)
    pkt = session.packet_writer.send_raw(
        ServerProt.UPDATE_FRIENDLIST, payload,
        context=f"FRIEND_PRESENCE({friend_name},w={world_id})")
    session.writer.write(pkt)


# ===================================================================
#  Client→Server handlers
# ===================================================================

def handle_friendlist_add(session, payload, players_dict):
    """FRIENDLIST_ADD (88, VAR_BYTE) — gjstr(name).
    Mirrors OpenRune FriendListAddHandler."""
    name = payload.split(b"\x00", 1)[0].decode("latin-1", "replace").strip()
    if not name:
        return
    social = get_social(session)
    if name.lower() in (k.lower() for k in social.friends):
        logger.info(f"[{session.username}] friend add: {name!r} (already exists)")
        return
    if len(social.friends) >= 400:
        _send_social_message(session, "Your friend list is full.")
        return
    social.friends[name] = True
    logger.info(f"[{session.username}] friend add: {name!r}")

    # Check if the friend is currently online
    target = _find_session_by_name(players_dict, name)
    world = WORLD_ID if target is not None else 0
    payload = _build_friend_entry(name, world_id=world, added=True)
    pkt = session.packet_writer.send_raw(
        ServerProt.UPDATE_FRIENDLIST, payload,
        context=f"FRIENDLIST_ADD({name})")
    session.writer.write(pkt)


def handle_friendlist_del(session, payload, players_dict):
    """FRIENDLIST_DEL (70, VAR_BYTE) — gjstr(name).
    Mirrors OpenRune FriendListDeleteHandler."""
    name = payload.split(b"\x00", 1)[0].decode("latin-1", "replace").strip()
    if not name:
        return
    social = get_social(session)
    to_remove = None
    for k in social.friends:
        if k.lower() == name.lower():
            to_remove = k
            break
    if to_remove is not None:
        del social.friends[to_remove]
    logger.info(f"[{session.username}] friend del: {name!r}")


def handle_ignorelist_add(session, payload, players_dict):
    """IGNORELIST_ADD (48, VAR_BYTE) — gjstr(name).
    Mirrors OpenRune IgnoreListAddHandler."""
    name = payload.split(b"\x00", 1)[0].decode("latin-1", "replace").strip()
    if not name:
        return
    social = get_social(session)
    if name.lower() in (k.lower() for k in social.ignores):
        logger.info(f"[{session.username}] ignore add: {name!r} (already exists)")
        return
    if len(social.ignores) >= 400:
        _send_social_message(session, "Your ignore list is full.")
        return
    social.ignores[name] = True
    logger.info(f"[{session.username}] ignore add: {name!r}")

    # Send the full updated ignore list back (OpenRune re-sends the
    # snapshot after an ignore add)
    _send_full_ignore_snapshot(session)


def handle_ignorelist_del(session, payload, players_dict):
    """IGNORELIST_DEL (89, VAR_BYTE) — gjstr(name).
    Mirrors OpenRune IgnoreListDeleteHandler."""
    name = payload.split(b"\x00", 1)[0].decode("latin-1", "replace").strip()
    if not name:
        return
    social = get_social(session)
    to_remove = None
    for k in social.ignores:
        if k.lower() == name.lower():
            to_remove = k
            break
    if to_remove is not None:
        del social.ignores[to_remove]
    logger.info(f"[{session.username}] ignore del: {name!r}")
    _send_full_ignore_snapshot(session)


def handle_message_private(session, payload, players_dict):
    """MESSAGE_PRIVATE (client opcode 27, VAR_SHORT) — gjstr(name) +
    huffman(message).
    Mirrors OpenRune MessagePrivateHandler."""
    null_idx = payload.index(0)
    name = payload[:null_idx].decode("latin-1", "replace")
    huff_data = bytes(payload[null_idx + 1:])

    codec = PlayerInfoState.huffman
    if codec is None:
        logger.warning("PM received but huffman codec not loaded")
        return
    try:
        text = codec.decode(huff_data)
    except Exception as e:
        logger.warning(f"[{session.username}] PM huffman decode failed: {e}")
        return

    text = text.strip()[:255]
    logger.info(f"[{session.username}] PM → {name!r}: {text!r}")

    # Find the target session
    target = _find_session_by_name(players_dict, name)
    if target is None:
        _send_social_message(session, "That player is not online.")
        return

    # Check if the target has us on their ignore list
    target_social = get_social(target)
    if session.username.lower() in (k.lower() for k in target_social.ignores):
        # Silently drop — sender still gets echo (OpenRune behavior)
        _send_pm_echo(session, name, text)
        return

    # Deliver to the target
    counter = _next_pm_counter()
    pm_payload = build_message_private(
        sender=session.username,
        world_id=WORLD_ID,
        counter=counter,
        crown=0,
        message=text,
    )
    pkt = target.packet_writer.send_raw(
        ServerProt.MESSAGE_PRIVATE, pm_payload,
        context=f"PM_RECV(from={session.username})")
    target.writer.write(pkt)

    # Echo back to sender (MessagePrivateEcho)
    _send_pm_echo(session, name, text)


def handle_set_chatfiltersettings(session, payload, players_dict=None):
    """SET_CHATFILTERSETTINGS (49, 3) — g1(public) + g1(private) +
    g1(trade). Mirrors OpenRune SetChatFilterSettingsHandler.
    players_dict unused — registry handler contract
    (session, payload, players).

    The server echoes the settings back as CHAT_FILTER_SETTINGS +
    CHAT_FILTER_SETTINGS_PRIVATECHAT so the client state stays in sync."""
    if len(payload) < 3:
        return
    public_filter = payload[0]
    private_filter = payload[1]
    trade_filter = payload[2]
    logger.info(f"[{session.username}] chat filter: "
                f"public={public_filter} private={private_filter} "
                f"trade={trade_filter}")

    social = get_social(session)
    social.private_filter = private_filter

    # Echo CHAT_FILTER_SETTINGS (public + trade)
    cf_buf = JagBuf(capacity=2)
    cf_buf.p1_alt1(public_filter)
    cf_buf.p1_alt3(trade_filter)
    pkt = session.packet_writer.send_raw(
        ServerProt.CHAT_FILTER_SETTINGS, cf_buf.to_bytes(),
        context="CHAT_FILTER_ECHO")
    session.writer.write(pkt)

    # Echo CHAT_FILTER_SETTINGS_PRIVATECHAT
    pkt2 = session.packet_writer.send_raw(
        ServerProt.CHAT_FILTER_SETTINGS_PRIVATECHAT,
        build_chat_filter_privatechat(private_filter),
        context="CHAT_FILTER_PRIVATECHAT_ECHO")
    session.writer.write(pkt2)


# ===================================================================
#  Internal helpers
# ===================================================================

def _send_social_message(session, text: str):
    """writeSocialMessage — chatbox game message (SocialOutput.kt)."""
    payload = _build_message_game(text)
    pkt = session.packet_writer.send_raw(
        ServerProt.MESSAGE_GAME, payload, context="SOCIAL_MSG")
    session.writer.write(pkt)


def _send_pm_echo(session, recipient: str, text: str):
    """Send MESSAGE_PRIVATE_ECHO back to the sender."""
    payload = build_message_private_echo(recipient, text)
    pkt = session.packet_writer.send_raw(
        ServerProt.MESSAGE_PRIVATE_ECHO, payload,
        context=f"PM_ECHO(to={recipient})")
    session.writer.write(pkt)


def _send_full_ignore_snapshot(session):
    """Re-send the full ignore list (FRIENDLIST_LOADED + full ignore
    entries). OpenRune does a full social snapshot refresh after
    ignore add/delete."""
    social = get_social(session)
    pw = session.packet_writer

    pkt0 = pw.send_raw(ServerProt.FRIENDLIST_LOADED,
                        build_friendlist_loaded(), "FRIENDLIST_LOADED")
    session.writer.write(pkt0)

    if social.ignores:
        payload = bytearray()
        for name in social.ignores:
            payload.extend(_build_ignore_entry(name, added=False))
        pkt = pw.send_raw(ServerProt.UPDATE_IGNORELIST,
                          bytes(payload), "UPDATE_IGNORELIST(full)")
    else:
        pkt = pw.send_raw(ServerProt.UPDATE_IGNORELIST,
                          build_update_ignorelist_empty(),
                          "UPDATE_IGNORELIST(empty)")
    session.writer.write(pkt)


# ===================================================================
#  Plugin wiring — the three extension points
#  (lifecycle events + packet registry + persistence registry)
# ===================================================================

class SocialPersistence(PersistenceSegment):
    """Save-file segment: "social": {"friends": [...], "ignores": [...]}.
    Replaces the retired top-level "friends"/"ignores" keys
    (CharacterSocialData). Loaded via AccountLoader.apply_entity —
    BEFORE send_login_packets, so send_social_login reads the restored
    SocialState."""
    key = "social"

    def save(self, session):
        social = getattr(session, "_social", None)
        if social is None:
            return None
        friends = list(social.friends.keys())
        ignores = list(social.ignores.keys())
        if not friends and not ignores:
            return None
        return {"friends": friends, "ignores": ignores}

    def load(self, session, data):
        social = get_social(session)
        for name in data.get("friends", []):
            social.friends[name] = True
        for name in data.get("ignores", []):
            social.ignores[name] = True


class SocialPlugin(PluginScript):
    """Self-contained wiring — zero edits to the engine processes.
    OpenRune equivalents: SessionStateEvent hooks (LoginScript) +
    MessageConsumerProvider handler listing + CharacterModule
    pipeline binding."""

    def startup(self, bus, server):
        # Lifecycle hooks
        bus.subscribe_unbound("session_login", self._on_session_login)
        bus.subscribe_unbound("session_engine_login",
                              self._on_engine_login)
        bus.subscribe_unbound("session_logout", self._on_logout)

        # Packet handlers
        reg = server.packet_registry
        reg.register(ClientProt.FRIENDLIST_ADD[0], handle_friendlist_add)
        reg.register(ClientProt.FRIENDLIST_DEL[0], handle_friendlist_del)
        reg.register(ClientProt.IGNORELIST_ADD[0], handle_ignorelist_add)
        reg.register(ClientProt.IGNORELIST_DEL[0], handle_ignorelist_del)
        reg.register(ClientProt.MESSAGE_PRIVATE[0], handle_message_private)
        reg.register(ClientProt.SET_CHATFILTERSETTINGS[0],
                     handle_set_chatfiltersettings)

        # Persistence
        server.persistence_registry.register(SocialPersistence())

    def _on_session_login(self, session, send):
        send_social_login(session, send)

    def _on_engine_login(self, session, players):
        notify_friends_login(session, players)

    def _on_logout(self, session, players):
        notify_friends_logout(session, players)
