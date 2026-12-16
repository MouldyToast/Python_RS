"""Al Kharid toll gate, following TSPS AlKharidGate.plugin.js at d0aa2a86."""

from api.player_output.dialogs import choice_dialog, npc_dialogue, player_dialogue
from api.script.script_dsl import on_op_loc
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import INV_INVENTORY, get_inv, inv_has, inv_remove, inv_send
from engine.game.loc_world import _send_synth_sound
from engine.game.movement import force_walk, process_movement
from engine.game.entity.pathing_entity import delay
from engine.game.player_queue import queue_action

from api.locs.door_state import Loc

COINS = 995
TOLL = 10
PRINCE_QUEST = 273
FREE_PASS_STAGE = 100
BORDER_GUARDS = (4287, 4288)
GATE_SOUND = 69
INVISIBLE_WALL = 38848
OPEN_LEFT = 1573
OPEN_RIGHT = 1574
CLOSED = (Loc(44598, 3268, 3227, 0, 0, 0), Loc(44599, 3268, 3228, 0, 0, 0))
TOLL_VARIANTS = (44052, 44053)
CLOSE_DELAY = 2


class AlKharidGate(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        self.displayed = ()
        bus.subscribe_unbound("door:toggle", self.intercept)
        for loc_id in TOLL_VARIANTS:
            on_op_loc(bus, 4, loc_id, self.pay_toll)

    def intercept(self, request):
        if request["handled"] or request["loc"] not in CLOSED:
            return
        request["handled"] = True
        session, dispatcher, loc = request["session"], request["dispatcher"], request["loc"]
        if not self._can_cross(session, loc):
            return
        if session.varps.get_varp(PRINCE_QUEST) >= FREE_PASS_STAGE:
            self._cross(session, loc, from_click=True)
        else:
            self._dialogue(session, dispatcher, loc)

    def pay_toll(self, session, dispatcher, info, **_):
        loc = next((leaf for leaf in CLOSED if leaf[:3] == (
            info.get("base_id"), info["x"], info["z"])), None)
        if loc is not None:
            self._pay_and_cross(session, dispatcher, loc, from_click=True)

    def _can_cross(self, session, loc):
        combat = getattr(session, "combat", None)
        if (session.is_delayed or getattr(session, "force_walk_only", False)
                or (combat is not None and getattr(combat, "dying_ticks", -1) >= 0)):
            return False
        if (session.cur_level != loc.level or abs(session.cur_x - loc.x) > 1
                or abs(session.cur_z - loc.z) > 1):
            return False
        world = self.server.loc_world
        return all(world.live_loc_is(leaf.x, leaf.z, leaf.level, leaf.id) == (leaf.shape, leaf.angle)
                   for leaf in CLOSED)

    def _dialogue(self, session, dispatcher, loc):
        guard_id = BORDER_GUARDS[0 if session.cur_x < loc.x else 1]

        def guard(text, callback=None):
            npc_dialogue(session, guard_id, "Border Guard", text, callback)

        def answer(pick):
            if pick == 1:
                player_dialogue(session, "No, thank you. I'll walk around.",
                                lambda: guard("Ok suit yourself."))
            elif pick == 2:
                player_dialogue(session, "Who does my money go to?",
                                lambda: guard("The money goes to the city of Al-Kharid."))
            elif pick == 3:
                player_dialogue(session, "Yes, ok.",
                                lambda: self._pay_and_cross(session, dispatcher, loc, from_click=False))

        def choices():
            choice_dialog(session, "Select an Option", (
                "No thank you, I'll walk around.", "Who does my money go to?", "Yes, ok.",
            ), answer)

        player_dialogue(session, "Can I come through this gate?",
                        lambda: guard("You must pay a toll of 10 gold coins to pass.", choices))

    def _pay_and_cross(self, session, dispatcher, loc, *, from_click):
        if not self._can_cross(session, loc):
            return
        backpack = get_inv(session, INV_INVENTORY)
        if not inv_has(backpack, COINS, TOLL):
            if from_click:
                dispatcher.send_message(session, "You don't have enough coins.")
            else:
                player_dialogue(session, "Oh dear, I don't actually seem to have enough money.")
            return
        inv_remove(backpack, COINS, TOLL)
        inv_send(session, backpack)
        dispatcher.send_message(session, "You pay the guard.")
        self._cross(session, loc, from_click=from_click)

    def _cross(self, session, clicked, *, from_click):
        world = self.server.loc_world
        if not self.displayed:
            north_clicked = clicked == CLOSED[1]
            blockers = tuple(leaf._replace(id=INVISIBLE_WALL) for leaf in CLOSED)
            left = CLOSED[0].moved(OPEN_LEFT, (-1, 0), 3)
            right = CLOSED[1].moved(OPEN_LEFT if north_clicked else OPEN_RIGHT, (-1, 0), 1)
            self.displayed = (*blockers, left, right)
            world.begin_loc_overlay(CLOSED, self.displayed)

        def close(_):
            world.end_loc_overlay(CLOSED, self.displayed)
            self.displayed = ()

        world.schedule_revert(("al-kharid-gate", CLOSED), close, CLOSE_DELAY)
        _send_synth_sound(session, GATE_SOUND)

        start = (session.cur_x, session.cur_z, session.cur_level)
        destination_x = clicked.x if session.cur_x < clicked.x else clicked.x - 1

        def walk(player):
            if (player.cur_x, player.cur_z, player.cur_level) == start:
                force_walk(player, destination_x, start[1])

        if from_click:
            walk(session)
            process_movement(session, self.server.map_loader)
        else:
            delay(session, 1)
            queue_action(session, 1, walk)
