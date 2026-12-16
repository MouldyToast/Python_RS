"""Revision 243 client packet handlers keyed by opcode.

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
        def __init__(self, packets: PacketHandlerRegistry):
            self.packets = packets

        def startup(self, context):
            reg = self.packets
            from net.protocol import register_social_handler
            register_social_handler(reg, "FRIENDLIST_ADD", handle_friendlist_add)

Handler signature: handler(session, payload, players)
  - session: the PlayerSession
  - payload: raw decoded packet bytes
  - players: the _players dict (for features needing other sessions)
A handler that doesn't need `players` just ignores the argument.
"""
import logging

logger = logging.getLogger("rsprox.packets")

__all__ = ["PacketHandlerRegistry"]


class PacketHandlerRegistry:

    def __init__(self):
        self._handlers = {}

    def register(self, opcode, handler):
        """Register a handler function for a client packet opcode.
        Duplicate registration is a startup error."""
        if opcode in self._handlers:
            existing = self._handlers[opcode]
            raise ValueError(
                f"Opcode {opcode} already registered to {existing}, "
                f"cannot register {handler}")
        self._handlers[opcode] = handler
        logger.debug("Packet handler for opcode %s: %s", opcode, handler)

    def get(self, opcode):
        """Return the handler for this opcode, or None."""
        return self._handlers.get(opcode)
