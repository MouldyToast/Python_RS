"""Public and paid King Black Dragon lever journeys on the original terrain."""

import logging

from api.account.character.persistence_registry import PersistenceSegment
from api.bank.bank_storage import VARBIT_CURRENT_TAB, VARBIT_TAB_SIZE, add_banked_item, tab_of_slot
from api.config.refs import varbits
from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings
from api.mechanics.service_payment import COINS, pay_split_fee
from api.player_output.dialogs import Dialogue, mesbox
from api.player_output.ui_api import mes, spam
from content.generic.locs import levers
from engine.game.inv import INV_BANK, _get_inv, get_inv, inv_add_all, inv_count, inv_refresh
from engine.game.loc_world import locs_for
from engine.game.movement import action_position, telejump
from engine.game.player_queue import is_delayed

logger = logging.getLogger(__name__)
ENTRANCE = (3067, 10253, 0)
OUTSIDE = (3067, 10254, 0)
LAIR = (2271, 4680, 0)
SPAWN = (2269, 4697)
KING = 239
FEE = 50_000
WARNING = "Any items you leave in here will be lost."


def inside_lair(x, z, level):
    return level == 0 and 2240 <= x <= 2303 and 4672 <= z <= 4735


register_settings(InstanceSettings(
    key="kbd", region_ids=[], boundary=inside_lair, exit_coord=OUTSIDE,
    destroy_when_empty=True, boss_npcs=[KING], ground_lifetime=3000, leave_on_teleport=True,
    enter_objects=(1816,), exit_objects=(1817,),
))


class KbdFee(PersistenceSegment):
    """A mid-pull snapshot already contains the debit. Restore it once on login."""
    key = "kbd_fee_owed"

    def __init__(self, return_coins):
        self.return_coins = return_coins

    def save(self, session):
        amount = getattr(session, "kbd_fee_owed", 0)
        if getattr(session, "kbd_payment", None) is not None:
            amount += FEE
        return amount or None

    def load(self, session, data):
        if type(data) is int and data > 0:
            session.kbd_fee_owed = data

    def after_varps(self, session, data):
        owed = getattr(session, "kbd_fee_owed", 0)
        if owed:
            session.kbd_fee_owed = 0
            self.return_coins(session, owed)


class LairDiary(PersistenceSegment):
    """Wilderness easy entry task. Count and started varbits are shared by the tier."""
    key = "wilderness_kbd_entry"
    task = "enter-the-king-black-dragon-s-lair"

    def save(self, session):
        return getattr(session, self.key, None)

    def load(self, session, data):
        if data is True:
            setattr(session, self.key, True)

    def complete(self, session, diary, task):
        if diary != "wilderness" or task != self.task or self.save(session):
            return
        setattr(session, self.key, True)
        mes(session, "<col=dc143c>Well done! You have completed an easy task in the Wilderness area. "
                     "Your Achievement Diary has been updated.</col>")
        session.varps.set_varbit(6323, session.varps.get_varbit(6323) + 1)
        session.varps.set_varbit(4457, 1)


