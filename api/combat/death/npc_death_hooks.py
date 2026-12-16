from collections.abc import Set

from api.death.npc_death_kill_hook import NpcDeathKillContext, NpcDeathKillHook


class NpcDeathHooks:
    def __init__(self, hooks: Set[NpcDeathKillHook]):
        self._kill_hooks = sorted(hooks, key=lambda hook: hook.priority, reverse=True)

    def on_kill(self, context: NpcDeathKillContext):
        for hook in self._kill_hooks:
            hook.on_kill(context)
