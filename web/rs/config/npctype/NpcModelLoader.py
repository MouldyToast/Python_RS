"""Build the merged, recoloured and retextured NPC bind model before animation."""

from .NpcType import npc_type_has_model
from web.export_scene import load_mesh
from web.player_model import merge_player_meshes, recolor_mesh, retexture_mesh


def get_model_data(cache, npc, *, include_skins=False):
    if not npc_type_has_model(npc):
        return None
    parts = []
    for model_id in npc.models:
        part = load_mesh(cache, model_id, include_skins=include_skins)
        parts.append(part)
    mesh = merge_player_meshes(parts, include_skins=include_skins, authored_layers=False)
    for src, dst in zip(npc.recol_s, npc.recol_d):
        recolor_mesh(mesh, {src: dst})
    for src, dst in zip(npc.retex_s, npc.retex_d):
        retexture_mesh(mesh, {src: dst})
    return mesh
