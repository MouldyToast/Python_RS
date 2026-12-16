from engine.game.cheat.cheat import Cheat
from engine.game.cheat.cheat_handler import CheatHandler


class CheatCommandMap:
    def __init__(self, commands=None):
        self.commands = {} if commands is None else commands

    def execute(self, player, command, args):
        handler = self[command]
        if handler is None:
            return False
        handler.action(Cheat(player, command, args))
        return True

    def __getitem__(self, name):
        return self.commands.get(name)

    def put(self, name, handler: CheatHandler):
        self.commands[name] = handler

    def __setitem__(self, name, handler: CheatHandler):
        if name in self.commands:
            raise ValueError(f"Command {name!r} is already registered")
        self.put(name, handler)

    def remove_by_loader(self, loader):
        keys = [k for k, v in self.commands.items() if v.registrant is loader]
        for key in keys:
            del self.commands[key]
        return len(keys)
