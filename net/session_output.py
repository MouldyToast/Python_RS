"""Frame a game packet once, in the caller's send order."""


def send(session, prot, payload, ctx, *, write=None):
    """Login can supply a batch sink. Ordinary sends go straight to the stream."""
    packet = session.packet_writer.send_raw(prot, payload, context=ctx)
    sink = session.writer.write if write is None else write
    sink(packet)
    return packet
