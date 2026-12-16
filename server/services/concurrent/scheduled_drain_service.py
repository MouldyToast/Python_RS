from server.services.concurrent.scheduled_service import ScheduledService


class ScheduledDrainService(ScheduledService):
    """Keep processing work during shutdown signals until thread cleanup."""
