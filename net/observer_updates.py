"""Delivery boundary shared by the actor and world entity encoders."""


def after_write(pending, commit):
    """Standalone encoders commit immediately. Live ticks share a callback list."""
    if pending is None:
        commit()
    else:
        pending.append(commit)
