"""Shared built-in casting and per-item charge state for powered staves."""

from api.combat.attack_registry import MagicWeapon
from api.combat.combat_commons import ANIM_PRIO_ATTACK, MagicAttackStyle, SYNTH_SPELLFAIL
from api.combat.combat_position import edge_distance
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.inv_plugin.combat_equipment_ops import after_equipment_change
from api.player_output.output import (
    _broadcast_proj_anim, _observers_of, _play_player_anim,
    _send_npc_spotanim, _send_player_spotanim, _synth_sound,
)
from api.player_output.ui_api import mes
from api.stats.stats import STAT_MAGIC, add_magic_defensive_xp, add_magic_xp
from engine.game.inv import inv_add
from engine.game.item import item_meta, item_stack
from engine.game.loc_world import _send_sound_area_to
from engine.game.proj_types import ProjAnimType, SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT, proj_end_time
from engine.game.projectile import create_projectile, tile_distance

PRESET_TEXT = "Preset items cannot be used for this."
PROJECTILE = ProjAnimType(
    start_height=92, end_height=60, delay=51, angle=16, progress=64,
    length_adjustment=-5, step_multiplier=10,
)


def restricted(item):
    meta = item_meta(item) or {}
    return any(meta.get(key) for key in ("preset", "untradeable", "unbankable"))


def plain_amount(inv, obj_id):
    return sum(item[1] for item in inv if item and item[0] == obj_id and not restricted(item))


def take_plain(inv, obj_id, amount):
    for slot, item in enumerate(inv):
        if not amount:
            break
        if item is None or item[0] != obj_id or restricted(item):
            continue
        take = min(amount, item[1])
        left = item[1] - take
        inv[slot] = item_stack(obj_id, left, item_meta(item)) if left else None
        amount -= take


def refund_resources(inv, server, refunds):
    """Check all stackable refunds before adding any of them."""
    stacks = {}
    for item in inv:
        if item and not item_meta(item):
            stacks.setdefault(item[0], item[1])
    if sum(obj_id not in stacks for obj_id, _ in refunds) > inv.free_space():
        return False
    if any(stacks.get(obj_id, 0) + count > 0x7fffffff for obj_id, count in refunds):
        return False
    for obj_id, count in refunds:
        inv_add(inv, server, obj_id, count)
    return True


class PoweredStaff(MagicWeapon):
    owns_attack_delay = True
    attack_range = 7
    attack_speed = 4
    cast_height = 92
    impact_height = 92
    full_ids = ()
    warning_interval = 0

    def __init__(self, server):
        self.server = server
        self.manager = server.weapon_attack_manager
        self.uncharged_by_charged = dict(self.pairs)
        self.charged_by_uncharged = {uncharged: charged for charged, uncharged in self.pairs}
        self.item_ids = self.uncharged_by_charged.keys() | self.charged_by_uncharged.keys()

    def charges_of(self, item):
        if item is None:
            return 0
        fallback = self.max_charges if item[0] in self.full_ids else 0
        value = (item_meta(item) or {}).get(self.charges_key, fallback)
        return min(self.max_charges, max(0, value)) if type(value) is int else 0

    def with_charges(self, item, value):
        value = max(0, min(self.max_charges, value))
        obj_id = item[0]
        uncharged_id = self.uncharged_by_charged.get(obj_id, obj_id)
        meta = dict(item_meta(item) or {})
        if value:
            meta[self.charges_key] = value
            obj_id = self.charged_by_uncharged[uncharged_id]
        else:
            meta.pop(self.charges_key, None)
            obj_id = uncharged_id
        return item_stack(obj_id, item[1], meta)

    def use_charge(self, session, staff, remaining):
        left = remaining - 1
        updated = self.with_charges(staff, left)
        session.worn[WEARPOS_RIGHTHAND] = updated
        if updated[0] != staff[0]:
            after_equipment_change(self.server.combat_system.equip_ctx, session, preserve_special=True)
        if left == 0:
            mes(session, self.ran_out_message)
        elif self.warning_interval and left % self.warning_interval == 0:
            mes(session, f"Your {self.name} has {left:,} charges left.")

    def roll_accurate_hit(self, session, target, maximum):
        return self.manager.roll_staff_max_hit(session, target, maximum), False

    def on_hit_landed(self, caster, target, damage, tick, proc):
        pass

    def attack(self, session, target, attack, tick=0):
        staff = session.worn[WEARPOS_RIGHTHAND]
        remaining = self.charges_of(staff)
        if not remaining or staff[0] not in self.uncharged_by_charged:
            mes(session, self.no_charges_message)
            self.manager.stop_combat(session)
            return False

        self.use_charge(session, staff, remaining)
        state = session.combat
        self.manager.set_next_attack_delay(state, tick, self.attack_speed)
        _play_player_anim(session, state, self.cast_animation, ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, self.cast_graphic, height=self.cast_height)
        self.send_sound(session, session.cur_x, session.cur_z, session.cur_level, 178)
        end = proj_end_time(PROJECTILE, max(1, edge_distance(session, target)))
        launch = create_projectile(session, target, PROJECTILE, spotanim=self.travel_graphic, end_time=end)
        _broadcast_proj_anim(session, launch, target=target)

        accurate = self.manager.roll_staff_accuracy(session, target, attack.style)
        damage, proc = 0, False
        graphic, height = SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT
        if accurate:
            maximum = max(self.minimum_max_hit, session.stats[STAT_MAGIC][0] // 3 + self.max_hit_offset)
            damage, proc = self.roll_accurate_hit(session, target, maximum)
            damage = min(target.hp, damage)
            graphic = self.proc_graphic if proc else self.impact_graphic
            height = self.cast_height if proc else self.impact_height
        _send_npc_spotanim(session, target.index, graphic, height=height, delay=end)
        self.send_sound(session, target.cur_x, target.cur_z, target.level,
                        1460 if accurate else SYNTH_SPELLFAIL, end)
        if accurate:
            award_xp = add_magic_defensive_xp if attack.style is MagicAttackStyle.Longrange else add_magic_xp
            award_xp(session, damage)

        def landed(caster, _state, npc, applied, landing_tick):
            if accurate and caster.hp > 0:
                self.on_hit_landed(caster, npc, applied, landing_tick, proc)

        # TSPS PoweredStaff.ticksFor plus CombatFactory's NPC processing tick.
        self.manager.queue_magic_hit(
            session, state, target, damage, end, (end + 29) // 30 + 1, tick=tick,
            on_land=landed, target_life=(target, target.spawn_generation), splash=not accurate,
        )
        return self.manager.continue_combat(session)

    @staticmethod
    def send_sound(session, x, z, level, sound, delay=0):
        for observer in _observers_of(x, z, level):
            if observer is not session and tile_distance(observer.cur_x, observer.cur_z, x, z) <= 15:
                _send_sound_area_to(observer, sound, x, z, level, delay=delay, range_tiles=10, drop_off=0)
        # The browser plays synth packets for the local listener.
        _synth_sound(session, sound, delay=delay)
