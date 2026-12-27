"""Public and paid King Black Dragon lever journeys on the original terrain."""

import logging
from math import isfinite
from types import SimpleNamespace

from api.account.character.persistence_registry import PersistenceSegment
from api.bank.bank_storage import add_banked_item, tab_of_slot
from api.combat.npc_targeting import disengage_on_logout
from api.config.refs import varbits
from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings
from api.mechanics.service_payment import COINS, pay_split_fee
from api.player_output.dialogs import Dialogue, mesbox
from api.player_output.output import _send_player_spotanim, _synth_sound
from api.player_output.ui_api import has_modal, mes, spam
from engine.game.inv import INV_BANK, _get_inv, get_inv, inv_add_all, inv_count, inv_refresh
from engine.game.loc_world import locs_for
from engine.game.movement import action_position, run_movement, telejump
from engine.game.player_queue import is_delayed
from engine.game.teleport import TELE_GFX, TELE_GFX_HEIGHT, TELE_START_ANIM, can_teleport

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
        if lever:
            def enter():
                if lever.active:
                    self._confirm(session, lever, LAIR)

            request = SimpleNamespace(boss="king-black-dragon", handled=False, enter=enter)
            self.server.bus.publish_unbound("echo_boss_entry", session=session, request=request)
            if not request.handled:
                enter()

    def _exit_handler(self, session, info, **_):
        lever = self._lever(session, info, False)
        if lever:
            self._confirm(session, lever, OUTSIDE)

    def _private(self, session, info, interaction=None, **_):
        lever = self._lever(session, info, True)
        if lever and session.hp > 0 and session.combat.dying_ticks < 0:
            dialogue = Dialogue.for_loc(session, interaction, valid=lambda: lever.active)
            dialogue.start(self._prompt, lever)

    def _prompt(self, dialogue, lever):
        answer = yield dialogue.choice("Enter a private King Black Dragon lair?",
                                       ("Pay 50,000 coins.", "Cancel."))
        if answer == 1:
            self._confirm(dialogue.session, lever, LAIR, paid=True)

    def _confirm(self, player, lever, destination, *, paid=False):
        origin = action_position(player)
        area = player.private_area

        def valid():
            return (lever.active and action_position(player) == origin and player.private_area is area
                    and not is_delayed(player) and not player.combat.teleporting
                    and (destination != LAIR or self.manager.session_for_player(player) is None)
                    and not getattr(player, "kbd_payment", None)
                    and can_teleport(player))

        resumed = False

        def resume():
            nonlocal resumed
            if not resumed and valid() and not has_modal(player):
                resumed = True
                Dialogue(player, valid=valid).start(self._prompt, lever)

        consumed = False

        def consume():
            nonlocal consumed
            consumed = True

        def proceed():
            if consumed or not valid():
                return
            consume()
            if paid:
                tab = 0
                if inv_count(_get_inv(player), COINS) < FEE:
                    guard = SimpleNamespace(locked=False, resume=resume, feature="kbd-instance")
                    self.server.bus.publish_unbound("bank_pin_guard", session=player, request=guard)
                    if guard.locked or not valid():
                        return
                    bank = get_inv(player, INV_BANK)
                    slot = next((i for i, item in enumerate(bank) if item and item[0] == COINS), None)
                    if slot is None:
                        return
                    tab = tab_of_slot(player, bank, slot)
                carried = pay_split_fee(player, FEE)
                if carried is None:
                    return
                player.kbd_payment = (carried, tab)
            self._pull(player, destination, paid, origin, area)

        if valid():
            request = SimpleNamespace(handled=False, proceed=proceed, refused=consume, recheck=valid)
            self.server.bus.publish_unbound("teleport_confirm", session=player, request=request)
            if not request.handled:
                proceed()

    def _pull(self, player, destination, paid, origin, area):
        entering = destination == LAIR
        world = locs_for(player, self.server.loc_world)

        def steps(p):
            yield 1
            disengage_on_logout(self.server.npc_world, p)
            combat = p.combat
            combat.teleporting = True
            combat.target_index = None
            combat.incoming_hits.clear()
            combat.player_retaliate_queue.clear()
            p.player_info_state.set_sequence(2140)
            if not paid:
                spam(p, "You pull the lever...")
            p.varps.set_varbit(varbits.busy, 1)
            yield 1
            world.swap_if_live(*(ENTRANCE if entering else LAIR), 1816 if entering else 1817, 88,
                               duration=4)
            _synth_sound(p, 2400)
            yield 1
            p.player_info_state.set_sequence(TELE_START_ANIM)
            _send_player_spotanim(p, TELE_GFX, height=TELE_GFX_HEIGHT)
            _synth_sound(p, 200)
            yield 3

        def finish(p, arrived):
            completed = (arrived and p.logged_in and p.hp > 0 and p.combat.dying_ticks < 0
                         and p.private_area is area and action_position(p) == origin)
            try:
                if completed and not paid:
                    telejump(p, *destination)
                    direction = "into" if entering else "out of"
                    spam(p, f"... and teleport {direction} the Dragon's lair.")
            finally:
                p.varps.set_varbit(varbits.busy, 0)
                p.combat.teleporting = False
            if not completed:
                if not p.logged_in and action_position(p) == origin:
                    p.cur_x, p.cur_z, p.cur_level = OUTSIDE if paid else destination
                if paid:
                    self._refund(p)
                return
            if not entering:
                if area is not None:
                    self.manager.leave(p, area, self._tick())
                return
            if paid and not self._admit(p):
                return
            self.server.bus.publish_unbound("diary_task", session=p, diary="wilderness",
                                            task=LairDiary.task)

        try:
            run_movement(player, 6, steps, finish)
        except Exception:
            if paid:
                self._refund(player)
            raise
        if paid and player.kbd_payment is not None:
            if getattr(player, "_movement_script", None) is None:
                self._refund(player)
                mes(player, "The private lair could not be opened.")
                return
            carried, _ = player.kbd_payment
            for amount, name in ((carried, "inventory"), (FEE - carried, "bank")):
                if amount:
                    inv_refresh(player, _get_inv(player) if name == "inventory" else get_inv(player, INV_BANK))
                    spam(player, f"Payment has been taken from your {name}: {amount:,} x Coins")

    def _spawn(self, room):
        return self.manager.npcs.spawn_at(room, KING, *SPAWN)

    def _admit(self, player):
        room = None
        if self.manager.session_for_player(player) is None:
            try:
                room = self.manager.open_area(player, self.key, prepare=self._spawn, destination=LAIR)
            except Exception:
                logger.exception("KBD admission failed")
        if room is None:
            self._refund(player, drop=OUTSIDE)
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
        return True

    def _death(self, npc, **_):
        room = getattr(npc, "private_area", None)
        if (room is None or room.key != self.key or npc.type_id != KING or room.destroyed
                or self.manager.npcs.instance_id(npc) != room.id):
            return
        timing = SimpleNamespace(ticks=16)
        self.server.bus.publish_unbound("npc_respawn_ticks", npc=npc, timing=timing)
        ticks = timing.ticks
        delay = max(1, int(ticks)) if isinstance(ticks, (int, float)) and isfinite(ticks) and ticks > 0 else 16

        def respawn():
            if room.occupants and not self.manager.npcs.members(room.id):
                self._spawn(room)

        self.manager.schedule(delay, respawn, session=room)

    def _player_death(self, session, **_):
        room = session.private_area
        if room is not None and room.key == self.key:
            self.manager.leave(session, room, self._tick())
