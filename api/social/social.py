"""api/social/social.py — Friends, ignores, and private messaging.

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

Packet layouts and bindings live in net.social_codecs and net.protocol.
"""

import logging

from net import social_codecs as wire
from net.protocol import register_social_handler
from api.player_output.output import _send
from net.player_info import PlayerInfoState
from engine.plugin.scripts.plugin_script import PluginScript
from api.account.character.persistence_registry import PersistenceSegment, PersistenceRegistry
from engine.packet_handler_registry import PacketHandlerRegistry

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
    social = get_social(session)
    send(*wire.loaded(), "FRIENDLIST_LOADED")
    send(*wire.private_filter(social.private_filter), "CHAT_FILTER_PRIVATECHAT")
    # Presence is sent after fully_ready. Initial entries are offline.
    friends, ignores = social.friends, social.ignores
    send(*wire.friends(friends), f"UPDATE_FRIENDLIST({len(friends)} friends)" if friends
         else "UPDATE_FRIENDLIST(empty)")
    send(*wire.ignores(ignores), f"UPDATE_IGNORELIST({len(ignores)} ignores)" if ignores
         else "UPDATE_IGNORELIST(empty)")


def _find_session_by_name(players_dict, name: str):
    """Look up a session by username (case-insensitive).
    players_dict is GameServer._players: dict[int, PlayerSession]."""
    target = name.lower()
    for sess in players_dict.values():
        if getattr(sess, "fully_ready", False) and \
           getattr(sess, "username", "").lower() == target:
            return sess
    return None


def is_visible_to(target, viewer):
    social = get_social(target)
    viewer_name = viewer.username.casefold()
    if any(name.casefold() == viewer_name for name in social.ignores):
        return False
    return social.private_filter == 0 or (
        social.private_filter == 1 and any(name.casefold() == viewer_name for name in social.friends)
    )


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
    _send(session, *wire.friends([friend_name], world_id, WORLD_NAME, OSRS_PLATFORM),
          f"FRIEND_PRESENCE({friend_name},w={world_id})")


# ===================================================================
#  Client→Server handlers
# ===================================================================

def handle_friendlist_add(session, name, players_dict):
    """FRIENDLIST_ADD (88, VAR_BYTE) — gjstr(name).
    Mirrors OpenRune FriendListAddHandler."""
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
    _send(session, *wire.friends([name], world, WORLD_NAME, OSRS_PLATFORM, added=True),
          f"FRIENDLIST_ADD({name})")


def handle_friendlist_del(session, name, players_dict):
    """FRIENDLIST_DEL (70, VAR_BYTE) — gjstr(name).
    Mirrors OpenRune FriendListDeleteHandler."""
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


def handle_ignorelist_add(session, name, players_dict):
    """IGNORELIST_ADD (48, VAR_BYTE) — gjstr(name).
    Mirrors OpenRune IgnoreListAddHandler."""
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


def handle_ignorelist_del(session, name, players_dict):
    """IGNORELIST_DEL (89, VAR_BYTE) — gjstr(name).
    Mirrors OpenRune IgnoreListDeleteHandler."""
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


def handle_message_private(session, message, players_dict):
    name, huff_data = message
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
    _send(target, *wire.private(session.username, WORLD_ID, counter, 0, text, codec),
          f"PM_RECV(from={session.username})")

    # Echo back to sender (MessagePrivateEcho)
    _send_pm_echo(session, name, text)


def handle_set_chatfiltersettings(session, filters, players_dict=None):
    if filters is None:
        return
    public_filter, private_filter, trade_filter = filters
    logger.info(f"[{session.username}] chat filter: "
                f"public={public_filter} private={private_filter} "
                f"trade={trade_filter}")

    social = get_social(session)
    social.private_filter = private_filter

    _send(session, *wire.filters(public_filter, trade_filter), "CHAT_FILTER_ECHO")
    _send(session, *wire.private_filter(private_filter), "CHAT_FILTER_PRIVATECHAT_ECHO")


def _send_social_message(session, text):
    _send(session, *wire.game_message(text), "SOCIAL_MSG")


def _send_pm_echo(session, recipient, text):
    _send(session, *wire.echo(recipient, text, PlayerInfoState.huffman), f"PM_ECHO(to={recipient})")


def _send_full_ignore_snapshot(session):
    ignores = get_social(session).ignores
    _send(session, *wire.loaded(), "FRIENDLIST_LOADED")
    _send(session, *wire.ignores(ignores), "UPDATE_IGNORELIST(full)" if ignores
          else "UPDATE_IGNORELIST(empty)")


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

    def __init__(self, packets: PacketHandlerRegistry, persistence: PersistenceRegistry):
        self.packets = packets
        self.persistence = persistence

    def startup(self, context):
        # Lifecycle hooks
        bus = context.event_bus
        bus.subscribe_unbound("session_login", self._on_session_login)
        bus.subscribe_unbound("session_engine_login",
                              self._on_engine_login)
        bus.subscribe_unbound("session_logout", self._on_logout)

        # Packet handlers
        reg = self.packets
        register_social_handler(reg, "FRIENDLIST_ADD", handle_friendlist_add)
        register_social_handler(reg, "FRIENDLIST_DEL", handle_friendlist_del)
        register_social_handler(reg, "IGNORELIST_ADD", handle_ignorelist_add)
        register_social_handler(reg, "IGNORELIST_DEL", handle_ignorelist_del)
        register_social_handler(reg, "MESSAGE_PRIVATE", handle_message_private)
        register_social_handler(reg, "SET_CHATFILTERSETTINGS", handle_set_chatfiltersettings)

        # Persistence
        self.persistence.register(SocialPersistence())

    def _on_session_login(self, session, send):
        send_social_login(session, send)

    def _on_engine_login(self, session, players):
        notify_friends_login(session, players)

    def _on_logout(self, session, players):
        notify_friends_logout(session, players)
