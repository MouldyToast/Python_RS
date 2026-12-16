from api.npc.hit.npc_damage_contributor import NpcDamageContributor


class EntityHitModule:
    @staticmethod
    def bind(bindings):
        bindings.new_set_binding(NpcDamageContributor)
