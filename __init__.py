# content/ — self-registering plugin scripts.
#
# Every PluginScript subclass found under this package is automatically
# discovered and started by event_bus.load_plugins("content", bus, server).
#
# To add a new feature:
#   1. Create content/my_feature.py
#   2. Define a class that inherits PluginScript
#   3. Implement startup(self, bus, server)
#   4. Register handlers via script_dsl functions
#
# The plugin starts automatically — no manual wiring needed.
