from server.services.service import Service


class ResourceService(Service):
    """Keep this resource available until its dependants have shut down."""
