"""TSPS Rondache equipment effects and instant Shield Slam in the native hit queue."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState
from api.combat.hit.npc_hit_processor import apply_pending_hits
from content.combat.effects import rondache as effects
from content.combat.specials import rondache
from engine.interact.interaction_state import InteractionState, NpcTarget


class RondacheTests(TestCase):
    def setUp(self):
        self.varbits = {16438: 0}
        self.varps = {300: 650, 301: 1}
        self.session = SimpleNamespace(
            cur_x=3200, cur_z=3200, cur_level=0, player_index=1,
            combat=CombatState(target_index=17), action_delay=999,
            worn=[None] * 14, stats={0: [80, 0]},
            varps=SimpleNamespace(get_varbit=lambda id: self.varbits.get(id, 0),
                                  set_varbit=self.varbits.__setitem__, get_varp=self.varps.get),
        )
        self.session.worn[5] = (34719, 1)

    def select(self, npc, world):
        target = NpcTarget(npc)
        self.session.interaction = InteractionState(
            "npc", 2, "npc_op2", npc.type_id, pathing_target=npc,
            target_is_present=lambda: target.is_present(world, self.session.cur_level),
        )

    def test_mitigation_uses_positive_damage_and_caps_charges(self):
        self.varbits[16438] = 18
        with patch.object(effects, "_flush_varps") as flush:
            self.assertEqual(effects.apply_rondache(self.session, 0), 0)
            self.assertEqual(effects.apply_rondache(self.session, 1), 0)
            self.assertEqual(self.varbits[16438], 19)
            self.assertEqual(effects.apply_rondache(self.session, 5), 3)
            self.assertEqual(self.varbits[16438], 20)
            self.assertEqual(effects.apply_rondache(self.session, 5), 3)
            self.assertEqual(flush.call_count, 2)
            self.session.worn[5] = None
            self.assertEqual(effects.apply_rondache(self.session, 5), 5)

    def test_slam_bypasses_delay_and_lands_next_tick(self):
        target = SimpleNamespace(index=17, type_id=100, dead=False, hp=70, cur_x=3201,
                                 cur_z=3200, level=0, size=1, spawn_generation=1)
        stats = SimpleNamespace(defence_bonus=Mock(return_value=25))
        equipment = SimpleNamespace(stance_type_style=Mock(return_value=("slash", "accurate")))
        npcs = {17: target}
        server = SimpleNamespace(
            tick=50, npc_world=SimpleNamespace(get=npcs.get, collision=None),
            combat_system=SimpleNamespace(equipment=equipment, npc_combat={100: stats}),
        )
        self.select(target, server.npc_world)
        self.varbits[16438] = 20
        self.session.worn[3] = (5698, 1)
        with patch.object(rondache, "in_multiway", return_value=True), \
             patch.object(rondache, "worn_bonuses", return_value={2: 6}), \
             patch.object(rondache, "melee_attack_prayer_pct", return_value=100), \
             patch.object(rondache, "npc_effective_level", return_value=20), \
             patch.object(rondache, "randint", side_effect=lambda low, high: high if high > 4000 else low) as roll, \
             patch.object(rondache, "_play_player_anim") as animate, \
             patch.object(rondache, "_send_player_spotanim") as graphic, \
             patch.object(rondache, "add_combat_xp") as xp, \
             patch("api.combat.hit.npc_hit_processor.land_hit", return_value=24) as land:
            for reason in ("replaced", "respawned"):
                with self.subTest(reason=reason), patch.object(rondache, "_msg") as message:
                    if reason == "replaced":
                        npcs[17] = SimpleNamespace(**vars(target))
                    else:
                        npcs[17] = target
                        target.spawn_generation += 1
                    rondache.activate(server, self.session)
                    self.assertEqual(self.varbits[16438], 20)
                    self.assertFalse(self.session.combat.pending_hits)
                    message.assert_called_once_with(self.session, "You need a target to use Shield Slam.")
                    xp.assert_not_called()
            self.select(target, server.npc_world)
            rondache.activate(server, self.session)
            self.assertEqual([call.args[1] for call in roll.call_args_list], [91 * 190, 29 * 89])
            stats.defence_bonus.assert_called_once_with("crush")
            self.assertEqual(animate.call_args.args[2], 15108)
            graphic.assert_called_once_with(self.session, 4422)
            xp.assert_called_once_with(self.session, "accurate", 24)
            self.assertEqual(self.varbits[16438], 0)
            self.assertEqual(self.varps, {300: 650, 301: 1})
            state = self.session.combat
            self.assertEqual(self.session.action_delay, 999)
            apply_pending_hits(server, None, None, self.session, state, 50)
            land.assert_not_called()
            apply_pending_hits(server, None, None, self.session, state, 51)
            self.assertEqual(land.call_args.args[-1], 24)
            self.assertFalse(state.pending_hits)

    def test_failed_activation_keeps_charges(self):
        self.varbits[16438] = 9
        target = SimpleNamespace(index=17, type_id=100, spawn_generation=1, dead=False, hp=70, level=0, size=1, cur_x=3203, cur_z=3200)
        server = SimpleNamespace(tick=50, npc_world=SimpleNamespace(get={17: target}.get, collision=None))
        self.select(target, server.npc_world)
        with patch.object(rondache, "_msg") as message, patch.object(rondache, "in_multiway", return_value=True):
            rondache.activate(server, self.session)
            message.assert_called_once_with(self.session, "Your rondache needs at least 10 charges to use Shield Slam.")
            self.varbits[16438] = 10
            rondache.activate(server, self.session)
        self.assertEqual(self.varbits[16438], 10)
        self.assertFalse(self.session.combat.pending_hits)
