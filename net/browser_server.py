"""Serve the standalone Python_RS browser and its local game WebSocket."""

import argparse
import base64
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from functools import cached_property, lru_cache
import gzip
from threading import Lock, local
from http import HTTPStatus
import json
import logging
from pathlib import Path
import re
import sqlite3
import struct
from time import monotonic, perf_counter
from urllib.parse import parse_qs, urlsplit
import zlib

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
from websockets.datastructures import Headers
from websockets.http11 import Response

from api.combat.combat_commons.bas_anim_data import WEAPON_STANCES_PATH, resolve_bas
from config import CURRENT_REVISION, RSPROX_HOME
from engine.game.inv import INV_INVENTORY
from engine.game.zone_updates import zone_key
from net.worldentity_info import tracked_world_views
from net.player_info import PlayerInfoState
from net.native_client_r243 import LoginRejected, NativeClientR243, npc_build_base
from net.protocol_defs_r243 import ServerProt

logger = logging.getLogger(__name__)
asset_logger = logger.getChild("assets")

WEB_ROOT = Path(__file__).resolve().parents[1] / "web"
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/game/utils/rotation.js": ("game/utils/rotation.js", "text/javascript; charset=utf-8"),
    "/game/movement/NpcMovementSync.js": ("game/movement/NpcMovementSync.js", "text/javascript; charset=utf-8"),
    "/game/movement/PlayerMovementSync.js": ("game/movement/PlayerMovementSync.js", "text/javascript; charset=utf-8"),
    "/game/movement/NpcClientTick.js": ("game/movement/NpcClientTick.js", "text/javascript; charset=utf-8"),
    "/game/ecs/RenderGlide.js": ("game/ecs/RenderGlide.js", "text/javascript; charset=utf-8"),
    "/game/npc/NpcInstanceFlushController.js": ("game/npc/NpcInstanceFlushController.js", "text/javascript; charset=utf-8"),
    "/game/ClientState.js": ("game/ClientState.js", "text/javascript; charset=utf-8"),
    "/network/packet/ServerBinaryDecoder.js": ("network/packet/ServerBinaryDecoder.js", "text/javascript; charset=utf-8"),
    "/common/instance/InstanceTypes.js": ("common/instance/InstanceTypes.js", "text/javascript; charset=utf-8"),
    "/game/OsrsClient.js": ("game/OsrsClient.js", "text/javascript; charset=utf-8"),
    "/game/ecs/NpcEcs.js": ("game/ecs/NpcEcs.js", "text/javascript; charset=utf-8"),
    "/game/sync/BitStream.js": ("game/sync/BitStream.js", "text/javascript; charset=utf-8"),
    "/game/sync/NpcExactMove.js": ("game/sync/NpcExactMove.js", "text/javascript; charset=utf-8"),
    "/game/sync/NpcFaceTile.js": ("game/sync/NpcFaceTile.js", "text/javascript; charset=utf-8"),
    "/game/sync/NpcUpdateDecoder.js": ("game/sync/NpcUpdateDecoder.js", "text/javascript; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/game/login/LoginRenderer.js": ("game/login/LoginRenderer.js", "text/javascript; charset=utf-8"),
    "/game/login/renderer/font.js": ("game/login/renderer/font.js", "text/javascript; charset=utf-8"),
    "/game/login/renderer/assets.js": ("game/login/renderer/assets.js", "text/javascript; charset=utf-8"),
    "/game/login/renderer/flames.js": ("game/login/renderer/flames.js", "text/javascript; charset=utf-8"),
    "/game/login/renderer/constants.js": ("game/login/renderer/constants.js", "text/javascript; charset=utf-8"),
    "/game/login/renderer/layout/geometry.js": ("game/login/renderer/layout/geometry.js", "text/javascript; charset=utf-8"),
    "/game/login/renderer/layout/updateLayout.js": ("game/login/renderer/layout/updateLayout.js", "text/javascript; charset=utf-8"),
    "/game/login/renderer/render/titleScene.js": ("game/login/renderer/render/titleScene.js", "text/javascript; charset=utf-8"),
    "/rs/texture/SpriteTextureLoader.js": ("rs/texture/SpriteTextureLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/defaults/DefaultsGroup.js": ("rs/config/defaults/DefaultsGroup.js", "text/javascript; charset=utf-8"),
    "/rs/config/defaults/GraphicsDefaults.js": ("rs/config/defaults/GraphicsDefaults.js", "text/javascript; charset=utf-8"),
    "/rs/font/BitmapFont.js": ("rs/font/BitmapFont.js", "text/javascript; charset=utf-8"),
    "/rs/sprite/SpriteLoader.js": ("rs/sprite/SpriteLoader.js", "text/javascript; charset=utf-8"),
    "/game/login/LoginState.js": ("game/login/LoginState.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/login.js": ("network/serverConnection/login.js", "text/javascript; charset=utf-8"),
    "/rs/util/ColorUtil.js": ("rs/util/ColorUtil.js", "text/javascript; charset=utf-8"),
    "/rs/scene/SceneTileModel.js": ("rs/scene/SceneTileModel.js", "text/javascript; charset=utf-8"),
    "/floor.js": ("floor.js", "text/javascript; charset=utf-8"),
    "/camera.js": ("camera.js", "text/javascript; charset=utf-8"),
    "/scene.js": ("scene.js", "text/javascript; charset=utf-8"),
    "/scene_actor.js": ("scene_actor.js", "text/javascript; charset=utf-8"),
    "/render/npc/NpcPriorityPass.js": ("render/npc/NpcPriorityPass.js", "text/javascript; charset=utf-8"),
    "/render/npc/NpcRenderTemplate.js": ("render/npc/NpcRenderTemplate.js", "text/javascript; charset=utf-8"),
    "/render/npc/DynamicNpcAnimLoader.js": ("render/npc/DynamicNpcAnimLoader.js", "text/javascript; charset=utf-8"),
    "/render/npc/AsyncNpcPoseCache.js": ("render/npc/AsyncNpcPoseCache.js", "text/javascript; charset=utf-8"),
    "/npc_pose_cache.js": ("npc_pose_cache.js", "text/javascript; charset=utf-8"),
    "/rs/config/floortype/UnderlayFloorType.js": ("rs/config/floortype/UnderlayFloorType.js", "text/javascript; charset=utf-8"),
    "/rs/config/floortype/OverlayFloorType.js": ("rs/config/floortype/OverlayFloorType.js", "text/javascript; charset=utf-8"),
    "/rs/config/floortype/FloorTypeLoader.js": ("rs/config/floortype/FloorTypeLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/player/PlayerDesignColors.json": ("rs/config/player/PlayerDesignColors.json", "application/json; charset=utf-8"),
    "/rs/cache/loader/Dat2CacheLoaderFactory.js": ("rs/cache/loader/Dat2CacheLoaderFactory.js", "text/javascript; charset=utf-8"),
    "/rs/config/EntityOps.js": ("rs/config/EntityOps.js", "text/javascript; charset=utf-8"),
    "/rs/config/objtype/ObjStackability.js": ("rs/config/objtype/ObjStackability.js", "text/javascript; charset=utf-8"),
    "/rs/config/objtype/ObjType.js": ("rs/config/objtype/ObjType.js", "text/javascript; charset=utf-8"),
    "/rs/config/objtype/ObjTypeLoader.js": ("rs/config/objtype/ObjTypeLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/idktype/IdkTypeLoader.js": ("rs/config/idktype/IdkTypeLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/idktype/IdkType.js": ("rs/config/idktype/IdkType.js", "text/javascript; charset=utf-8"),
    "/rs/config/player/PlayerModelLoader.js": ("rs/config/player/PlayerModelLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/player/PlayerAppearance.js": ("rs/config/player/PlayerAppearance.js", "text/javascript; charset=utf-8"),
    "/rs/config/player/Equipment.js": ("rs/config/player/Equipment.js", "text/javascript; charset=utf-8"),
    "/rs/model/ModelAnimation.js": ("rs/model/ModelAnimation.js", "text/javascript; charset=utf-8"),
    "/rs/model/skeletal/SkeletalSeq.js": ("rs/model/skeletal/SkeletalSeq.js", "text/javascript; charset=utf-8"),
    "/rs/model/skeletal/Curve.js": ("rs/model/skeletal/Curve.js", "text/javascript; charset=utf-8"),
    "/rs/model/seq/FrameInterpolation.js": ("rs/model/seq/FrameInterpolation.js", "text/javascript; charset=utf-8"),
    "/rs/cache/Archive.js": ("rs/cache/Archive.js", "text/javascript; charset=utf-8"),
    "/rs/cache/CacheIndex.js": ("rs/cache/CacheIndex.js", "text/javascript; charset=utf-8"),
    "/rs/cache/Container.js": ("rs/cache/Container.js", "text/javascript; charset=utf-8"),
    "/rs/compression/CompressionType.js": ("rs/compression/CompressionType.js", "text/javascript; charset=utf-8"),
    "/rs/compression/Bzip2.js": ("rs/compression/Bzip2.js", "text/javascript; charset=utf-8"),
    "/rs/compression/Gzip.js": ("rs/compression/Gzip.js", "text/javascript; charset=utf-8"),
    "/rs/compression/wasm-bz2/module.js": ("rs/compression/wasm-bz2/module.js", "text/javascript; charset=utf-8"),
    "/rs/compression/wasm-bz2/module.wasm": ("rs/compression/wasm-bz2/module.wasm", "application/wasm"),
    "/rs/model/ModelData.js": ("rs/model/ModelData.js", "text/javascript; charset=utf-8"),
    "/rs/model/TextureMapper.js": ("rs/model/TextureMapper.js", "text/javascript; charset=utf-8"),
    "/rs/model/ModelLoader.js": ("rs/model/ModelLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/npctype/NpcModelLoader.js": ("rs/config/npctype/NpcModelLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/npctype/NpcType.js": ("rs/config/npctype/NpcType.js", "text/javascript; charset=utf-8"),
    "/rs/config/npctype/NpcTypeLoader.js": ("rs/config/npctype/NpcTypeLoader.js", "text/javascript; charset=utf-8"),
    "/rs/model/seq/SeqFrame.js": ("rs/model/seq/SeqFrame.js", "text/javascript; charset=utf-8"),
    "/rs/model/seq/SeqBaseLoader.js": ("rs/model/seq/SeqBaseLoader.js", "text/javascript; charset=utf-8"),
    "/rs/model/skeletal/SkeletalBase.js": ("rs/model/skeletal/SkeletalBase.js", "text/javascript; charset=utf-8"),
    "/rs/model/skeletal/SkeletalSeqLoader.js": ("rs/model/skeletal/SkeletalSeqLoader.js", "text/javascript; charset=utf-8"),
    "/rs/io/ByteBuffer.js": ("rs/io/ByteBuffer.js", "text/javascript; charset=utf-8"),
    "/rs/config/seqtype/SeqType.js": ("rs/config/seqtype/SeqType.js", "text/javascript; charset=utf-8"),
    "/rs/config/seqtype/SeqTypeLoader.js": ("rs/config/seqtype/SeqTypeLoader.js", "text/javascript; charset=utf-8"),
    "/rs/model/seq/SeqFrameLoader.js": ("rs/model/seq/SeqFrameLoader.js", "text/javascript; charset=utf-8"),
    "/rs/model/SceneryLighting.js": ("rs/model/SceneryLighting.js", "text/javascript; charset=utf-8"),
    "/rs/scene/SceneNormals.js": ("rs/scene/SceneNormals.js", "text/javascript; charset=utf-8"),
    "/rs/scene/WallDecorationOffset.js": ("rs/scene/WallDecorationOffset.js", "text/javascript; charset=utf-8"),
    "/game/PlayerAnimController.js": ("game/PlayerAnimController.js", "text/javascript; charset=utf-8"),
    "/game/ecs/PlayerEcs.js": ("game/ecs/PlayerEcs.js", "text/javascript; charset=utf-8"),
    "/game/scene/ActorFootprint.js": ("game/scene/ActorFootprint.js", "text/javascript; charset=utf-8"),
    "/game/scene/PlaneResolver.js": ("game/scene/PlaneResolver.js", "text/javascript; charset=utf-8"),
    "/render/shaders/includes/height-map.js": ("render/shaders/includes/height-map.js", "text/javascript; charset=utf-8"),
    "/game/scene/BridgeHeightSampler.js": ("game/scene/BridgeHeightSampler.js", "text/javascript; charset=utf-8"),
    "/game/scene/TileSurface.js": ("game/scene/TileSurface.js", "text/javascript; charset=utf-8"),
    "/render/loader/SdMapDataLoader.js": ("render/loader/SdMapDataLoader.js", "text/javascript; charset=utf-8"),
    "/game/plugins/animationsmoothing/exclusions.js": ("game/plugins/animationsmoothing/exclusions.js", "text/javascript; charset=utf-8"),
    "/render/player/PlayerDrawBatch.js": ("render/player/PlayerDrawBatch.js", "text/javascript; charset=utf-8"),
    "/render/player/PlayerPoseTexture.js": ("render/player/PlayerPoseTexture.js", "text/javascript; charset=utf-8"),
    "/render/buffer/SceneBuffer.js": ("render/buffer/SceneBuffer.js", "text/javascript; charset=utf-8"),
    "/render/DrawRange.js": ("render/DrawRange.js", "text/javascript; charset=utf-8"),
    "/render/buffer/VertexBuffer.js": ("render/buffer/VertexBuffer.js", "text/javascript; charset=utf-8"),
    "/render/player/LabelPose.js": ("render/player/LabelPose.js", "text/javascript; charset=utf-8"),
    "/render/render/anim/npc2.js": ("render/render/anim/npc2.js", "text/javascript; charset=utf-8"),
    "/render/render/textures/setup.js": ("render/render/textures/setup.js", "text/javascript; charset=utf-8"),
    "/render/render/anim/npc.js": ("render/render/anim/npc.js", "text/javascript; charset=utf-8"),
    "/render/player/PlayerRenderer.js": ("render/player/PlayerRenderer.js", "text/javascript; charset=utf-8"),
    "/render/MapGeometryUpload.js": ("render/MapGeometryUpload.js", "text/javascript; charset=utf-8"),
    "/render/render/streaming.js": ("render/render/streaming.js", "text/javascript; charset=utf-8"),
    "/render/render/streaming2.js": ("render/render/streaming2.js", "text/javascript; charset=utf-8"),
    "/render/WebGLMapSquare.js": ("render/WebGLMapSquare.js", "text/javascript; charset=utf-8"),
    "/render/loader/HdTerrainGaps.js": ("render/loader/HdTerrainGaps.js", "text/javascript; charset=utf-8"),
    "/scene_geometry.js": ("scene_geometry.js", "text/javascript; charset=utf-8"),
    "/render/render/instance.js": ("render/render/instance.js", "text/javascript; charset=utf-8"),
    "/rs/scene/SceneBuilder.js": ("rs/scene/SceneBuilder.js", "text/javascript; charset=utf-8"),
    "/rs/scene/Scene.js": ("rs/scene/Scene.js", "text/javascript; charset=utf-8"),
    "/rs/util/HeightCalc.js": ("rs/util/HeightCalc.js", "text/javascript; charset=utf-8"),
    "/rs/scene/entity/LocEntity.js": ("rs/scene/entity/LocEntity.js", "text/javascript; charset=utf-8"),
    "/rs/scene/LocPacketAnimation.js": ("rs/scene/LocPacketAnimation.js", "text/javascript; charset=utf-8"),
    "/rs/model/Model.js": ("rs/model/Model.js", "text/javascript; charset=utf-8"),
    "/render/loc/SceneLocs.js": ("render/loc/SceneLocs.js", "text/javascript; charset=utf-8"),
    "/rs/config/loctype/LocModelLoader.js": ("rs/config/loctype/LocModelLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/loctype/LocType.js": ("rs/config/loctype/LocType.js", "text/javascript; charset=utf-8"),
    "/rs/config/loctype/LocTypeLoader.js": ("rs/config/loctype/LocTypeLoader.js", "text/javascript; charset=utf-8"),
    "/rs/map/MapFileLoader.js": ("rs/map/MapFileLoader.js", "text/javascript; charset=utf-8"),
    "/rs/map/MapFileIndex.js": ("rs/map/MapFileIndex.js", "text/javascript; charset=utf-8"),
    "/game/MapManager.js": ("game/MapManager.js", "text/javascript; charset=utf-8"),
    "/terrain_cache.js": ("terrain_cache.js", "text/javascript; charset=utf-8"),
    "/common/utils/DeviceUtil.js": ("common/utils/DeviceUtil.js", "text/javascript; charset=utf-8"),
    "/game/Caches.js": ("game/Caches.js", "text/javascript; charset=utf-8"),
    "/render/render/tick.js": ("render/render/tick.js", "text/javascript; charset=utf-8"),
    "/render/render/draw2.js": ("render/render/draw2.js", "text/javascript; charset=utf-8"),
    "/render/render/tick2.js": ("render/render/tick2.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/Overlay.js": ("ui/devoverlay/Overlay.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/HitsplatOverlay.js": ("ui/devoverlay/HitsplatOverlay.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/HealthBarOverlay.js": ("ui/devoverlay/HealthBarOverlay.js", "text/javascript; charset=utf-8"),
    "/render/render/overlays2.js": ("render/render/overlays2.js", "text/javascript; charset=utf-8"),
    "/render/render/overlays4.js": ("render/render/overlays4.js", "text/javascript; charset=utf-8"),
    "/game/worker/NpcPoseJob.js": ("game/worker/NpcPoseJob.js", "text/javascript; charset=utf-8"),
    "/game/worker/SparseRetry.js": ("game/worker/SparseRetry.js", "text/javascript; charset=utf-8"),
    "/game/worker/RenderDataWorker.js": ("game/worker/RenderDataWorker.js", "text/javascript; charset=utf-8"),
    "/game/worker/RenderDataWorkerPool.js": ("game/worker/RenderDataWorkerPool.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
LOGIN_ERRORS = {
    3: "Username or password is incorrect.",
    5: "That character is already logged in.",
    6: "The game server is using a different revision.",
}


async def send(ws, message_type, **data):
    await ws.send(json.dumps({"type": message_type, **data}))


def obj_name(game, obj_id):
    definition = game.entity_defs.objs.get(obj_id)
    return definition.name if definition else f"Item {obj_id}"


def visible_ground_items(game, session):
    registry = game.ground_objs
    for item in registry._by_uid.values():
        if (zone_key(item.x, item.z, item.level) not in session.visible_zone_keys
                or not registry.is_visible(item, session.cur_level, session.username)):
            continue
        definition = game.entity_defs.objs.get(item.obj_id)
        primary_take = not definition or (definition.ops.get(3) or "Take").casefold() == "take"
        target = registry.find_visible(item.obj_id, item.x, item.z, item.level, session.username)
        yield {"uid": item.uid, "name": obj_name(game, item.obj_id), "count": item.count,
               "x": item.x, "z": item.z, "take": primary_take and target is item}


def scenery_vars(varps, selectors):
    varbits, direct_varps = selectors
    return {
        "varbits": {ident: value for ident in varbits
                    if varps.store.get(ident) is not None and (value := varps.get_varbit(ident))},
        "varps": {ident: value for ident in direct_varps if (value := varps.get_varp(ident))},
    }


def resolve_npc_type(type_id, npc_types, varps):
    """Resolve NpcType.transform with the observing client's varbit and varp state."""
    npc_type = npc_types.get(type_id)
    seen = set()
    while npc_type is not None and npc_type.multi_npc is not None:
        if npc_type.id in seen:
            return None
        seen.add(npc_type.id)
        index = -1
        if npc_type.multi_varbit is not None and npc_type.multi_varbit >= 0:
            index = varps.get_varbit(npc_type.multi_varbit)
        elif npc_type.multi_varp is not None and npc_type.multi_varp >= 0:
            index = varps.get_varp(npc_type.multi_varp)

        transforms = npc_type.multi_npc
        target = transforms[index] if 0 <= index < len(transforms) else npc_type.multi_npc_default
        npc_type = npc_types.get(target)
    return npc_type


def browser_player_position(session, now, game=None, observer=None):
    position = {"x": session.cur_x, "z": session.cur_z, "level": session.cur_level}
    position["serverId"] = getattr(session, "player_index", None)
    if observer is None:
        values = getattr(getattr(session, "varps", None), "varps", {})
        target = values.get(1075, -1)  # revision 243 playertarget
        position["combatTargetPlayerIndex"] = -1 if target == -1 else target & 0x7ff
    info = session.player_info_state
    if getattr(info, "render_teleport", False):
        position["gait"] = "teleport"
    corner = getattr(info, "render_run_corner", None)
    if corner is not None:
        origin, waypoint, destination, plane = corner
        if (destination, plane) == ((session.cur_x, session.cur_z), session.cur_level):
            position["runCorner"] = [*origin, *waypoint]
    position["orientation"] = getattr(info, "active_face_angle", 0)
    if getattr(info, "active_face_entity", None) is not None:
        position["faceNpc"] = info.active_face_entity
    if getattr(info, "render_face_dir", None) is not None:
        position["faceDirStamp"], position["faceDir"] = info.render_face_dir
    gender = getattr(info, "gender", 0)
    kits = getattr(info, "kits", PlayerInfoState.DEFAULT_IDENTKIT)
    colors = getattr(info, "colors", PlayerInfoState.DEFAULT_COLORS)
    if gender or kits != PlayerInfoState.DEFAULT_IDENTKIT or colors != PlayerInfoState.DEFAULT_COLORS:
        position["design"] = f"{gender}~" + ",".join(map(str, kits)) + "~" + ",".join(map(str, colors))
    worn = getattr(info, "worn_objs", ())
    hidden = getattr(info, "hidden_wearpos", ())
    transformation = getattr(info, "npc_transformation", None)
    if transformation is not None:
        npc = transformation
        seen = set()
        while npc is not None and npc.multi_npc is not None:
            if npc.id in seen:
                npc = None
                break
            seen.add(npc.id)
            npc = resolve_npc_type(npc.id, game.npc_world.npc_types, (observer or session).varps)
        position["npcTransformationId"] = npc.id if npc is not None else -1
    elif any(item is not None for item in worn):
        equipped = [item if item is not None and slot not in hidden else -1
                    for slot, item in enumerate(worn)]
        if any(item >= 0 for item in equipped):
            position["equipment"] = ",".join(map(str, equipped))
    position["anim"] = list(info.render_animations()) if hasattr(info, "render_animations") else list(resolve_bas(None))
    action = getattr(info, "render_sequence", None)
    if action is not None:
        stamp, sequence, delay = action
        position["action"] = {"stamp": stamp, "seqId": sequence,
                              "delay": delay, "age": max(0, (now - stamp) * 50)}
    exact = getattr(info, "render_exact_move", None)
    if exact is not None:
        prepared, x, z, level, movement = exact
        elapsed_cycles = max(0, (now - prepared) * 50)
        dx1, dz1, dx2, dz2, start, end, direction = movement
        if elapsed_cycles <= end and (x, z, level) == (session.cur_x, session.cur_z, session.cur_level):
            position["forcedMovement"] = {
                "id": prepared,
                "startDeltaX": dx1, "startDeltaZ": dz1,
                "endDeltaX": dx2, "endDeltaZ": dz2,
                "startCycle": start - elapsed_cycles, "endCycle": end - elapsed_cycles,
                "direction": direction,
            }
    return position


def browser_npc_slots(session, game, views):
    for index in session.npc_info_state.high_res:
        npc = game.npc_world.get(index)
        if npc is not None:
            yield 0, index, npc.type_id, npc
    if views:
        from content.skills.sailing.sailing_defs import BOAT_TYPES
        for view, type_id in views.items():
            for boat in BOAT_TYPES.values():
                if boat.we_type_id == type_id:
                    yield view, boat.hp_npc_index, boat.hp_npc_id, None
                    break


async def relay_ticks(ws, native, session=None, game=None, selectors=None, previous_vars=None, npc_sequence=None,
                      *, has_sequence_archive=False, has_npc_archive=False, has_npc_movement_archive=False):
    """Drain native output and let the page show a live server connection."""
    tick = 0
    world = level = 0
    base = getattr(native, "npc_build_base", None)
    origins = {}
    views = {}
    server_packets = []
    sent_sequences = set()
    sent_movement_sets = set()
    while True:
        opcode, payload = await native.receive()
        if opcode == ServerProt.SET_ACTIVE_WORLD_V2[0]:
            world, level = struct.unpack(">HB", payload)
        elif world == 0 and opcode in (ServerProt.REBUILD_NORMAL_V2[0], ServerProt.REBUILD_REGION_V2[0]):
            instanced = opcode == ServerProt.REBUILD_REGION_V2[0]
            base = npc_build_base(payload, instanced=instanced)
            server_packets.append({
                "type": "rebuild_region" if instanced else "rebuild_normal",
                "bytes": base64.b64encode(payload).decode("ascii"),
            })
        elif opcode == ServerProt.WORLDENTITY_INFO_V7[0]:
            current = tracked_world_views(payload, views)
            for removed in views.keys() - current.keys():
                server_packets.append({"resetWorldView": removed})
                origins.pop(removed, None)
            views = current
        elif world and opcode == ServerProt.REBUILD_WORLDENTITY_V4[0]:
            server_packets.append({"resetWorldView": world})
        elif opcode == ServerProt.SET_NPC_UPDATE_ORIGIN[0]:
            origins[world] = tuple(payload)
        elif opcode in (ServerProt.NPC_INFO_SMALL_V6[0], ServerProt.NPC_INFO_LARGE_V6[0]):
            x, z = origins.get(world, (0, 0))
            if world == 0:
                x, z = base[0] + x, base[1] + z
            server_packets.append({
                "bytes": base64.b64encode(payload).decode("ascii"),
                "large": opcode == ServerProt.NPC_INFO_LARGE_V6[0],
                "localTileX": x, "localTileY": z, "level": level,
                **({"worldViewId": world} if world else {}),
            })
        if opcode == ServerProt.SERVER_TICK_END[0]:
            tick += 1
            data = {"tick": tick}
            if server_packets:
                data["serverPackets"] = server_packets
                server_packets = []
            if session is not None:
                if selectors is not None:
                    current_vars = scenery_vars(session.varps, selectors)
                    if current_vars != previous_vars:
                        data["sceneryVars"] = previous_vars = current_vars
                now = monotonic()
                data["position"] = browser_player_position(session, now, game)
                players = []
                for index in sorted(session.player_info_state._high_res_set - {session.player_index}):
                    other = game._players.get(index)
                    if other is None or not other.logged_in or not other.fully_ready:
                        continue
                    players.append({"id": index, "name": other.username,
                                    **browser_player_position(other, now, game, session)})
                data["players"] = players
                # The bootstrap tick sends an empty NPC_INFO placeholder before the
                # session enters the game cycle. A regular tick can legitimately be empty.
                if tick > 1:
                    npcs = []
                    for view, index, type_id, npc in browser_npc_slots(session, game, views):
                        npc_type = resolve_npc_type(type_id, game.npc_world.npc_types, session.varps)
                        base_type = game.npc_world.npc_types.get(type_id)
                        if npc_type is None:
                            if base_type is not None:
                                data.setdefault("npcBaseTypes", {})[type_id] = {
                                    "size": base_type.size, "turnSpeed": base_type.turn_speed}
                            continue
                        entry = {"id": index, "baseType": type_id, "type": npc_type.id,
                                 "size": base_type.size, "turnSpeed": base_type.turn_speed,
                                 "isClipped": npc_type.is_clipped}
                        if base_type.footprint_size >= 0:
                            entry["footprintSize"] = base_type.footprint_size
                        if not has_npc_archive and not npc_type.has_model:
                            entry["hasModel"] = False
                        if npc_type.draw_priority != 1:
                            entry["drawPriority"] = npc_type.draw_priority
                        action = getattr(npc, "render_sequence", None)
                        if action is not None:
                            stamp, sequence, delay = action
                            entry["action"] = {"stamp": stamp, "seqId": -1 if sequence == 65535 else sequence,
                                               "delay": delay, "age": max(0, (now - stamp) * 50)}
                        needed = []
                        if not has_npc_movement_archive:
                            movement_type = npc_type
                            if npc_type.id != type_id and npc_uses_parent_sequences(npc_type):
                                entry["assetType"] = f"{npc_type.id}-{type_id}"
                                movement_type = base_type
                            asset_type = entry.get("assetType", npc_type.id)
                            if npc_sequence and asset_type not in sent_movement_sets:
                                movement_set = dict(npc_movement_sequences(movement_type))
                                data.setdefault("npcMovementSets", {})[asset_type] = movement_set
                                sent_movement_sets.add(asset_type)
                                if not has_sequence_archive:
                                    needed.extend(movement_set.values())
                        if not has_sequence_archive and action and entry["action"]["seqId"] >= 0:
                            needed.append(entry["action"]["seqId"])
                        for seq_id in needed:
                            if npc_sequence and seq_id not in sent_sequences:
                                definition = npc_sequence(seq_id)
                                if definition:
                                    data.setdefault("npcSequences", {})[seq_id] = definition
                                sent_sequences.add(seq_id)
                        if view:
                            entry["worldViewId"] = view
                        npcs.append(entry)
                    data["npcs"] = npcs
                data["groundItems"] = list(visible_ground_items(game, session))
                backpack = session.invs.get(INV_INVENTORY)
                data["inventory"] = [
                    {"slot": slot + 1, "name": obj_name(game, entry[0]), "count": entry[1]}
                    for slot, entry in enumerate(backpack or ()) if entry
                ]
            await send(ws, "tick", **data)
        elif opcode in (ServerProt.LOGOUT[0], ServerProt.LOGOUT_WITHREASON[0]):
            return


async def authenticate(ws, upstream_port, modulus):
    """Read and validate the only message permitted before authentication."""
    raw = await asyncio.wait_for(ws.recv(), 30)
    try:
        message = json.loads(raw) if isinstance(raw, str) else None
    except ValueError:
        message = None
    if not isinstance(message, dict) or message.get("type") != "login":
        raise ValueError("Expected a login message.")
    username = message.get("username")
    password = message.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        raise ValueError("Enter a username and password.")
    username = username.strip()
    if not re.fullmatch(r"[A-Za-z0-9 _-]{1,20}", username) or not any(c.isalnum() for c in username):
        raise ValueError("Use 1–20 letters, numbers, spaces, underscores or hyphens for the username.")
    if not password or not password.isprintable():
        raise ValueError("Enter a valid password.")
    native = await NativeClientR243.connect("127.0.0.1", upstream_port, modulus, username, password)
    has_sequence_archive = message.get("hasSequenceArchive") is True
    has_npc_archive = message.get("hasNpcArchive") is True
    has_npc_movement_archive = has_sequence_archive and has_npc_archive and message.get("hasNpcMovementArchive") is True
    return native, username, has_sequence_archive, has_npc_archive, has_npc_movement_archive


async def relay_input(ws, native, session, game):
    async for raw in ws:
        if session is None or not isinstance(raw, str):
            continue
        try:
            message = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(message, dict):
            continue
        if message.get("type") == "walk":
            x, z = message.get("x"), message.get("z")
            if type(x) is int and type(z) is int and 0 <= x < 16384 and 0 <= z < 16384:
                await native.move_gameclick(x, z, ctrl=message.get("ctrl") is True)
        elif message.get("type") == "take" and type(message.get("uid")) is int:
            registry = game.ground_objs
            item = registry._by_uid.get(message["uid"])
            if (item is None
                    or not registry.is_visible(item, session.cur_level, session.username)
                    or zone_key(item.x, item.z, item.level) not in session.visible_zone_keys
                    or registry.find_visible(item.obj_id, item.x, item.z, item.level, session.username) is not item):
                await send(ws, "item_notice", message="That item is no longer available.")
                continue
            definition = game.entity_defs.objs.get(item.obj_id)
            if definition and (definition.ops.get(3) or "Take").casefold() != "take":
                continue
            await native.opobj3_v2(item.obj_id, item.x, item.z)


async def handle_browser(ws, upstream_port, modulus, game=None, selectors=None, npc_sequence=None):
    native = None
    tasks = set()
    try:
        await send(ws, "welcome", protocol=1, revision=CURRENT_REVISION)
        try:
            native, username, has_sequence_archive, has_npc_archive, has_npc_movement_archive = await authenticate(
                ws, upstream_port, modulus)
            x, z, level = await asyncio.wait_for(native.initial_position(), 10)
        except LoginRejected as exc:
            await send(ws, "login_error", message=LOGIN_ERRORS.get(exc.code, f"Game login failed ({exc.code})."))
            return
        except ValueError as exc:
            await send(ws, "login_error", message=str(exc))
            return
        except (OSError, EOFError) as exc:
            logger.info("Native login did not complete: %s", type(exc).__name__)
            await send(ws, "login_error", message="The Python_RS game server did not complete login.")
            return

        session = game._players.get(native.player_index) if game is not None else None
        if game is not None and (session is None or session.username != username):
            await send(ws, "login_error", message="Could not bind the browser to the game session.")
            return
        initial_vars = scenery_vars(session.varps, selectors) if session is not None and selectors is not None else None
        position = (browser_player_position(session, monotonic(), game) if session is not None
                    else {"x": x, "z": z, "level": level})
        await send(ws, "login_ok", username=username, position=position,
                   walking=session is not None, sceneryVars=initial_vars)
        tasks = {asyncio.create_task(relay_ticks(
                     ws, native, session, game, selectors, initial_vars, npc_sequence,
                     has_sequence_archive=has_sequence_archive, has_npc_archive=has_npc_archive,
                     has_npc_movement_archive=has_npc_movement_archive)),
                 asyncio.create_task(relay_input(ws, native, session, game))}
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (ConnectionClosed, EOFError, OSError):
        logger.debug("Browser session ended")
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if native is not None:
            await asyncio.gather(native.close(), return_exceptions=True)



def npc_uses_parent_sequences(npc):
    return all(not 0 <= sequence < 0xffff for sequence in (npc.ready_anim, npc.walk_anim))


def npc_movement_sequences(npc):
    sequences = (
        ("idle", npc.ready_anim), ("walk", npc.walk_anim), ("run", npc.run_anim),
        ("walkBack", npc.walk_back_anim), ("walkLeft", npc.walk_left_anim), ("walkRight", npc.walk_right_anim),
        ("runBack", npc.run_turn_back_anim), ("runLeft", npc.run_turn_left_anim), ("runRight", npc.run_turn_right_anim),
        ("crawl", npc.crawl_anim), ("crawlBack", npc.crawl_turn_back_anim),
        ("crawlLeft", npc.crawl_turn_left_anim), ("crawlRight", npc.crawl_turn_right_anim),
        ("turnLeft", npc.turn_left_anim), ("turnRight", npc.turn_right_anim),
    )
    return tuple((name, seq) for name, seq in sequences if 0 <= seq < 0xffff)


class CacheScenes:
    """Build browser assets off the game loop, coalescing duplicate requests."""

    @staticmethod
    def prepare_builder(cache_dir):
        from api.cache.cache_store import CacheStore
        from web.export_scene import SceneBuilder

        cache = CacheStore(cache_dir)
        try:
            return SceneBuilder(cache)
        finally:
            cache.close()

    @cached_property
    def builder(self):
        return self.prepare_builder(self.cache_dir)

    @property
    def animation_archives(self):
        # Only compatibility responses need Python sequence records.
        from web.cache_animation import AnimationArchives

        with self._animation_lock:
            if self._animation_archives is None:
                cache = self.open_cache(self.cache_dir)
                try:
                    self._animation_archives = AnimationArchives.from_indices(cache, self._animation_tables)
                finally:
                    cache.close()
            return self._animation_archives

    @cached_property
    def loc_defs(self):
        from api.cache.cache_store import read_group_files as read_group

        cache = self.open_cache(self.cache_dir)
        try:
            return read_group(cache, 2, self._animation_tables[2], 6)
        finally:
            cache.close()

    @cached_property
    def _location_metadata(self):
        from web.cache_location import decode_location_model

        sizes = {}
        instance_types = {}
        for loc_id, definition in self.loc_defs.items():
            loc = decode_location_model(definition)
            if (loc["width"], loc["length"]) != (1, 1):
                sizes[loc_id] = (loc["width"], loc["length"])
            multiloc = loc["multiloc"]
            fields = {}
            if loc["name"]:
                fields["name"] = loc["name"]
            if any(loc["actions"]):
                fields["actions"] = loc["actions"]
            if loc["models"]:
                fields["models"] = loc["models"]
                if loc["contourGroundType"]:
                    fields["contourGroundType"] = loc["contourGroundType"]
                    fields["contourGroundParam"] = loc["contourLimit"]
                for key in ("ambient", "contrast", "mergeNormals"):
                    if loc[key]:
                        fields[key] = loc[key]
                if loc["mirror"]:
                    fields["isRotated"] = True
                for key in ("recolor", "retexture"):
                    if loc[key]:
                        fields[key] = list(loc[key].items())
                if loc["resize"] != [128, 128, 128]:
                    fields["resize"] = loc["resize"]
                if loc["offset"] != [0, 0, 0]:
                    fields["offset"] = loc["offset"]
            if loc_id in sizes:
                fields["sizeX"], fields["sizeY"] = sizes[loc_id]
            if loc["seqId"] is not None:
                fields["seqId"] = loc["seqId"]
            if not loc["seqRandomStart"]:
                fields["seqRandomStart"] = False
            if multiloc is not None:
                targets = [*multiloc["variants"], multiloc["fallback"]]
                fields["transforms"] = [-1 if target is None else target for target in targets]
                fields["transformVarbit"] = -1 if multiloc["varbit"] is None else multiloc["varbit"]
                fields["transformVarp"] = -1 if multiloc["varp"] is None else multiloc["varp"]
            if fields:
                instance_types[loc_id] = fields
        return sizes, instance_types

    def __init__(self, cache_dir, npc_types, *, asset_path=None, workers=2, map_loader=None):
        from api.cache.cache_store import ArchiveIndex, CacheStore
        from web.cache_transport import CACHE_ID, REVISION, SCHEMA, validate_cache

        self.cache_dir = Path(cache_dir)
        self.npc_types = npc_types
        self.open_cache = CacheStore
        cache = self.open_cache(self.cache_dir)
        try:
            validate_cache(cache)
            self._animation_lock = Lock()
            self._animation_archives = None
            self._animation_tables = {i: ArchiveIndex.parse(cache, i) for i in (0, 1, 2, 22)}
            config = self._animation_tables[2]
            if map_loader is None:
                # Standalone compatibility/profiling servers have no game map loader.
                from engine.map.map_loader import load_loc_types
                varbits, varps = set(), set()
                load_loc_types(cache, (varbits, varps))
                self.scenery_selectors = sorted(varbits), sorted(varps)
            else:
                self.scenery_selectors = map_loader.scenery_selectors
            self.animation_indices = {i: ArchiveIndex.parse(cache, i).group_file_ids for i in (5, 7, 9, 13, 17)}
            sprites = ArchiveIndex.parse(cache, 8)
            self.sprite_names = sprites.name_to_group
            self.animation_indices[8] = sprites.group_file_ids
            binary = ArchiveIndex.parse(cache, 10)
            self.binary_names = binary.name_to_group
            self.animation_indices[10] = binary.group_file_ids
            self.animation_indices.update({
                0: self._animation_tables[0].group_file_ids,
                1: self._animation_tables[1].group_file_ids,
                2: {g: config.group_file_ids[g] for g in (1, 3, 4, 6, 9, 10, 12)},
                22: self._animation_tables[22].group_file_ids,
            })
        finally:
            cache.close()
        self.cache_metadata = dict(schema=SCHEMA, revision=REVISION, cache=CACHE_ID, source="cache")
        self.worker_state = local()
        self.build_slots = asyncio.Semaphore(workers)
        self.inflight = {}
        self.disk_lock = Lock()
        self.asset_path = RSPROX_HOME / "browser-assets.sqlite3" if asset_path is None else asset_path
        self.build = lru_cache(maxsize=16)(self._cached_square)
        self.build_npc = lru_cache(maxsize=128)(self._cached_npc)
        self.npc_animations = lru_cache(maxsize=32)(self._cached_npc_animations)
        self.npc_sequence = lru_cache(maxsize=256)(self._npc_sequence)
        from web.cache_transport import encode
        self.renderer_assets = lru_cache(maxsize=1)(self._renderer_assets)
        self.floor_materials = lru_cache(maxsize=1)(lambda worker=False: encode(dict(
            underlays=self.builder.underlays, overlays=self.builder.overlays,
            **({} if worker else {"components": self.builder.underlay_components}))))
        self.instance_loc_types = lru_cache(maxsize=1)(lambda: encode(self._location_metadata[1]))
        self.loc_sizes = lru_cache(maxsize=1)(lambda: encode(self._location_metadata[0]))
        self.browser_indices = dict(indices=self.animation_indices, binaryNames=self.binary_names, spriteNames=self.sprite_names)
        self.live_index_data = lru_cache(maxsize=1)(lambda: encode(dict(self.cache_metadata, **self.browser_indices)))
        self.animation_index_data = lru_cache(maxsize=1)(self._legacy_indices)
        self.npc_definition = lru_cache(maxsize=256)(self._npc_definition)
        self.actor_texture = lru_cache(maxsize=64)(self._actor_texture)
        self.cache_group = lru_cache(maxsize=128)(self._cache_group)
        self.sequence_archive = lru_cache(maxsize=1)(self._sequence_archive)
        self.player_sequence = lru_cache(maxsize=256)(self._cached_player_sequence)
        self.player_frame_map = lru_cache(maxsize=128)(self._cached_player_frame_map)
        self.player_skeletal_sequence = lru_cache(maxsize=48)(self._cached_player_skeletal_sequence)
        self.player_configs = lru_cache(maxsize=1)(self._read_player_configs)
        self.npc_model = lru_cache(maxsize=24)(self._skinned_npc_model)
        self.worn_players = lru_cache(maxsize=24)(self._cached_worn_player)
        self.loc_animations = lru_cache(maxsize=32)(self._cached_loc_animations)
        self.title_background = lru_cache(maxsize=1)(self._load_title_background)
        self.title_sprite = lru_cache(maxsize=32)(self._load_title_sprite)
        self.executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="web-assets")

    def _npc_sequence(self, seq_id):
        from web.player_animation import sequence_definition

        return sequence_definition(self.animation_archives, seq_id)

    def _renderer_assets(self):
        from web.cache_transport import encode
        from web.export_scene import TEXTURE_SIZE

        return encode(dict(avatar=self.builder.avatar, textureSize=TEXTURE_SIZE,
                           textureIds=sorted(self.builder.texture_defs)))

    @cached_property
    def disk_cache(self):
        from web.asset_cache import AssetCache, asset_namespace

        root = WEB_ROOT.parent
        sources = [WEB_ROOT / name for name in (
            "cache_transport.py", "export_scene.py", "cache_mesh.py", "cache_location.py",
            "cache_animation.py", "cache_skeletal.py", "player_model.py",
            "player_animation.py", "rs/config/player/PlayerDesignColors.json",
        )]
        sources.extend(root / path for path in (
            "api/cache/cache_store.py", "engine/game/obj_type_decoder.py",
            "api/combat/combat_commons/bas_anim_data.py", "engine/map/map_loader.py", "engine/game/npc_type_decoder.py", "net/player_info.py",
        ))
        try:
            return AssetCache(self.asset_path, asset_namespace(
                self.cache_dir, [Path(__file__), WEAPON_STANCES_PATH, *sources],
            ))
        except (OSError, sqlite3.Error):
            logger.warning("Browser disk asset cache is unavailable; using memory cache", exc_info=True)
            return None

    def _legacy_manifest(self):
        return json.dumps(dict(self.cache_metadata, transparentTextureIds=self.builder.transparent_texture_ids))

    def _legacy_indices(self):
        from web.cache_transport import encode

        indices = self.animation_indices.copy()
        indices.pop(10)
        indices.pop(13)
        indices.pop(17)
        indices[2] = {g: files for g, files in indices[2].items() if g not in (3, 10)}
        sprites = {int.from_bytes(record[:2], "big") for record in self.builder.texture_defs.values()}
        indices[8] = {g: files for g, files in indices[8].items() if g in sprites}
        return encode(indices)

    def _cached_asset(self, key, build, *args):
        with self.disk_lock:
            disk_cache = self.disk_cache
        if disk_cache is None:
            return build(*args)
        try:
            with self.disk_lock:
                asset = disk_cache.get(key)
        except sqlite3.Error:
            logger.warning("Could not read browser disk asset cache", exc_info=True)
            asset = None
        if asset is not None:
            return asset
        asset = build(*args)
        if asset is not None:
            try:
                with self.disk_lock:
                    disk_cache.put(key, asset)
            except sqlite3.Error:
                logger.warning("Could not write browser disk asset cache", exc_info=True)
        return asset

    def _load_title_background(self):
        from api.cache.cache_store import ArchiveIndex, name_hash
        from api.cache.cache_store import read_group_files as read_group

        cache = self.open_cache(self.cache_dir)
        try:
            index = ArchiveIndex.parse(cache, 10)
            for name, content_type, signature in (
                ("titlewide.png", "image/png", b"\x89PNG\r\n\x1a\n"),
                ("titlewide.jpg", "image/jpeg", b"\xff\xd8\xff"),
                ("title.jpg", "image/jpeg", b"\xff\xd8\xff"),
            ):
                group = index.name_to_group.get(name_hash(name))
                if group is None:
                    continue
                try:
                    image = read_group(cache, 10, index, group).get(0)
                except (EOFError, ValueError, IndexError, struct.error, zlib.error):
                    logger.warning("Could not decode cache title group %s", name)
                    continue
                if image and image.startswith(signature):
                    return content_type, image
            return None
        finally:
            cache.close()

    def _load_title_sprite(self, name, archive=8):
        from api.cache.cache_store import ArchiveIndex, name_hash
        from api.cache.cache_store import read_group_files as read_group

        cache = self.open_cache(self.cache_dir)
        try:
            index = ArchiveIndex.parse(cache, archive)
            group = name if isinstance(name, int) else index.name_to_group.get(name_hash(name))
            if group not in index.group_file_ids:
                return None
            sprite = read_group(cache, archive, index, group).get(0)
            return ("application/octet-stream", sprite) if sprite else None
        finally:
            cache.close()

    async def respond_title_asset(self, connection, builder, *args):
        try:
            asset = await self.get(builder, *args)
        except (OSError, EOFError, ValueError, IndexError, KeyError, struct.error, zlib.error):
            logger.exception("Could not load a cache title asset")
            return connection.respond(HTTPStatus.INTERNAL_SERVER_ERROR, "Title asset could not be loaded.\n")
        if asset is None:
            return connection.respond(HTTPStatus.NOT_FOUND, "Title asset not found.\n")
        content_type, data = asset
        return Response(HTTPStatus.OK, HTTPStatus.OK.phrase, Headers({
            "Content-Type": content_type,
            "Content-Length": str(len(data)),
            "Cache-Control": "no-cache",
            "X-Content-Type-Options": "nosniff",
        }), data)

    def _worker_square(self, x, z):
        from web.export_scene import REVISION, SCHEMA, SQUARE_SIZE, TEXTURE_SIZE
        from web.cache_transport import encode

        if 0 not in self.builder.map_index.group_file_ids.get((x << 8) | z, ()):
            return None
        return encode(dict(schema=SCHEMA, revision=REVISION, square=[x, z], size=SQUARE_SIZE,
                           planes=[{"locations": []} for _ in range(4)], types={}, textureSize=TEXTURE_SIZE,
                           sourceTextureIds=[], textureIds=sorted(self.builder.texture_defs), avatar=self.builder.avatar,
                           workerTerrain=True, workerLocs=True, workerShadows=True))

    def _cached_square(self, x, z, indexed_models=False, indexed_textures=False, worker_blend=False, worker_terrain=False, worker_locs=False):
        if worker_locs:
            return self._cached_asset(f"square-worker-locs:{x}:{z}", self._build, x, z, True, True, False, True, True)
        if worker_terrain:
            return self._cached_asset(f"square-worker-terrain:{x}:{z}", self._build, x, z, True, True, False, True)
        if worker_blend:
            return self._cached_asset(f"square-native-floors:{x}:{z}", self._build, x, z, True, True, True)
        if indexed_textures:
            return self._cached_asset(f"square-index7-textures:{x}:{z}", self._build, x, z, True, True)
        if indexed_models:
            return self._cached_asset(f"square-index7:{x}:{z}", self._build, x, z, True)
        return self._cached_asset(f"square:{x}:{z}", self._build, x, z)

    def _npc_render_types(self, type_id, parent_id=None):
        npc = self.npc_types.get(type_id)
        if npc is None or not npc.has_model:
            return None, None
        if parent_id is None:
            return npc, npc
        parent = self.npc_types.get(parent_id)
        if parent is None or parent.multi_npc is None or not npc_uses_parent_sequences(npc):
            return None, None
        pending = [parent]
        seen = {parent_id}
        while pending:
            node = pending.pop()
            for child in (*node.multi_npc, node.multi_npc_default):
                if child == type_id:
                    return npc, parent
                if child in seen:
                    continue
                seen.add(child)
                child_type = self.npc_types.get(child)
                if child_type is not None and child_type.multi_npc is not None:
                    pending.append(child_type)
        return None, None

    def _cached_npc(self, type_id, parent_id=None):
        npc, movement_type = self._npc_render_types(type_id, parent_id)
        if npc is None:
            return None
        sequences = npc_movement_sequences(movement_type)
        fields = (npc.models, npc.size, npc.resize_h, npc.resize_v, npc.recol_s, npc.recol_d, npc.ambient, npc.contrast,
                  sequences)
        key = f"npc:v2:{type_id}:" + json.dumps(fields, separators=(",", ":"))
        return self._cached_asset(key, self._build_npc, npc, sequences)

    def _cached_npc_animations(self, type_id, parent_id=None):
        npc, movement_type = self._npc_render_types(type_id, parent_id)
        if npc is None:
            return None
        sequences = npc_movement_sequences(movement_type)
        if not sequences:
            return None
        fields = json.dumps((npc.models, sequences), separators=(",", ":"))
        return self._cached_asset(f"npc-animations:v2:{type_id}:{fields}", self._npc_animations, npc, sequences)

    def _cached_loc_animations(self, loc_id, model_shape, variant_id=None, orientation=0):
        from web.cache_animation import decode_sequence
        from web.cache_location import decode_location_model

        raw = self.loc_defs.get(loc_id)
        if raw is None:
            return None
        loc = decode_location_model(raw)
        model_type = loc
        if variant_id is not None:
            multiloc = loc["multiloc"]
            if (multiloc is None or variant_id not in self.loc_defs or
                    (variant_id != multiloc["fallback"] and variant_id not in multiloc["variants"])):
                return None
            model_type = decode_location_model(self.loc_defs[variant_id])
        sequence_type = model_type if model_type["seqId"] is not None else loc
        seq_id = sequence_type["seqId"]
        model_ids = model_type["models"].get(model_shape)
        if seq_id is None or not model_ids:
            return None
        sequence = self.animation_archives.sequences.get(seq_id)
        if not sequence:
            return None
        skeletal = decode_sequence(sequence)[3] >= 0
        if skeletal:
            scale_x, _, scale_z = model_type["resize"]
            offset_x, _, offset_z = model_type["offset"]
            # With no horizontal offset the inverse rotation cancels yaw except for a possible scale swap.
            if not (offset_x or offset_z):
                orientation &= 4 if scale_x == scale_z else 5
            bind = (model_type, model_shape, orientation)
        else:
            orientation = 0
            bind = None
        key = f"loc-animations:{loc_id}:{model_shape}:{variant_id}:{orientation}"
        return self._cached_asset(key, self._loc_animations, sequence_type, model_ids, bind)

    def _loc_animations(self, loc, model_ids, bind=None):
        from web.cache_animation import bake_animations
        from web.cache_skeletal import scenery_bind_mesh
        from web.export_scene import load_mesh

        cache = self.open_cache(self.cache_dir)
        try:
            meshes = []
            included_ids = []
            for model_id in model_ids:
                try:
                    mesh = load_mesh(cache, model_id, include_skins=True)
                except (ValueError, IndexError, struct.error):
                    continue
                meshes.append(mesh)
                included_ids.append(model_id)
            if not any(mesh["skins"] or mesh.get("faceSkins") or mesh.get("boneWeights") for mesh in meshes):
                return None
            if bind is not None:
                meshes = [scenery_bind_mesh(mesh, *bind) for mesh in meshes]
            seq_id = loc["seqId"]
            animation = bake_animations(
                cache, meshes, (("scenery", seq_id),), optional=True, compact=True,
                archives=self.animation_archives, animate_faces=True, location=True,
            ).get("scenery")
            if animation is None:
                return None
            data = {"seqId": seq_id, "seqRandomStart": loc["seqRandomStart"], "modelIds": included_ids, **animation}
            if bind is not None:
                data["poseSpace"] = "scenery-bind"
            return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), compresslevel=3, mtime=0)
        finally:
            cache.close()

    def _npc_definition(self, type_id, parent_id=None):
        from web.cache_transport import encode

        npc, movement = self._npc_render_types(type_id, parent_id)
        if npc is None:
            return None
        return encode(dict(modelIds=npc.models, recolorFrom=npc.recol_s, recolorTo=npc.recol_d,
                           retextureFrom=npc.retex_s, retextureTo=npc.retex_d, size=npc.size,
                           footprintSize=npc.footprint_size, animated=bool(npc_movement_sequences(movement)),
                           scale=[npc.resize_h, npc.resize_v], ambient=npc.ambient, contrast=npc.contrast))

    def _actor_texture(self, texture_id):
        from web.cache_transport import encode

        if not hasattr(self.worker_state, "builder"):
            self.worker_state.builder = self.builder.fork()
        cache = self.open_cache(self.cache_dir)
        try:
            textures, scrolls = self.worker_state.builder.materials(cache, {texture_id})
            return encode(dict(textures=textures, textureScrolls=scrolls))
        finally:
            cache.close()

    def _cache_group(self, index, group):
        if group not in self.animation_indices[index]:
            return None
        cache = self.open_cache(self.cache_dir)
        try:
            raw = cache.read_group(index, group)
        finally:
            cache.close()
        if not raw:
            raise ValueError("Missing indexed cache group")
        return raw

    def _sequence_archive(self):
        from web.cache_transport import encode

        return encode({seq_id: base64.b64encode(record).decode("ascii")
                       for seq_id, record in self.animation_archives.sequences.items()})

    def _cached_player_sequence(self, sequence_id):
        from web.player_animation import player_sequence

        return self._cached_asset(f"player-seq:v3:{sequence_id}", player_sequence,
                                  self.animation_archives, sequence_id)

    def _cached_player_frame_map(self, group):
        return self._cached_asset(f"player-frame-map:{group}", self._player_frame_map, group)

    def _player_frame_map(self, group):
        from web.player_animation import player_frame_map

        cache = self.open_cache(self.cache_dir)
        try:
            return player_frame_map(cache, self.animation_archives, group)
        finally:
            cache.close()

    def _cached_player_skeletal_sequence(self, skeletal_id):
        return self._cached_asset(f"player-skeletal:{skeletal_id}", self._player_skeletal_sequence, skeletal_id)

    def _player_skeletal_sequence(self, skeletal_id):
        from web.player_animation import player_skeletal_sequence

        cache = self.open_cache(self.cache_dir)
        try:
            return player_skeletal_sequence(cache, self.animation_archives, skeletal_id)
        finally:
            cache.close()

    @staticmethod
    def _legacy_npc_mesh(cache, npc, *, include_skins=False):
        """Build a bind mesh for clients using the expanded JSON asset routes."""
        from web.export_scene import load_mesh
        from web.player_model import merge_player_meshes, recolor_mesh, retexture_mesh

        if npc is None or not npc.has_model:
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

    def _skinned_npc_model(self, type_id):
        npc = self.npc_types.get(type_id)
        if npc is None:
            return None
        cache = self.open_cache(self.cache_dir)
        try:
            mesh = self._legacy_npc_mesh(cache, npc, include_skins=True)
            if mesh is None:
                return None
            return self._encode_actor_model(cache, mesh, scale=[npc.resize_h, npc.resize_v],
                                             ambient=npc.ambient, contrast=npc.contrast)
        finally:
            cache.close()

    def _cached_worn_player(self, equipment, gender=0, kits=PlayerInfoState.DEFAULT_IDENTKIT,
                            colors=PlayerInfoState.DEFAULT_COLORS, indexed_textures=False):
        return self._cached_asset(f"worn-player:{equipment}:{gender}:{kits}:{colors}:{indexed_textures}",
                                  self._worn_player, equipment, gender, kits, colors, indexed_textures)

    def _read_player_configs(self):
        from api.cache.cache_store import read_group_files as read_group

        cache = self.open_cache(self.cache_dir)
        try:
            config = self._animation_tables[2]
            return read_group(cache, 2, config, 3), read_group(cache, 2, config, 10)
        finally:
            cache.close()

    def _worn_player(self, equipment, gender, kit_ids, colors, indexed_textures=False):
        from engine.game.obj_type_decoder import decode_obj
        from web.export_scene import player_model
        from web.player_model import merge_player_meshes

        cache = self.open_cache(self.cache_dir)
        try:
            kits, objects = self.player_configs()
            worn = []
            for slot, item in enumerate(equipment):
                if item < 0 or item not in objects:
                    continue
                obj = decode_obj(item, objects[item])
                if obj.boughttemplate >= 0 and obj.boughtlink in objects:
                    original = decode_obj(obj.boughtlink, objects[obj.boughtlink])
                    obj.manwear, obj.womanwear = original.manwear, original.womanwear
                    obj.recolor, obj.retexture = original.recolor, original.retexture
                worn.append((slot, obj))
            parts = player_model(cache, kits, kit_ids, worn, gender=gender, colors=colors, include_skins=True)
            return self._encode_actor_model(cache, merge_player_meshes(parts, include_skins=True),
                                            indexed_textures=indexed_textures,
                                            **({"applyBodyColors": True} if colors is None else {}))
        finally:
            cache.close()

    def _encode_actor_model(self, cache, mesh, *, indexed_textures=False, **attributes):
        textures = {material[0] for material in mesh["materials"].values()}
        if indexed_textures:
            from web.cache_transport import encode
            return encode(dict(meshes=[mesh], sourceTextureIds=sorted(textures), **attributes))
        if not hasattr(self.worker_state, "builder"):
            self.worker_state.builder = self.builder.fork()
        layers, scrolls = self.worker_state.builder.materials(cache, textures)
        data = {"meshes": [mesh], "textures": layers, "textureScrolls": scrolls, **attributes}
        return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), compresslevel=3, mtime=0)

    def _build(self, x, z, indexed_models=False, indexed_textures=False, worker_blend=False, worker_terrain=False, worker_locs=False):
        if not hasattr(self.worker_state, "builder"):
            self.worker_state.builder = self.builder.fork()
        cache = self.open_cache(self.cache_dir)
        try:
            data = self.worker_state.builder.build(cache, x, z, indexed_models=indexed_models,
                                                   indexed_textures=indexed_textures, worker_blend=worker_blend,
                                                   worker_terrain=worker_terrain, worker_locs=worker_locs)
            return gzip.compress(data, compresslevel=3, mtime=0) if data is not None else None
        finally:
            cache.close()

    def _npc_animations(self, npc, sequences):
        from web.cache_animation import bake_animations

        cache = self.open_cache(self.cache_dir)
        try:
            mesh = self._legacy_npc_mesh(cache, npc, include_skins=True)
            if mesh is None or not (any(i >= 0 for i in mesh["skins"]) or
                                    any(i >= 0 for i in mesh["faceSkins"]) or any(mesh["boneWeights"])):
                return None
            data = bake_animations(cache, [mesh], sequences, optional=True, compact=True,
                                   archives=self.animation_archives, animate_faces=True)
            if not data:
                return None
            return gzip.compress(json.dumps(data, separators=(",", ":")).encode(),
                                 compresslevel=3, mtime=0)
        finally:
            cache.close()

    def _build_npc(self, npc, sequences):
        cache = self.open_cache(self.cache_dir)
        try:
            mesh = self._legacy_npc_mesh(cache, npc, include_skins=bool(sequences))
            if mesh is None:
                return None
            return self._encode_actor_model(cache, mesh, size=npc.size, footprintSize=npc.footprint_size,
                                            scale=[npc.resize_h, npc.resize_v], ambient=npc.ambient,
                                            contrast=npc.contrast, animated=bool(sequences))
        finally:
            cache.close()

    async def _build_asset(self, builder, args):
        queued_at = perf_counter()
        async with self.build_slots:
            loop = asyncio.get_running_loop()
            if asset_logger.isEnabledFor(logging.DEBUG):
                return await loop.run_in_executor(self.executor, self._profile_asset, builder, args, queued_at)
            return await loop.run_in_executor(self.executor, builder, *args)

    @staticmethod
    def _profile_asset(builder, args, queued_at):
        started_at = perf_counter()
        try:
            return builder(*args)
        finally:
            # Decompression jobs take compressed bytes. Log the operation, never the payload.
            asset_logger.debug("%s %s queue=%.1f ms worker=%.1f ms",
                               builder.__name__, args if builder is not gzip.decompress else (),
                               (started_at - queued_at) * 1000, (perf_counter() - started_at) * 1000)

    async def get(self, builder, *args):
        key = builder, args
        task = self.inflight.get(key)
        if task is None:
            task = asyncio.create_task(self._build_asset(builder, args))
            self.inflight[key] = task

            def finished(done):
                del self.inflight[key]
                # Observe errors even when all HTTP waiters have disconnected.
                if not done.cancelled():
                    done.exception()

            task.add_done_callback(finished)
        return await asyncio.shield(task)

    async def close(self):
        for task in self.inflight.values():
            task.cancel()
        await asyncio.gather(*self.inflight.values(), return_exceptions=True)
        await asyncio.to_thread(self.executor.shutdown, cancel_futures=True)

    async def respond(self, connection, request):
        url = urlsplit(request.path)
        path = url.path
        group_match = re.fullmatch(r"/scene/cache/2777/(0|1|2|5|7|8|9|10|13|17|22)/([0-9]{1,10})\.dat2", path)
        if group_match:
            try:
                body = await self.get(self.cache_group, *map(int, group_match.groups()))
            except (OSError, EOFError, ValueError, struct.error):
                logger.exception("Could not read cache group %s", path)
                return connection.respond(HTTPStatus.INTERNAL_SERVER_ERROR, "Cache group could not be read.\n")
            if body is None:
                return connection.respond(HTTPStatus.NOT_FOUND, "Cache group not found.\n")
            return Response(HTTPStatus.OK, HTTPStatus.OK.phrase, Headers({
                "Content-Type": "application/octet-stream",
                "Content-Length": str(len(body)),
                "Cache-Control": "private, max-age=86400",
                "X-Content-Type-Options": "nosniff",
            }), body)
        if path == "/scene/manifest.json" and "indices" not in parse_qs(url.query, keep_blank_values=True):
            response = connection.respond(HTTPStatus.OK, await self.get(self._legacy_manifest))
        else:
            map_match = re.fullmatch(r"/scene/([0-9]{1,3})/([0-9]{1,3})\.json", path)
            npc_match = re.fullmatch(r"/scene/npc/([0-9]{1,5})(?:-([0-9]{1,5}))?(/animations)?\.json", path)
            loc_match = re.fullmatch(r"/scene/loc/([0-9]{1,8})/([0-9]{1,2})(?:/([0-9]{1,8}))?/animations\.json", path)
            player_match = re.fullmatch(
                r"/scene/player/(default|(?:-1|[0-9]{1,5})(?:,(?:-1|[0-9]{1,5})){11})"
                r"(?:~([01])~((?:-1|[0-9]{1,5})(?:,(?:-1|[0-9]{1,5})){6})"
                r"~([0-9]{1,3}(?:,[0-9]{1,3}){4}))?\.json", path)
            sequence_match = re.fullmatch(r"/scene/player/seq/([0-9]{1,5})\.json", path)
            frame_map_match = re.fullmatch(r"/scene/player/frames/([0-9]{1,5})\.json", path)
            skeletal_match = re.fullmatch(r"/scene/player/skeletal/([0-9]{1,10})\.json", path)
            transform_match = re.fullmatch(r"/scene/player/npc-([0-9]{1,5})\.json", path)
            npc_model_match = re.fullmatch(r"/scene/npc/([0-9]{1,5})/model\.json", path)
            definition_match = re.fullmatch(r"/scene/npc/([0-9]{1,5})(?:-([0-9]{1,5}))?/definition\.json", path)
            texture_match = re.fullmatch(r"/scene/npc/texture/([0-9]{1,5})\.json", path)
            if path == "/scene/manifest.json":
                builder = self.live_index_data
                coords = ()
            elif definition_match:
                builder = self.npc_definition
                coords = tuple(int(v) for v in definition_match.groups() if v is not None)
            elif texture_match:
                builder = self.actor_texture
                coords = (int(texture_match[1]),)
            elif npc_model_match or transform_match:
                builder = self.npc_model
                coords = (int((npc_model_match or transform_match)[1]),)
            elif player_match:
                builder = self.worn_players
                equipment = () if player_match[1] == "default" else tuple(map(int, player_match[1].split(",")))
                gender = int(player_match[2] or 0)
                kits = tuple(map(int, player_match[3].split(","))) if player_match[3] else PlayerInfoState.DEFAULT_IDENTKIT
                colors = tuple(map(int, player_match[4].split(","))) if player_match[4] else PlayerInfoState.DEFAULT_COLORS
                indexed = url.query == "bodyColors=client&textures=index9"
                coords = (equipment, gender, kits, None if indexed or url.query == "bodyColors=client" else colors, indexed)
            elif path == "/scene/renderer-assets.json":
                builder = self.renderer_assets
                coords = ()
            elif path == "/scene/floor-materials.json":
                builder = self.floor_materials
                coords = (url.query == "blend=worker",)
            elif path == "/scene/loc/instance-types.json":
                builder = self.instance_loc_types
                coords = ()
            elif path == "/scene/loc/sizes.json":
                builder = self.loc_sizes
                coords = ()
            elif path == "/scene/player/animation-indices.json":
                builder = self.animation_index_data
                coords = ()
            elif path == "/scene/player/sequence-archive.json":
                builder = self.sequence_archive
                coords = ()
            elif sequence_match:
                builder = self.player_sequence
                coords = (int(sequence_match[1]),)
            elif frame_map_match:
                builder = self.player_frame_map
                coords = (int(frame_map_match[1]),)
            elif skeletal_match:
                builder = self.player_skeletal_sequence
                coords = (int(skeletal_match[1]),)
            elif npc_match:
                builder = self.npc_animations if npc_match[3] else self.build_npc
                coords = tuple(int(value) for value in npc_match.groups()[:2] if value is not None)
            elif loc_match:
                builder = self.loc_animations
                loc_id, model_shape, variant = loc_match.groups()
                orientation = re.fullmatch(r"orientation=([0-7])", url.query)
                if url.query and orientation is None:
                    return connection.respond(HTTPStatus.BAD_REQUEST, "Invalid scenery orientation.\n")
                coords = (int(loc_id), int(model_shape), int(variant) if variant is not None else None,
                          int(orientation[1]) if orientation else 0)
            elif map_match and all(int(value) <= 255 for value in map_match.groups()):
                builder = self.build
                coords = tuple(map(int, map_match.groups()))
                if url.query == "scene=worker":
                    builder = self._worker_square
                elif url.query == "models=index7&textures=index9&terrain=worker&locs=worker":
                    coords += (True, True, False, True, True)
                elif url.query == "models=index7&textures=index9&terrain=worker":
                    coords += (True, True, False, True)
                elif url.query == "models=index7&textures=index9&blend=worker":
                    coords += (True, True, True)
                elif url.query == "models=index7&textures=index9":
                    coords += (True, True)
                elif url.query == "models=index7":
                    coords += (True,)
            else:
                return connection.respond(HTTPStatus.NOT_FOUND, "Asset not found.\n")
            accepts_gzip = any(value.strip() == "gzip"
                               for value in request.headers.get("Accept-Encoding", "").split(","))
            try:
                encoded = await self.get(builder, *coords)
                if encoded is None:
                    return connection.respond(HTTPStatus.NOT_FOUND, "Asset not found.\n")
                body = encoded if accepts_gzip else await self.get(gzip.decompress, encoded)
            except (OSError, EOFError, ValueError, IndexError, KeyError, struct.error, zlib.error):
                logger.exception("Could not prepare scene asset %s", path)
                return connection.respond(HTTPStatus.INTERNAL_SERVER_ERROR, "Asset could not be prepared.\n")
            response = connection.respond(HTTPStatus.OK, "")
            response.body = body
            del response.headers["Content-Length"]
            response.headers["Content-Length"] = str(len(body))
            response.headers["Vary"] = "Accept-Encoding"
            if accepts_gzip:
                response.headers["Content-Encoding"] = "gzip"
        response.headers["Content-Type"] = "application/json; charset=utf-8"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response


def handle_http(connection, request, scene_dir=None, cache_scenes=None):
    try:
        path = urlsplit(request.path).path
    except ValueError:
        return connection.respond(HTTPStatus.BAD_REQUEST, "Invalid request.\n")
    if path == "/game" and request.headers.get("Upgrade", "").lower() == "websocket":
        return None
    asset = ASSETS.get(path)
    if asset is not None:
        filename, content_type = asset
        source = WEB_ROOT / filename
    elif scene_dir and re.fullmatch(r"/scene/(?:manifest|[0-9]{1,3}-[0-9]{1,3}-[a-f0-9]{64})\.json", path):
        source = scene_dir / path.removeprefix("/scene/")
        content_type = "application/json; charset=utf-8"
    else:
        return connection.respond(HTTPStatus.NOT_FOUND, "Not found.\n")
    try:
        body = source.read_bytes()
    except FileNotFoundError:
        return connection.respond(HTTPStatus.NOT_FOUND, "Not found.\n")
    if (cache_scenes and path == "/scene/manifest.json" and
            "indices" in parse_qs(urlsplit(request.path).query, keep_blank_values=True)):
        manifest = json.loads(body)
        manifest.update(cache_scenes.browser_indices)
        body = json.dumps(manifest, separators=(",", ":")).encode("utf-8")
    response = Response(HTTPStatus.OK, HTTPStatus.OK.phrase, Headers({
        "Content-Type": content_type,
        "Content-Length": str(len(body)),
    }), body)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    # Match the TSPS static host's worker isolation policy.
    agent = request.headers.get("User-Agent", "")
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Vary"] = "User-Agent, Accept-Encoding"
    if re.search(r"(Chrome|Chromium|Edg|OPR)/", agent) and not re.search(r"CriOS|FxiOS|EdgiOS", agent):
        response.headers["Cross-Origin-Embedder-Policy"] = "require-corp"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; img-src 'self' data:; object-src 'none'; "
        "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    )
    return response


@asynccontextmanager
async def serve_browser(port, upstream_port, modulus, scene_dir=None, game=None, *,
                        cache_dir=None, asset_workers=2):
    cache_scenes = None
    if cache_dir:
        cache_scenes = await asyncio.to_thread(
            CacheScenes, cache_dir, game.npc_world.npc_types,
            workers=asset_workers, map_loader=getattr(game, "map_loader", None),
        )
    async def handler(ws):
        await handle_browser(ws, upstream_port, modulus, game,
                             cache_scenes.scenery_selectors if cache_scenes else None,
                             cache_scenes.npc_sequence if cache_scenes else None)

    async def process_request(connection, request):
        try:
            path = urlsplit(request.path).path
        except ValueError:
            return handle_http(connection, request, scene_dir)
        if cache_scenes and path == "/title/background":
            return await cache_scenes.respond_title_asset(connection, cache_scenes.title_background)
        title_sprite = re.fullmatch(r"/title/sprite/(logo|titlebox|titlebutton|runes(?:,(?:[0-9]|1[01]))?|options_radio_buttons(?:,[0246])?)", path)
        if cache_scenes and title_sprite:
            return await cache_scenes.respond_title_asset(connection, cache_scenes.title_sprite, title_sprite[1])
        if cache_scenes and path == "/title/graphics-defaults":
            return await cache_scenes.respond_title_asset(connection, cache_scenes.title_sprite, 3, 17)
        if cache_scenes and path in ("/title/font/glyphs", "/title/font/metrics"):
            archive = 8 if path.endswith("/glyphs") else 13
            return await cache_scenes.respond_title_asset(connection, cache_scenes.title_sprite, 496, archive)
        overlay = re.fullmatch(r"/scene/overlay/(hitmark,(?:0|1|22|23)|hitmark_blocked|standard_health_(?:30|40),[01]|p11_full|p11_metrics)", path)
        if cache_scenes and overlay:
            name = overlay[1]
            archive = 13 if name == "p11_metrics" else 8
            return await cache_scenes.respond_title_asset(connection, cache_scenes.title_sprite,
                                                         "p11_full" if archive == 13 else name, archive)
        if cache_scenes and path.startswith("/scene/"):
            cache_asset = path.startswith(("/scene/cache/", "/scene/npc/", "/scene/loc/", "/scene/player/"))
            if scene_dir is None or cache_asset:
                return await cache_scenes.respond(connection, request)
        return handle_http(connection, request, scene_dir, cache_scenes)

    origins = [f"http://localhost:{port}", f"http://127.0.0.1:{port}"]
    try:
        async with serve(handler, "127.0.0.1", port, origins=origins,
                         process_request=process_request, max_size=4096, max_queue=4) as endpoint:
            logger.info("Python_RS browser ready at http://localhost:%s", port)
            yield endpoint
    finally:
        if cache_scenes:
            await cache_scenes.close()


async def run(port, upstream_port, modulus, scene_dir=None):
    async with serve_browser(port, upstream_port, modulus, scene_dir) as endpoint:
        await endpoint.wait_closed()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--upstream-port", type=int, default=43594)
    parser.add_argument("--modulus-file", type=Path, default=RSPROX_HOME / "modulus.txt")
    parser.add_argument("--scene-dir", type=Path, default=Path("web-assets"), help="Directory written by web.export_scene")
    args = parser.parse_args()
    try:
        modulus = int(args.modulus_file.read_text().strip(), 16)
        if modulus <= 0:
            raise ValueError
    except (OSError, ValueError):
        parser.error(f"Could not read a valid RSA modulus from {args.modulus_file}. Start Python_RS first.")
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run(args.port, args.upstream_port, modulus, args.scene_dir))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
