"""Zulrah's named attacks and instance-driven BossSpec phases."""

from api.bosses.dsl.boss_dsl import ability, boss, phase
from api.bosses.spec.damage_expr import Accuracy, Roll
from api.bosses.spec.effect import Anim, Hit, Projectile, Run, Scripted, Sequence, Sound, Wait

from .mechanics import FORMS, ZulrahFight
from .rotations import CLOSING, OPENING, ROTATIONS, ROTATION_PHASES


npc_ids = list(FORMS.values())


def _script(method, *args):
    return Scripted(lambda engine: method(engine.encounter.instance_run.script, *args))


def _shot(style, graphic, launch, impact):
    def visible_effects(engine):
        player = engine.session
        fight = engine.encounter.instance_run.script
        if fight.can_see(player.cur_x, player.cur_z):
            return effects
        return None

    def venom_on_arrival(engine, hit):
        engine.encounter.instance_run.script.venom_on_arrival(hit)

    effects = Sequence((
        Sound(launch),
        Sound(impact, delay=90),
        Projectile(
            graphic, travel=(368, 48, 40, 0, 50, 0, 0),
            hit=Hit(Accuracy(Roll(0, 41)), style), hit_delay=3,
            on_hit_queued=venom_on_arrival,
        ),
    ))
    return ability(
        _script(ZulrahFight.face_player), Anim(5069), Scripted(visible_effects), Wait(3),
    )


def _phase_effects(current_phase):
    spits = {"clouds", "snakeling"}
    for index, (kind, *args) in enumerate(current_phase.steps):
        if kind in ("ranged", "magic"):
            attack = Scripted(lambda engine, style=kind: Run(
                engine.encounter.instance_run.script.normal_attack_style(style)
            ))
            for _ in range(args[0]):
                yield attack
        elif kind == "jad":
            first, count = args
            other = "magic" if first == "ranged" else "ranged"
            for attack in range(count):
                yield Run(first if attack % 2 == 0 else other)
        elif kind == "melee":
            yield Run("tail")
        elif kind == "wait":
            yield Wait(args[0])
        elif kind in spits:
            yield _script(ZulrahFight.spit, kind, args[0])
            yield Wait(3)
            steps = current_phase.steps
            following = steps[index + 1][0] if index + 1 < len(steps) else None
            if following not in spits and following != "wait":
                yield Wait(1)
        else:
            raise ValueError(f"Unknown Zulrah phase step: {kind}")


def _zulrah_spec():
    def begin(engine):
        run = engine.encounter.instance_run
        run.script.begin(run)

    phases = {"opening": OPENING, "closing": CLOSING}
    for names, rotation in zip(ROTATION_PHASES, ROTATIONS, strict=True):
        phases.update(zip(names, rotation, strict=True))

    abilities = {
        "ranged": _shot("ranged", 1044, 213, 224),
        "magic": _shot("magic", 1046, 162, 163),
        "tail": ability(
            _script(ZulrahFight.aim_tail), Wait(5),
            _script(ZulrahFight.strike_tail), Wait(2),
            _script(ZulrahFight.aim_tail), Wait(5),
            _script(ZulrahFight.strike_tail, True), Wait(3),
        ),
    }
    for name, current_phase in phases.items():
        if current_phase is OPENING:
            entry = (Scripted(begin), Wait(11))
        else:
            entry = (
                _script(ZulrahFight.dive), Wait(3),
                _script(ZulrahFight.resurface, current_phase), Wait(3),
            )
        abilities[name] = Sequence((*entry, *_phase_effects(current_phase)))

    return boss(
        "npc.snakeboss_boss_ranged", "npc.snakeboss_boss_melee", "npc.snakeboss_boss_magic",
        abilities=abilities,
        phases={name: phase(entry=name, lock_movement=True) for name in phases},
        instance_driven=True,
    )


spec = _zulrah_spec()