class KbdInstanceScript(InstanceScript):
    key = "kbd"

    def configure(self, bus, server):
        server.persistence_registry.register(KbdFee(self._return_coins))
        diary = LairDiary()
        server.persistence_registry.register(diary)
        bus.subscribe_unbound("diary_task", diary.complete)
        bus.subscribe("loc_op5", 1816, self._private)
        bus.subscribe_unbound("npc_death", self._death)
        bus.subscribe_unbound("player_death_finish", self._player_death)

    def _return_coins(self, player, amount, *, bank_tab=None, drop=None):
        if not amount:
            return
        if bank_tab is None:
            inv = _get_inv(player)
            if inv_add_all(inv, self.server, [(COINS, amount)]):
                if player.logged_in:
                    inv_refresh(player, inv)
                return
        if bank_tab is not None or player.varps.get_varbit(varbits.ironman) != 2:
            bank = get_inv(player, INV_BANK)
            for tab in ((bank_tab, 0) if bank_tab else (0,)):
                if add_banked_item(player, self.server, bank, COINS, amount, tab=tab, ignore_capacity=True):
                    if player.logged_in:
                        inv_refresh(player, bank)
                    return
        if not player.logged_in:
            player.kbd_fee_owed = getattr(player, "kbd_fee_owed", 0) + amount
            return
        self.server.ground_objs.add(COINS, amount, *(drop or action_position(player)[:3]),
                                     receiver=player.username, despawn_ticks=300, tick=self._tick())

    def _refund(self, player, *, drop=None):
        payment = getattr(player, "kbd_payment", None)
        if payment is None:
            return
        player.kbd_payment = None
        carried, tab = payment
        self._return_coins(player, FEE - carried, bank_tab=tab, drop=drop)
        self._return_coins(player, carried, drop=drop)

    def _lever(self, player, info, entering):
        tile = ENTRANCE if entering else LAIR
        if (info["x"], info["z"], player.cur_level) != tile or is_delayed(player):
            return None
        if entering and self.manager.session_for_player(player) is not None:
            return None
        world = locs_for(player, self.server.loc_world)
        return world.capture_loc(*tile, 1816 if entering else 1817)

    def _enter_handler(self, session, info, **_):
        lever = self._lever(session, info, True)
        if lever and levers.can_pull(session, lever):
            levers.pull(self.server, session, lever, ENTRANCE, LAIR,
                        message="You pull the lever...", landed="... and teleport into the Dragon's lair.",
                        on_arrival=self._credit)

    def _exit_handler(self, session, info, **_):
        lever = self._lever(session, info, False)
        if not lever or not levers.can_pull(session, lever):
            return
        room = session.private_area

        def leave(player):
            if room is not None and room.key == self.key:
                self.manager.leave(player, room, self._tick())

        levers.pull(self.server, session, lever, LAIR, OUTSIDE,
                    message="You pull the lever...", landed="... and teleport out of the Dragon's lair.",
                    on_arrival=leave)

    def _credit(self, player):
        self.server.bus.publish_unbound("diary_task", session=player, diary="wilderness", task=LairDiary.task)

    def _private(self, session, info, interaction=None, **_):
        lever = self._lever(session, info, True)
        if (not lever or session.hp <= 0 or session.combat.dying_ticks >= 0
                or session.combat.teleporting or getattr(session, "kbd_payment", None)):
            return
        origin = action_position(session)

        def valid():
            return (lever.active and action_position(session) == origin and session.private_area is None
                    and self.manager.session_for_player(session) is None
                    and not getattr(session, "kbd_payment", None))

        dialogue = Dialogue.for_loc(session, interaction, valid=valid)
        dialogue.start(self._prompt, lever)

    def _prompt(self, dialogue, lever):
        answer = yield dialogue.choice("Enter a private King Black Dragon lair?",
                                       ("Pay 50,000 coins.", "Cancel."))
        player = dialogue.session
        if answer == 1 and levers.can_pull(player, lever):
            self._pay_private(player, lever)

    def _pay_private(self, player, lever):
        inv = _get_inv(player)
        bank = None
        tab = 0
        if inv_count(inv, COINS) < FEE:
            bank = get_inv(player, INV_BANK)
            slot = next((i for i, item in enumerate(bank) if item and item[0] == COINS), None)
            if slot is None:
                return
            tab = tab_of_slot(player, bank, slot)
        # Roll back exact slots only if the pull cannot start. Once it starts
        # other actions can change the containers, so refund into live stacks.
        before = [(bag, bag.slots.copy(), bag.modified.copy()) for bag in (inv, bank) if bag is not None]
        tabs = {}
        if bank is not None:
            tabs = {key: player.varps.get_varbit(key)
                    for key in (*VARBIT_TAB_SIZE.values(), VARBIT_CURRENT_TAB)}
        try:
            carried = pay_split_fee(player, FEE)
            if carried is None:
                return
            player.kbd_payment = (carried, tab)
            if not levers.pull(self.server, player, lever, ENTRANCE, None, on_arrival=self._admit,
                               on_cancel=self._refund, logout_tile=OUTSIDE):
                raise RuntimeError("Private lever pull did not start")
        except Exception:
            player.kbd_payment = None
            for bag, slots, modified in before:
                bag.slots[:] = slots
                bag.modified = modified
            for key, value in tabs.items():
                player.varps.set_varbit(key, value)
            logger.exception("KBD payment rolled back")
            mes(player, "The private lair could not be opened.")
            return
        for amount, name, bag in ((carried, "inventory", inv), (FEE - carried, "bank", bank)):
            if amount:
                inv_refresh(player, bag)
                spam(player, f"Payment has been taken from your {name}: {amount:,} x Coins")

    def _spawn(self, room):
        return self.manager.npcs.spawn_at(room, KING, *SPAWN)

    def _admit(self, player):
        room = None
        origin = action_position(player)
        if self.manager.session_for_player(player) is None:
            try:
                room = self.manager.open_area(player, self.key, prepare=self._spawn, destination=LAIR)
            except Exception:
                logger.exception("KBD admission failed")
        if room is None:
            self._refund(player, drop=OUTSIDE)
            if (player.logged_in and player.hp > 0 and player.combat.dying_ticks < 0
                    and action_position(player) == origin and self.manager.session_for_player(player) is None):
                telejump(player, *OUTSIDE)
                mes(player, "The private lair could not be opened.")
            return False
        player.kbd_payment = None
        warning = f"<col=7f0000>{WARNING}</col>"
        prompt = mesbox(player, warning, None, continued=False)
        mes(player, f"<col=ef1020>{WARNING}</col>")

        def enable():
            if (player.private_area is room and player.logged_in and player.hp > 0
                    and player.pending_chat is prompt):
                mesbox(player, warning, None)

        self.manager.schedule(2, enable, session=room)
        self._credit(player)

    def _death(self, npc, **_):
        room = getattr(npc, "private_area", None)
        if (room is None or room.key != self.key or npc.type_id != KING or room.destroyed
                or self.manager.npcs.instance_id(npc) != room.id):
            return

        def respawn():
            if room.occupants and not self.manager.npcs.members(room.id):
                self._spawn(room)

        self.manager.schedule(16, respawn, session=room)

    def _player_death(self, session, **_):
        room = session.private_area
        if room is not None and room.key == self.key:
            self.manager.leave(session, room, self._tick())
