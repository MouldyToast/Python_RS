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

from api.social.identity import Contacts, SocialNames, display_key
from net import social_codecs as wire
from net.protocol import register_social_handler
from api.player_output.output import _send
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
    __slots__ = ("friends", "ignores", "private_filter", "names", "legacy")

    def __init__(self):
        self.friends = Contacts()
        self.ignores = Contacts()
        self.legacy = {}
        self.names = None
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


def _owner_key(session):
    key = display_key(session.username)
    names = get_social(session).names
    return None if names and names.ambiguous(key) else key


def _find_session_by_name(players_dict, name):
    key = display_key(name)
    if key is None:
        return None
    match = None
    for player in players_dict.values():
        if display_key(player.username) != key:
            continue
        if match is not None or _owner_key(player) is None:
            return None
        match = player
    if match and match.fully_ready and getattr(match, "logged_in", True):
        return match
    return None


def is_visible_to(target, viewer):
    social = get_social(target)
    key = _owner_key(viewer)
    if key is None or _owner_key(target) is None or social.ignores.has(key):
        return False
    return social.private_filter == 0 or (
        social.private_filter == 1 and social.friends.has(key)
    )


def notify_friends_login(session, players_dict):
    key = _owner_key(session)
    if key is None:
        return
    for other in players_dict.values():
        if other is session or not other.fully_ready or _owner_key(other) is None:
            continue
        if get_social(other).friends.has(key):
            _send_friend_presence(other, session.username, WORLD_ID)
        if get_social(session).friends.has(_owner_key(other)):
            _send_friend_presence(session, other.username, WORLD_ID)


def _send_friend_presence(session, friend_name: str, world_id: int):
    """Push a single-entry UPDATE_FRIENDLIST (online or offline)."""
    _send(session, *wire.friends([friend_name], world_id, WORLD_NAME, OSRS_PLATFORM),
          f"FRIEND_PRESENCE({friend_name},w={world_id})")


# ===================================================================
#  Client→Server handlers
# ===================================================================

def _add_contact(session, name, contacts, label):
    key = display_key(name)
    names = get_social(session).names
    if not key or key == display_key(session.username) or (names and names.ambiguous(key)):
        return False
    if contacts.has(key):
        return False
    if len(contacts) >= 400:
        _send_social_message(session, f"Your {label} list is full.")
        return False
    return contacts.add(name)


def handle_friendlist_add(session, name, players_dict):
    target = _find_session_by_name(players_dict, name)
    if target:
        name = target.username
    if _add_contact(session, name, get_social(session).friends, "friend"):
        world = WORLD_ID if target else 0
        _send(session, *wire.friends([name], world, WORLD_NAME, OSRS_PLATFORM, added=True),
              "FRIENDLIST_ADD")


def handle_friendlist_del(session, name, players_dict):
    get_social(session).friends.remove(name)


def handle_ignorelist_add(session, name, players_dict):
    target = _find_session_by_name(players_dict, name)
    if _add_contact(session, target.username if target else name, get_social(session).ignores, "ignore"):
        _send_full_ignore_snapshot(session)


def handle_ignorelist_del(session, name, players_dict):
    get_social(session).ignores.remove(name)
    _send_full_ignore_snapshot(session)


def handle_message_private(session, message, players_dict):
    name, huff_data = message
    codec = getattr(session.player_info_state, "huffman", None)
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
    if target is None or _owner_key(session) is None:
        _send_social_message(session, "That player is not online.")
        return

    # Check if the target has us on their ignore list
    target_social = get_social(target)
    if target_social.ignores.has(_owner_key(session)):
        # Silently drop — sender still gets echo (OpenRune behavior)
        _send_pm_echo(session, name, text, codec)
        return

    # Deliver to the target
    counter = _next_pm_counter()
    _send(target, *wire.private(session.username, WORLD_ID, counter, 0, text, codec),
          f"PM_RECV(from={session.username})")

    # Echo back to sender (MessagePrivateEcho)
    _send_pm_echo(session, name, text, codec)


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


def _send_pm_echo(session, recipient, text, codec):
    _send(session, *wire.echo(recipient, text, codec), f"PM_ECHO(to={recipient})")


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
        data = social.legacy.copy()
        friends, ignores = social.friends.saved(), social.ignores.saved()
        if friends or ignores:
            data.update(friends=friends, ignores=ignores)
        return data or None

    def load(self, session, data):
        social = get_social(session)
        social.legacy = dict(data) if isinstance(data, dict) else {"unresolved": data}
        for field in ("friends", "ignores"):
            entries = social.legacy.pop(field, [])
            if not isinstance(entries, list):
                social.legacy["unresolved_" + field] = entries
                entries = []
            setattr(social, field, Contacts(entries))


class SocialPlugin(PluginScript):
    """Self-contained wiring — zero edits to the engine processes.
    OpenRune equivalents: SessionStateEvent hooks (LoginScript) +
    MessageConsumerProvider handler listing + CharacterModule
    pipeline binding."""

    def startup(self, bus, server):
        self.server = server
        self.names = SocialNames()
        repository = getattr(server, "character_repository", None)
        if repository is not None:
            for name in repository.saved_usernames():
                self.names.register(name)
        # Lifecycle hooks
        bus.subscribe_unbound("session_login", self._on_session_login)
        bus.subscribe_unbound("session_engine_login",
                              self._on_engine_login)
        bus.subscribe_unbound("session_logout", self._on_logout)

        # Packet handlers
        reg = server.packet_registry
        register_social_handler(reg, "FRIENDLIST_ADD", handle_friendlist_add)
        register_social_handler(reg, "FRIENDLIST_DEL", handle_friendlist_del)
        register_social_handler(reg, "IGNORELIST_ADD", handle_ignorelist_add)
        register_social_handler(reg, "IGNORELIST_DEL", handle_ignorelist_del)
        register_social_handler(reg, "MESSAGE_PRIVATE", handle_message_private)
        register_social_handler(reg, "SET_CHATFILTERSETTINGS", handle_set_chatfiltersettings)

        # Persistence
        server.persistence_registry.register(SocialPersistence())

    def _on_session_login(self, session, send):
        self.names.register(session.username)
        get_social(session).names = self.names
        send_social_login(session, send)

    def _on_engine_login(self, session, players):
        notify_friends_login(session, players)

    def _on_logout(self, session, players):
        name = session.username
        key = _owner_key(session)
        for other in players.values():
            if other is session or not other.fully_ready or not other.logged_in:
                continue
            if not get_social(other).friends.has(key):
                continue
            try:
                _send_friend_presence(other, name, world_id=0)
            except Exception:
                logger.exception("Offline notification failed for %s", other.username)
                self.server.logout_process.queue_logout(other, reason="friend_presence_error")
