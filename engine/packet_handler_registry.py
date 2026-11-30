"""Client packet handlers keyed by protocol revision and opcode.

OpenRune equivalent: MessageConsumerProvider.kt +
GameMessageConsumerRepositoryBuilder. OpenRune's mapping is explicit
too (each handler listed in MessageConsumerProvider); the difference
is handlers are registered here by PluginScript.startup() instead of
by @Inject constructor listing.

PlayerInputProcess consults this registry as the FALLBACK after its
existing elif chain — core packets (movement, if_button, NPC/loc ops)
stay in the chain; the registry is for packets added by content
features.

Features register handlers during startup:

    class SocialPlugin(PluginScript):
        def startup(self, bus, server):
            reg = server.packet_registry
            reg.register(ClientProt.FRIENDLIST_ADD[0], handle_friendlist_add)

Handler signature: handler(session, payload, players)
  - session: the PlayerSession
  - payload: raw decoded packet bytes
  - players: the _players dict (for features needing other sessions)
A handler that doesn't need `players` just ignores the argument.
Register native handlers with revision=243. Existing registrations
default to 239 while their packets still pass through the input adapter.
"""
import logging

logger = logging.getLogger("rsprox.packets")

__all__ = ["PacketHandlerRegistry"]


class PacketHandlerRegistry:

    def __init__(self):
        self._handlers = {}

    def register(self, opcode, handler, *, revision=239):
        """Register a handler function for a client packet opcode.
        Duplicate registration within a revision is a startup error."""
        key = (revision, opcode)
        if key in self._handlers:
            existing = self._handlers[key]
            raise ValueError(
                f"Revision {revision} opcode {opcode} already registered to {existing}, "
                f"cannot register {handler}")
        self._handlers[key] = handler
        logger.debug("Packet handler for revision %s opcode %s: %s", revision, opcode, handler)

    def get(self, opcode, *, revision=239):
        """Return the handler for this revision and opcode, or None."""
        return self._handlers.get((revision, opcode))
