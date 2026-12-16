from api.player.dialogue.align.text_alignment import TextAlignment
from engine.plugin.module.plugin_module import PluginModule


class DialogueModule(PluginModule):
    def bind(self, bindings):
        bindings.bind(TextAlignment, TextAlignment)
