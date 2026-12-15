"""Shared built-in casting and per-item charge state for powered staves."""

from api.combat.attack_registry import MagicWeapon
from api.combat.combat_commons import ANIM_PRIO_ATTACK, MagicAttackStyle, SYNTH_SPELLFAIL
from api.combat.combat_position import edge_distance
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.inv_plugin.combat_equipment_ops import after_equipment_change
from api.parsers.powered_staff_definitions import cast_profile
from api.player_output.output import (
    _broadcast_proj_anim, _observers_of, _play_player_anim,
    _send_npc_spotanim, _send_player_spotanim, _synth_sound,
)
from api.player_output.ui_api import mes
from api.stats.stats import STAT_MAGIC, add_magic_defensive_xp, add_magic_xp
from engine.game.inv import inv_add
from engine.game.item import item_meta, item_stack
from engine.game.loc_world import _send_sound_area_to
from engine.game.proj_types import SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT, proj_end_time
from engine.game.projectile import create_projectile, tile_distance

PRESET_TEXT = "Preset items cannot be used for this."
_CAST = cast_profile()
PROJECTILE = _CAST["projectile"]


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


def refunds_fit(inv, refunds):
    """Check all stackable refunds before adding any of them."""
    stacks = {}
    for item in inv:
        if item and not item_meta(item):
            stacks.setdefault(item[0], item[1])
    if sum(obj_id not in stacks for obj_id, _ in refunds) > inv.free_space():
        return False
    return all(stacks.get(obj_id, 0) + count <= 0x7fffffff for obj_id, count in refunds)


def refund_resources(inv, server, refunds):
    if not refunds_fit(inv, refunds):
        return False
    for obj_id, count in refunds:
        inv_add(inv, server, obj_id, count)
    return True


class PoweredStaff(MagicWeapon):
    owns_attack_delay = True
    attack_range = _CAST["attack_range"]
    attack_speed = _CAST["attack_speed"]
    projectile = PROJECTILE
    cast_sound = _CAST["cast_sound"]
    cast_graphic = _CAST["cast_graphic"]
    cast_height = _CAST["cast_height"]
    impact_sound = _CAST["impact_sound"]
    impact_at_landing = _CAST["impact_at_landing"]
    land_sound = _CAST["land_sound"]
    defend_on_impact = _CAST["defend_on_impact"]
    impact_height = _CAST["impact_height"]
    full_ids = ()
    warning_interval = _CAST["warning_interval"]
    swap_when_empty = _CAST["swap_when_empty"]
    ran_out_message = None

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
            if self.swap_when_empty:
                obj_id = uncharged_id
        return item_stack(obj_id, item[1], meta)

    def use_charge(self, session, staff, remaining):
        left = remaining - 1
        updated = self.with_charges(staff, left)
        session.worn[WEARPOS_RIGHTHAND] = updated
        self.charge_used(session)
        if updated[0] != staff[0]:
            after_equipment_change(self.server.combat_system.equip_ctx, session, preserve_special=True)
        if left == 0 and self.ran_out_message:
            mes(session, self.ran_out_message)
        elif self.warning_interval and left % self.warning_interval == 0:
            mes(session, f"Your {self.name} has {left:,} charges left.")

    def charge_used(self, session):
        pass

    def base_max_hit(self, session):
        return max(self.minimum_max_hit, session.stats[STAT_MAGIC][0] // 3 + self.max_hit_offset)

    def hit_delay(self, distance, end):
        # TSPS PoweredStaff.ticksFor plus CombatFactory's NPC processing tick.
        return (end + 29) // 30 + 1

    def roll_accuracy(self, session, target, style):
        return self.manager.roll_staff_accuracy(session, target, style)

    def roll_accurate_hit(self, session, target, maximum):
        return self.manager.roll_staff_max_hit(session, target, maximum), False

    def projectile_end(self, distance):
        return proj_end_time(self.projectile, max(1, distance))

    def send_impact_sound(self, session, target, sound, delay):
        self.send_sound(session, target.cur_x, target.cur_z, target.level, sound, delay)

    def on_hit_landed(self, caster, target, damage, tick, proc):
        pass

    def start_cast(self, session, target, *, play_sound=True):
        state = session.combat
        _play_player_anim(session, state, self.cast_animation, ANIM_PRIO_ATTACK)
        if self.cast_graphic is not None:
            _send_player_spotanim(session, self.cast_graphic, height=self.cast_height)
        if play_sound and self.cast_sound is not None:
            self.send_sound(session, session.cur_x, session.cur_z, session.cur_level, self.cast_sound)
        distance = edge_distance(session, target)
        end = self.projectile_end(distance)
        launch = create_projectile(session, target, self.projectile, spotanim=self.travel_graphic, end_time=end)
        _broadcast_proj_anim(session, launch, target=target)

        return distance, end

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
        distance, end = self.start_cast(session, target)

        accurate = self.roll_accuracy(session, target, attack.style)
        damage, proc = 0, False
        graphic, height = SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT
        if accurate:
            damage, proc = self.roll_accurate_hit(session, target, self.base_max_hit(session))
            damage = min(target.hp, damage)
            graphic = self.proc_graphic if proc else self.impact_graphic
            height = self.cast_height if proc else self.impact_height
        sound = self.impact_sound if accurate else SYNTH_SPELLFAIL
        if not self.impact_at_landing:
            _send_npc_spotanim(session, target.index, graphic, height=height, delay=end)
            self.send_impact_sound(session, target, sound, end)
        if accurate:
            award_xp = add_magic_defensive_xp if attack.style is MagicAttackStyle.Longrange else add_magic_xp
            award_xp(session, damage)

        def landed(caster, _state, npc, applied, landing_tick):
            if self.impact_at_landing and caster.hp > 0 and npc.hp > 0:
                if graphic is not None:
                    _send_npc_spotanim(caster, npc.index, graphic, height=height)
                if sound is not None:
                    for observer in _observers_of(npc.cur_x, npc.cur_z, npc.level):
                        _send_sound_area_to(observer, sound, npc.cur_x, npc.cur_z, npc.level,
                                            range_tiles=10, drop_off=0)
            if self.land_sound is not None and caster.hp > 0:
                _synth_sound(caster, self.land_sound)
            if accurate and caster.hp > 0:
                self.on_hit_landed(caster, npc, applied, landing_tick, proc)

        self.manager.queue_magic_hit(
            session, state, target, damage, end, self.hit_delay(distance, end), tick=tick,
            on_land=landed, target_life=(target, target.spawn_generation), splash=not accurate,
            defend_on_impact=self.defend_on_impact,
        )
        return self.manager.continue_combat(session)

    @staticmethod
    def send_sound(session, x, z, level, sound, delay=0):
        for observer in _observers_of(x, z, level):
            if observer is not session and tile_distance(observer.cur_x, observer.cur_z, x, z) <= 15:
                _send_sound_area_to(observer, sound, x, z, level, delay=delay, range_tiles=10, drop_off=0)
        # The browser plays synth packets for the local listener.
        _synth_sound(session, sound, delay=delay)
