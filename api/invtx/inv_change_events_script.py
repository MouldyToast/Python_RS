from api.invtx.player_inv_changed_event import InvChangeInterceptor
from engine.events.event_bus import EventBus
from engine.plugin.scripts.plugin_script import PluginScript


class InvChangeEventsScript(PluginScript):
    def __init__(self, event_bus: EventBus, interceptor: InvChangeInterceptor):
        self.event_bus = event_bus
        self.interceptor = interceptor

    def startup(self, context):
        self.interceptor.event_bus = self.event_bus

    def shutdown(self, context):
        self.interceptor.event_bus = None
