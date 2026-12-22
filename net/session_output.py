"""Frame a game packet once, in the caller's send order."""
import logging

logger = logging.getLogger(__name__)


def send(session, prot, payload, ctx, *, write=None):
    """Login can supply a batch sink. Ordinary sends go straight to the stream."""
    packet = session.packet_writer.send_raw(prot, payload, context=ctx)
    sink = session.writer.write if write is None else write
    sink(packet)
    return packet


def send_world_update(session, deliver, *args, **kwargs):
    """A world change is already committed. Isolate each observer's output."""
    try:
        deliver(session, *args, **kwargs)
    except Exception:
        logger.exception("World update failed for %s", session.username)
        # Framing may already have advanced the stream. Let disconnect handle logout.
        try:
            session.writer.close()
        except Exception:
            logger.exception("Failed to close stream for %s", session.username)
