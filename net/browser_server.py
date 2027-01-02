"""Serve the standalone Python_RS browser and its local game WebSocket."""

from engine.world import same_area, world_scope
import argparse
import base64
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from functools import lru_cache
import gzip
from http import HTTPStatus
import json
import logging
from pathlib import Path
import re
import struct
from time import monotonic, perf_counter
from urllib.parse import parse_qs, urlsplit
import zlib

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
from websockets.datastructures import Headers
from websockets.http11 import Response

from api.combat.combat_commons.bas_anim_data import resolve_bas
from api.config.refs import client_scripts, components, interfaces, varps
from content.interfaces.settings_plugin import send_settings_catalog
from api.instances.instance_region import in_instance_area
from config import CURRENT_REVISION, PROJECT_ROOT, RSPROX_HOME
from content.interfaces import worldmap
from content.interfaces import welcome_screen
from engine.game.inv import INV_INVENTORY
from engine.game.zone_updates import zone_key
from net.worldentity_codecs import tracked_world_views
from api.sailing.boat_manager import boat_at, can_see_boat
from net.player_info import PlayerInfoState
from net.native_client_r243 import LoginRejected, NativeClientR243
from net.rebuild import npc_build_base
from net.protocol_defs_r243 import ServerProt
from net.session_codecs import LoginDisplay, decode_active_world

logger = logging.getLogger(__name__)
asset_logger = logger.getChild("assets")

WEB_ROOT = PROJECT_ROOT / "web"
ASSETS = {
    "/game/plugins/ClientPluginManager.js": ("game/plugins/ClientPluginManager.js", "text/javascript; charset=utf-8"),
    "/game/plugins/immersiveroofs/ImmersiveRoofsPlugin.js": ("game/plugins/immersiveroofs/ImmersiveRoofsPlugin.js", "text/javascript; charset=utf-8"),
    "/game/plugins/immersiveroofs/RoofFootprints.js": ("game/plugins/immersiveroofs/RoofFootprints.js", "text/javascript; charset=utf-8"),
    "/render/render/camera/roofCutaway.js": ("render/render/camera/roofCutaway.js", "text/javascript; charset=utf-8"),
    "/render/render/terrain/pick.js": ("render/render/terrain/pick.js", "text/javascript; charset=utf-8"),
    "/game/plugins/gpu/GpuPlugin.js": ("game/plugins/gpu/GpuPlugin.js", "text/javascript; charset=utf-8"),
    "/game/plugins/camera/CameraPlugin.js": ("game/plugins/camera/CameraPlugin.js", "text/javascript; charset=utf-8"),
    "/render/MapAreas.js": ("render/MapAreas.js", "text/javascript; charset=utf-8"),
    "/render/mapAreas.json": ("render/mapAreas.json", "application/json; charset=utf-8"),
    "/game-cache.json": ("game-cache.json", "application/json; charset=utf-8"),
    "/runelite/LICENSE-TSPS": ("runelite/LICENSE-TSPS", "text/plain; charset=utf-8"),
    "/game/scene/minimapProjection.js": ("game/scene/minimapProjection.js", "text/javascript; charset=utf-8"),
    "/rs/map/MinimapImageRenderer.js": ("rs/map/MinimapImageRenderer.js", "text/javascript; charset=utf-8"),
    "/render/render/minimap.js": ("render/render/minimap.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/MinimapRenderer.js": ("widgets/gl/MinimapRenderer.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/minimapWorlds.js": ("widgets/gl/minimapWorlds.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/MinimapScenery.js": ("widgets/gl/MinimapScenery.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/MinimapTerrain.js": ("widgets/gl/MinimapTerrain.js", "text/javascript; charset=utf-8"),
    "/rs/scene/ObjSurfaceHeights.js": ("rs/scene/ObjSurfaceHeights.js", "text/javascript; charset=utf-8"),
    "/game/data/ground/GroundItemStore.js": ("game/data/ground/GroundItemStore.js", "text/javascript; charset=utf-8"),
    "/render/render/draw.js": ("render/render/draw.js", "text/javascript; charset=utf-8"),
    "/render/render/draw3.js": ("render/render/draw3.js", "text/javascript; charset=utf-8"),
    "/render/ground/GroundItemMeshBuilder.js": ("render/ground/GroundItemMeshBuilder.js", "text/javascript; charset=utf-8"),
    "/render/render/interact/playerMenu.js": ("render/render/interact/playerMenu.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/minimenu.js": ("rs/cs2/minimenu.js", "text/javascript; charset=utf-8"),
    "/render/loc/LocAnimated.js": ("render/loc/LocAnimated.js", "text/javascript; charset=utf-8"),
    "/render/loc/LocSlots.js": ("render/loc/LocSlots.js", "text/javascript; charset=utf-8"),
    "/render/render/locs.js": ("render/render/locs.js", "text/javascript; charset=utf-8"),
    "/render/render/worldEntity.js": ("render/render/worldEntity.js", "text/javascript; charset=utf-8"),
    "/render/render/worldEntity2.js": ("render/render/worldEntity2.js", "text/javascript; charset=utf-8"),
    "/rs/config/worldentitytype/WorldEntityType.js": ("rs/config/worldentitytype/WorldEntityType.js", "text/javascript; charset=utf-8"),
    "/rs/config/worldentitytype/WorldEntityTypeLoader.js": ("rs/config/worldentitytype/WorldEntityTypeLoader.js", "text/javascript; charset=utf-8"),
    "/render/render/worldEntityMotion.js": ("render/render/worldEntityMotion.js", "text/javascript; charset=utf-8"),
    "/render/render/worldEntityPlacement.js": ("render/render/worldEntityPlacement.js", "text/javascript; charset=utf-8"),
    "/render/HeadingIndicators.js": ("render/HeadingIndicators.js", "text/javascript; charset=utf-8"),
    "/render/WorldEntityAnimator.js": ("render/WorldEntityAnimator.js", "text/javascript; charset=utf-8"),
    "/render/render/locs2.js": ("render/render/locs2.js", "text/javascript; charset=utf-8"),
    "/rs/scene/LocOverride.js": ("rs/scene/LocOverride.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/handlers/inboundWorld.js": ("network/serverConnection/handlers/inboundWorld.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/handlers/authTick.js": ("network/serverConnection/handlers/authTick.js", "text/javascript; charset=utf-8"),
    "/render/render/interact/highlight2.js": ("render/render/interact/highlight2.js", "text/javascript; charset=utf-8"),
    "/game/menu/WorldMenuBuilder.js": ("game/menu/WorldMenuBuilder.js", "text/javascript; charset=utf-8"),
    "/render/render/interact/check.js": ("render/render/interact/check.js", "text/javascript; charset=utf-8"),
    "/render/render/interact/menu2.js": ("render/render/interact/menu2.js", "text/javascript; charset=utf-8"),
    "/render/InteractType.js": ("render/InteractType.js", "text/javascript; charset=utf-8"),
    "/game/scene/SceneRaycaster.js": ("game/scene/SceneRaycaster.js", "text/javascript; charset=utf-8"),
    "/game/math/Raycast.js": ("game/math/Raycast.js", "text/javascript; charset=utf-8"),
    "/": ("index.html", "text/html; charset=utf-8"),
    "/game/utils/rotation.js": ("game/utils/rotation.js", "text/javascript; charset=utf-8"),
    "/game/utils/PlaneUtil.js": ("game/utils/PlaneUtil.js", "text/javascript; charset=utf-8"),
    "/game/movement/NpcMovementSync.js": ("game/movement/NpcMovementSync.js", "text/javascript; charset=utf-8"),
    "/game/movement/PlayerMovementSync.js": ("game/movement/PlayerMovementSync.js", "text/javascript; charset=utf-8"),
    "/game/movement/OsrsRouteFinder32.js": ("game/movement/OsrsRouteFinder32.js", "text/javascript; charset=utf-8"),
    "/game/movement/NpcClientTick.js": ("game/movement/NpcClientTick.js", "text/javascript; charset=utf-8"),
    "/game/ecs/RenderGlide.js": ("game/ecs/RenderGlide.js", "text/javascript; charset=utf-8"),
    "/game/npc/NpcInstanceFlushController.js": ("game/npc/NpcInstanceFlushController.js", "text/javascript; charset=utf-8"),
    "/game/ClientState.js": ("game/ClientState.js", "text/javascript; charset=utf-8"),
    "/game/scene/SceneGeometry.js": ("game/scene/SceneGeometry.js", "text/javascript; charset=utf-8"),
    "/game/scene/worldPoint.js": ("game/scene/worldPoint.js", "text/javascript; charset=utf-8"),
    "/game/plugins/groundmarkers/GroundMarkerConfig.js": ("game/plugins/groundmarkers/GroundMarkerConfig.js", "text/javascript; charset=utf-8"),
    "/game/plugins/groundmarkers/GroundMarkerOverlay.js": ("game/plugins/groundmarkers/GroundMarkerOverlay.js", "text/javascript; charset=utf-8"),
    "/game/plugins/groundmarkers/MinimapStroke.js": ("game/plugins/groundmarkers/MinimapStroke.js", "text/javascript; charset=utf-8"),
    "/game/plugins/groundmarkers/GroundMarkerPlugin.js": ("game/plugins/groundmarkers/GroundMarkerPlugin.js", "text/javascript; charset=utf-8"),
    "/game/plugins/groundmarkers/GroundMarkerSharingManager.js": ("game/plugins/groundmarkers/GroundMarkerSharingManager.js", "text/javascript; charset=utf-8"),
    "/game/plugins/groundmarkers/groundMarkerPoints.js": ("game/plugins/groundmarkers/groundMarkerPoints.js", "text/javascript; charset=utf-8"),
    "/game/HintArrow.js": ("game/HintArrow.js", "text/javascript; charset=utf-8"),
    "/network/packet/ServerBinaryDecoder.js": ("network/packet/ServerBinaryDecoder.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetPrimaryAction.js": ("game/widgets/input/widgetPrimaryAction.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/choose-option.js": ("widgets/gl/choose-option.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/SocialSort.js": ("rs/cs2/SocialSort.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/StringCollation.js": ("rs/cs2/StringCollation.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/ChatHistory.js": ("rs/cs2/ChatHistory.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/handlers/inboundUi.js": ("network/serverConnection/handlers/inboundUi.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/chatbox.js": ("widgets/gl/chatbox.js", "text/javascript; charset=utf-8"),
    "/game/InputManager.js": ("game/InputManager.js", "text/javascript; charset=utf-8"),
    "/rs/MenuEntry.js": ("rs/MenuEntry.js", "text/javascript; charset=utf-8"),
    "/ui/menu/MenuAction.js": ("ui/menu/MenuAction.js", "text/javascript; charset=utf-8"),
    "/ui/menu/MenuEngine.js": ("ui/menu/MenuEngine.js", "text/javascript; charset=utf-8"),
    "/ui/menu/MenuState.js": ("ui/menu/MenuState.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/outgoing/interact.js": ("network/serverConnection/outgoing/interact.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/outgoing/movement.js": ("network/serverConnection/outgoing/movement.js", "text/javascript; charset=utf-8"),
    "/ui/menu/MenuBridge.js": ("ui/menu/MenuBridge.js", "text/javascript; charset=utf-8"),
    "/common/vars.js": ("common/vars.js", "text/javascript; charset=utf-8"),
    "/common/CollisionFlag.js": ("common/CollisionFlag.js", "text/javascript; charset=utf-8"),
    "/common/instance/InstanceTypes.js": ("common/instance/InstanceTypes.js", "text/javascript; charset=utf-8"),
    "/game/GameRenderer.js": ("game/GameRenderer.js", "text/javascript; charset=utf-8"),
    "/game/GameRenderers.js": ("game/GameRenderers.js", "text/javascript; charset=utf-8"),
    "/game/CameraViewport.js": ("game/CameraViewport.js", "text/javascript; charset=utf-8"),
    "/game/OsrsClient.js": ("game/OsrsClient.js", "text/javascript; charset=utf-8"),
    "/game/worldview/WorldEntity.js": ("game/worldview/WorldEntity.js", "text/javascript; charset=utf-8"),
    "/game/InteractionModes.js": ("game/InteractionModes.js", "text/javascript; charset=utf-8"),
    "/game/sailing/HelmSteering.js": ("game/sailing/HelmSteering.js", "text/javascript; charset=utf-8"),
    "/game/worldview/WorldViewManager.js": ("game/worldview/WorldViewManager.js", "text/javascript; charset=utf-8"),
    "/game/TransmitCycles.js": ("game/TransmitCycles.js", "text/javascript; charset=utf-8"),
    "/game/cs2/ClientScriptLoader.js": ("game/cs2/ClientScriptLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/db/DbRepository.js": ("rs/config/db/DbRepository.js", "text/javascript; charset=utf-8"),
    "/rs/config/db/DbRowLoader.js": ("rs/config/db/DbRowLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/db/DbTableLoader.js": ("rs/config/db/DbTableLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/db/ScriptVarType.js": ("rs/config/db/ScriptVarType.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/DbOps.js": ("rs/cs2/handlers/DbOps.js", "text/javascript; charset=utf-8"),
    "/rs/skill/skills.js": ("rs/skill/skills.js", "text/javascript; charset=utf-8"),
    "/rs/config/invtype/InvType.js": ("rs/config/invtype/InvType.js", "text/javascript; charset=utf-8"),
    "/rs/MathConstants.js": ("rs/MathConstants.js", "text/javascript; charset=utf-8"),
    "/rs/config/objtype/ObjModelLoader.js": ("rs/config/objtype/ObjModelLoader.js", "text/javascript; charset=utf-8"),
    "/rs/sprite/SpritePixels.js": ("rs/sprite/SpritePixels.js", "text/javascript; charset=utf-8"),
    "/ui/item/ItemIconRenderer.js": ("ui/item/ItemIconRenderer.js", "text/javascript; charset=utf-8"),
    "/rs/config/Type.js": ("rs/config/Type.js", "text/javascript; charset=utf-8"),
    "/rs/config/TypeLoader.js": ("rs/config/TypeLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/enumtype/EnumType.js": ("rs/config/enumtype/EnumType.js", "text/javascript; charset=utf-8"),
    "/rs/config/paramtype/ParamType.js": ("rs/config/paramtype/ParamType.js", "text/javascript; charset=utf-8"),
    "/rs/config/structtype/StructType.js": ("rs/config/structtype/StructType.js", "text/javascript; charset=utf-8"),
    "/rs/config/vartype/VarManager.js": ("rs/config/vartype/VarManager.js", "text/javascript; charset=utf-8"),
    "/rs/config/vartype/bit/VarBitType.js": ("rs/config/vartype/bit/VarBitType.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/ClientType.js": ("rs/cs2/ClientType.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/Cs2ArrayObject.js": ("rs/cs2/Cs2ArrayObject.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/Cs2Vm.js": ("rs/cs2/Cs2Vm.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/Opcodes.js": ("rs/cs2/Opcodes.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/ChatOps.js": ("rs/cs2/handlers/ChatOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/ClanOps.js": ("rs/cs2/handlers/ClanOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/SocialOps.js": ("rs/cs2/handlers/SocialOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/ClientOps.js": ("rs/cs2/handlers/ClientOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/ConfigOps.js": ("rs/cs2/handlers/ConfigOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/CoreOps.js": ("rs/cs2/handlers/CoreOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/LongOps.js": ("rs/cs2/handlers/LongOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/HandlerTypes.js": ("rs/cs2/handlers/HandlerTypes.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/MathOps.js": ("rs/cs2/handlers/MathOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/StringOps.js": ("rs/cs2/handlers/StringOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/UnsupportedOps.js": ("rs/cs2/handlers/UnsupportedOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/VarOps.js": ("rs/cs2/handlers/VarOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/WidgetEventOps.js": ("rs/cs2/handlers/WidgetEventOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/WidgetOps.js": ("rs/cs2/handlers/WidgetOps.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/index.js": ("rs/cs2/handlers/index.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/Script.js": ("rs/cs2/Script.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/ScriptEnd.js": ("rs/cs2/ScriptEnd.js", "text/javascript; charset=utf-8"),
    "/game/settings/allSettingsClient.js": ("game/settings/allSettingsClient.js", "text/javascript; charset=utf-8"),
    "/ui/UiScale.js": ("ui/UiScale.js", "text/javascript; charset=utf-8"),
    "/ui/ScreenBrightness.js": ("ui/ScreenBrightness.js", "text/javascript; charset=utf-8"),
    "/common/gamemode/GamemodeContentStore.js": ("common/gamemode/GamemodeContentStore.js", "text/javascript; charset=utf-8"),
    "/game/widgets/WidgetTransmitProcessor.js": ("game/widgets/WidgetTransmitProcessor.js", "text/javascript; charset=utf-8"),
    "/game/widgets/WidgetActionRouter.js": ("game/widgets/WidgetActionRouter.js", "text/javascript; charset=utf-8"),
    "/game/widgets/widgetActionPayload.js": ("game/widgets/widgetActionPayload.js", "text/javascript; charset=utf-8"),
    "/game/widgets/widgetActionHandlers.js": ("game/widgets/widgetActionHandlers.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/outgoing/bank.js": ("network/serverConnection/outgoing/bank.js", "text/javascript; charset=utf-8"),
    "/widgets/WidgetFlags.js": ("widgets/WidgetFlags.js", "text/javascript; charset=utf-8"),
    "/game/widgets/interaction/widgetDragHelpers.js": ("game/widgets/interaction/widgetDragHelpers.js", "text/javascript; charset=utf-8"),
    "/widgets/menu/utils.js": ("widgets/menu/utils.js", "text/javascript; charset=utf-8"),
    "/game/widgets/WidgetInteractionController.js": ("game/widgets/WidgetInteractionController.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetDragInput.js": ("game/widgets/input/widgetDragInput.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetReleaseInput.js": ("game/widgets/input/widgetReleaseInput.js", "text/javascript; charset=utf-8"),
    "/game/widgets/WidgetInputController.js": ("game/widgets/WidgetInputController.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetClickInput.js": ("game/widgets/input/widgetClickInput.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetInputSetup.js": ("game/widgets/input/widgetInputSetup.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/ChatKeyboard.js": ("game/widgets/input/ChatKeyboard.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetKeyboardInput.js": ("game/widgets/input/widgetKeyboardInput.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetHoldInput.js": ("game/widgets/input/widgetHoldInput.js", "text/javascript; charset=utf-8"),
    "/rs/config/meltype/MapElementType.js": ("rs/config/meltype/MapElementType.js", "text/javascript; charset=utf-8"),
    "/rs/config/meltype/MapElementTypeLoader.js": ("rs/config/meltype/MapElementTypeLoader.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetMinimapWheelInput.js": ("game/widgets/input/widgetMinimapWheelInput.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetScrollWheelInput.js": ("game/widgets/input/widgetScrollWheelInput.js", "text/javascript; charset=utf-8"),
    "/game/widgets/input/widgetShortcutInput.js": ("game/widgets/input/widgetShortcutInput.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/outgoing/widgets.js": ("network/serverConnection/outgoing/widgets.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/outgoing/inventoryChat.js": ("network/serverConnection/outgoing/inventoryChat.js", "text/javascript; charset=utf-8"),
    "/render/render/frame/render2.js": ("render/render/frame/render2.js", "text/javascript; charset=utf-8"),
    "/render/render/frame/render.js": ("render/render/frame/render.js", "text/javascript; charset=utf-8"),
    "/render/render/collision.js": ("render/render/collision.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/LoadingMessageOverlay.js": ("ui/devoverlay/LoadingMessageOverlay.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/WidgetsOverlay.js": ("ui/devoverlay/WidgetsOverlay.js", "text/javascript; charset=utf-8"),
    "/render/ChatheadFactory.js": ("render/ChatheadFactory.js", "text/javascript; charset=utf-8"),
    "/render/PlayerChatheadFactory.js": ("render/PlayerChatheadFactory.js", "text/javascript; charset=utf-8"),
    "/ui/model/ModelTriangles.js": ("ui/model/ModelTriangles.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/ModelTriangleRenderer.js": ("widgets/gl/ModelTriangleRenderer.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/gl-utils.js": ("widgets/gl/gl-utils.js", "text/javascript; charset=utf-8"),
    "/ui/model/Model2DRenderer.js": ("ui/model/Model2DRenderer.js", "text/javascript; charset=utf-8"),
    "/widgets/components/TextRenderer.js": ("widgets/components/TextRenderer.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/renderer.js": ("widgets/gl/renderer.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/texture-cache.js": ("widgets/gl/texture-cache.js", "text/javascript; charset=utf-8"),
    "/game/worldMap/WorldMapTileIcons.js": ("game/worldMap/WorldMapTileIcons.js", "text/javascript; charset=utf-8"),
    "/game/worldMap/WorldMapImageCache.js": ("game/worldMap/WorldMapImageCache.js", "text/javascript; charset=utf-8"),
    "/game/worldMap/WorldMapController.js": ("game/worldMap/WorldMapController.js", "text/javascript; charset=utf-8"),
    "/game/worldMap/WorldMapCompositeTexture.js": ("game/worldMap/WorldMapCompositeTexture.js", "text/javascript; charset=utf-8"),
    "/game/worldMap/WorldMapInput.js": ("game/worldMap/WorldMapInput.js", "text/javascript; charset=utf-8"),
    "/rs/map/WorldMapArchiveRenderer.js": ("rs/map/WorldMapArchiveRenderer.js", "text/javascript; charset=utf-8"),
    "/rs/map/decodeRgbPng.js": ("rs/map/decodeRgbPng.js", "text/javascript; charset=utf-8"),
    "/rs/map/WorldMapArea.js": ("rs/map/WorldMapArea.js", "text/javascript; charset=utf-8"),
    "/rs/cs2/handlers/WorldMapOps.js": ("rs/cs2/handlers/WorldMapOps.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/widgetsGl/worldMapLabels.js": ("widgets/gl/widgetsGl/worldMapLabels.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/widgetsGl/widgetDrawRules.js": ("widgets/gl/widgetsGl/widgetDrawRules.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/widgetsGl/interactionMenuCache.js": ("widgets/gl/widgetsGl/interactionMenuCache.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/widgetsGl/renderWidgetTree.js": ("widgets/gl/widgetsGl/renderWidgetTree.js", "text/javascript; charset=utf-8"),
    "/widgets/gl/widgetsOverlayFactory.js": ("widgets/gl/widgetsOverlayFactory.js", "text/javascript; charset=utf-8"),
    "/widgets/WidgetItemModel.js": ("widgets/WidgetItemModel.js", "text/javascript; charset=utf-8"),
    "/widgets/WidgetLoader.js": ("widgets/WidgetLoader.js", "text/javascript; charset=utf-8"),
    "/widgets/WidgetInteraction.js": ("widgets/WidgetInteraction.js", "text/javascript; charset=utf-8"),
    "/widgets/WidgetManager.js": ("widgets/WidgetManager.js", "text/javascript; charset=utf-8"),
    "/widgets/layout/WidgetLayout.js": ("widgets/layout/WidgetLayout.js", "text/javascript; charset=utf-8"),
    "/game/ecs/NpcEcs.js": ("game/ecs/NpcEcs.js", "text/javascript; charset=utf-8"),
    "/game/sync/BitStream.js": ("game/sync/BitStream.js", "text/javascript; charset=utf-8"),
    "/game/sync/NpcExactMove.js": ("game/sync/NpcExactMove.js", "text/javascript; charset=utf-8"),
    "/game/sync/NpcFaceTile.js": ("game/sync/NpcFaceTile.js", "text/javascript; charset=utf-8"),
    "/game/sync/NpcUpdateDecoder.js": ("game/sync/NpcUpdateDecoder.js", "text/javascript; charset=utf-8"),
    "/game/OsrsClientApp.js": ("game/OsrsClientApp.js", "text/javascript; charset=utf-8"),
    "/game/BrowserVarcsPersistence.js": ("game/BrowserVarcsPersistence.js", "text/javascript; charset=utf-8"),
    "/game/vars/VarcPersistence.js": ("game/vars/VarcPersistence.js", "text/javascript; charset=utf-8"),
    "/render/render/init/framebuffers.js": ("render/render/init/framebuffers.js", "text/javascript; charset=utf-8"),
    "/render/render/init/core.js": ("render/render/init/core.js", "text/javascript; charset=utf-8"),
    "/render/render/init/cache.js": ("render/render/init/cache.js", "text/javascript; charset=utf-8"),
    "/render/render/init/overlays.js": ("render/render/init/overlays.js", "text/javascript; charset=utf-8"),
    "/render/render/init/shaders.js": ("render/render/init/shaders.js", "text/javascript; charset=utf-8"),
    "/rs/config/vartype/VarcIntType.js": ("rs/config/vartype/VarcIntType.js", "text/javascript; charset=utf-8"),
    "/game/audio/MusicSystem.js": ("game/audio/MusicSystem.js", "text/javascript; charset=utf-8"),
    "/game/audio/VorbisWasm.js": ("game/audio/VorbisWasm.js", "text/javascript; charset=utf-8"),
    "/game/audio/music/patch/MusicPatch.js": ("game/audio/music/patch/MusicPatch.js", "text/javascript; charset=utf-8"),
    "/game/audio/music/patch/MusicPatchNode2.js": ("game/audio/music/patch/MusicPatchNode2.js", "text/javascript; charset=utf-8"),
    "/game/audio/music/patch/MusicTrack.js": ("game/audio/music/patch/MusicTrack.js", "text/javascript; charset=utf-8"),
    "/game/audio/music/patch/SoundCache.js": ("game/audio/music/patch/SoundCache.js", "text/javascript; charset=utf-8"),
    "/game/audio/music/realtime/MusicWorkletProcessor.js": ("game/audio/music/realtime/MusicWorkletProcessor.js", "text/javascript; charset=utf-8"),
    "/game/audio/music/realtime/RealtimeMidiSynth.js": ("game/audio/music/realtime/RealtimeMidiSynth.js", "text/javascript; charset=utf-8"),
    "/rs/audio/vorbis/VorbisBitReader.js": ("rs/audio/vorbis/VorbisBitReader.js", "text/javascript; charset=utf-8"),
    "/rs/audio/vorbis/VorbisCodebook.js": ("rs/audio/vorbis/VorbisCodebook.js", "text/javascript; charset=utf-8"),
    "/rs/audio/vorbis/VorbisFloor.js": ("rs/audio/vorbis/VorbisFloor.js", "text/javascript; charset=utf-8"),
    "/rs/audio/vorbis/VorbisMapping.js": ("rs/audio/vorbis/VorbisMapping.js", "text/javascript; charset=utf-8"),
    "/rs/audio/vorbis/VorbisResidue.js": ("rs/audio/vorbis/VorbisResidue.js", "text/javascript; charset=utf-8"),
    "/rs/audio/vorbis/VorbisSample.js": ("rs/audio/vorbis/VorbisSample.js", "text/javascript; charset=utf-8"),
    "/rs/audio/vorbis/VorbisUtils.js": ("rs/audio/vorbis/VorbisUtils.js", "text/javascript; charset=utf-8"),
    "/rs/config/hitsplat/HitSplatType.js": ("rs/config/hitsplat/HitSplatType.js", "text/javascript; charset=utf-8"),
    "/rs/config/healthbar/HealthBarDefinition.js": ("rs/config/healthbar/HealthBarDefinition.js", "text/javascript; charset=utf-8"),
    "/game/audio/AudioVarpController.js": ("game/audio/AudioVarpController.js", "text/javascript; charset=utf-8"),
    "/rs/util/StringUtil.js": ("rs/util/StringUtil.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/OverheadTextOverlay.js": ("ui/devoverlay/OverheadTextOverlay.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/OverheadPrayerOverlay.js": ("ui/devoverlay/OverheadPrayerOverlay.js", "text/javascript; charset=utf-8"),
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
    "/rs/font/textTemplates.js": ("rs/font/textTemplates.js", "text/javascript; charset=utf-8"),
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
    "/rs/chat/ChatText.js": ("rs/chat/ChatText.js", "text/javascript; charset=utf-8"),
    "/rs/cache/CacheFiles.js": ("rs/cache/CacheFiles.js", "text/javascript; charset=utf-8"),
    "/rs/cache/CacheSystem.js": ("rs/cache/CacheSystem.js", "text/javascript; charset=utf-8"),
    "/rs/cache/IndexType.js": ("rs/cache/IndexType.js", "text/javascript; charset=utf-8"),
    "/rs/cache/js5/GroupMissingError.js": ("rs/cache/js5/GroupMissingError.js", "text/javascript; charset=utf-8"),
    "/rs/cache/js5/HttpRange.js": ("rs/cache/js5/HttpRange.js", "text/javascript; charset=utf-8"),
    "/rs/cache/js5/Js5Coordinator.js": ("rs/cache/js5/Js5Coordinator.js", "text/javascript; charset=utf-8"),
    "/rs/cache/js5/Js5Persistence.js": ("rs/cache/js5/Js5Persistence.js", "text/javascript; charset=utf-8"),
    "/rs/cache/js5/Js5RangeClient.js": ("rs/cache/js5/Js5RangeClient.js", "text/javascript; charset=utf-8"),
    "/rs/cache/js5/PresenceBitset.js": ("rs/cache/js5/PresenceBitset.js", "text/javascript; charset=utf-8"),
    "/rs/cache/store/MemoryStore.js": ("rs/cache/store/MemoryStore.js", "text/javascript; charset=utf-8"),
    "/rs/cache/store/Sector.js": ("rs/cache/store/Sector.js", "text/javascript; charset=utf-8"),
    "/rs/cache/store/SectorCluster.js": ("rs/cache/store/SectorCluster.js", "text/javascript; charset=utf-8"),
    "/rs/cache/store/SparseDat2.js": ("rs/cache/store/SparseDat2.js", "text/javascript; charset=utf-8"),
    "/rs/cache/store/SparseMemoryStore.js": ("rs/cache/store/SparseMemoryStore.js", "text/javascript; charset=utf-8"),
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
    "/rs/scene/SceneNormals.js": ("rs/scene/SceneNormals.js", "text/javascript; charset=utf-8"),
    "/rs/scene/WallDecorationOffset.js": ("rs/scene/WallDecorationOffset.js", "text/javascript; charset=utf-8"),
    "/game/PlayerAnimController.js": ("game/PlayerAnimController.js", "text/javascript; charset=utf-8"),
    "/game/ecs/PlayerEcs.js": ("game/ecs/PlayerEcs.js", "text/javascript; charset=utf-8"),
    "/game/scene/ActorFootprint.js": ("game/scene/ActorFootprint.js", "text/javascript; charset=utf-8"),
    "/game/scene/PlaneResolver.js": ("game/scene/PlaneResolver.js", "text/javascript; charset=utf-8"),
    "/game/scene/TileRenderFlags.js": ("game/scene/TileRenderFlags.js", "text/javascript; charset=utf-8"),
    "/render/shaders/includes/height-map.js": ("render/shaders/includes/height-map.js", "text/javascript; charset=utf-8"),
    "/render/shaders/includes/multi-draw.js": ("render/shaders/includes/multi-draw.js", "text/javascript; charset=utf-8"),
    "/game/scene/BridgeHeightSampler.js": ("game/scene/BridgeHeightSampler.js", "text/javascript; charset=utf-8"),
    "/game/scene/TileSurface.js": ("game/scene/TileSurface.js", "text/javascript; charset=utf-8"),
    "/render/loader/SdMapLoaderInput.js": ("render/loader/SdMapLoaderInput.js", "text/javascript; charset=utf-8"),
    "/render/loader/SdMapDataLoader.js": ("render/loader/SdMapDataLoader.js", "text/javascript; charset=utf-8"),
    "/game/plugins/animationsmoothing/exclusions.js": ("game/plugins/animationsmoothing/exclusions.js", "text/javascript; charset=utf-8"),
    "/common/utils/BuildSteps.js": ("common/utils/BuildSteps.js", "text/javascript; charset=utf-8"),
    "/common/utils/Int32IndexMap.js": ("common/utils/Int32IndexMap.js", "text/javascript; charset=utf-8"),
    "/render/buffer/ModelHashBuffer.js": ("render/buffer/ModelHashBuffer.js", "text/javascript; charset=utf-8"),
    "/render/loader/SceneChunkCache.js": ("render/loader/SceneChunkCache.js", "text/javascript; charset=utf-8"),
    "/render/buffer/SceneBuffer.js": ("render/buffer/SceneBuffer.js", "text/javascript; charset=utf-8"),
    "/render/DrawRange.js": ("render/DrawRange.js", "text/javascript; charset=utf-8"),
    "/render/buffer/IndexBuffer.js": ("render/buffer/IndexBuffer.js", "text/javascript; charset=utf-8"),
    "/render/buffer/VertexBuffer.js": ("render/buffer/VertexBuffer.js", "text/javascript; charset=utf-8"),
    "/render/player/PlayerFaceOrder.js": ("render/player/PlayerFaceOrder.js", "text/javascript; charset=utf-8"),
    "/render/render/anim/npc2.js": ("render/render/anim/npc2.js", "text/javascript; charset=utf-8"),
    "/render/render/textures/setup.js": ("render/render/textures/setup.js", "text/javascript; charset=utf-8"),
    "/render/render/anim/npc.js": ("render/render/anim/npc.js", "text/javascript; charset=utf-8"),
    "/render/player/PlayerRenderer.js": ("render/player/PlayerRenderer.js", "text/javascript; charset=utf-8"),
    "/render/MapGeometryUpload.js": ("render/MapGeometryUpload.js", "text/javascript; charset=utf-8"),
    "/render/render/streaming.js": ("render/render/streaming.js", "text/javascript; charset=utf-8"),
    "/render/render/streaming2.js": ("render/render/streaming2.js", "text/javascript; charset=utf-8"),
    "/render/render/constants.js": ("render/render/constants.js", "text/javascript; charset=utf-8"),
    "/render/render/map.js": ("render/render/map.js", "text/javascript; charset=utf-8"),
    "/render/WebGLMapSquare.js": ("render/WebGLMapSquare.js", "text/javascript; charset=utf-8"),
    "/render/loader/HdTerrainGaps.js": ("render/loader/HdTerrainGaps.js", "text/javascript; charset=utf-8"),
    "/scene_geometry.js": ("scene_geometry.js", "text/javascript; charset=utf-8"),
    "/render/render/instance.js": ("render/render/instance.js", "text/javascript; charset=utf-8"),
    "/rs/scene/SceneBuilder.js": ("rs/scene/SceneBuilder.js", "text/javascript; charset=utf-8"),
    "/rs/scene/CollisionMap.js": ("rs/scene/CollisionMap.js", "text/javascript; charset=utf-8"),
    "/rs/scene/Scene.js": ("rs/scene/Scene.js", "text/javascript; charset=utf-8"),
    "/rs/util/HeightCalc.js": ("rs/util/HeightCalc.js", "text/javascript; charset=utf-8"),
    "/rs/scene/entity/LocEntity.js": ("rs/scene/entity/LocEntity.js", "text/javascript; charset=utf-8"),
    "/rs/scene/LocPacketAnimation.js": ("rs/scene/LocPacketAnimation.js", "text/javascript; charset=utf-8"),
    "/rs/model/Model.js": ("rs/model/Model.js", "text/javascript; charset=utf-8"),
    "/render/loc/MultiLocVarps.js": ("render/loc/MultiLocVarps.js", "text/javascript; charset=utf-8"),
    "/render/loc/SceneLocs.js": ("render/loc/SceneLocs.js", "text/javascript; charset=utf-8"),
    "/rs/config/loctype/LocModelLoader.js": ("rs/config/loctype/LocModelLoader.js", "text/javascript; charset=utf-8"),
    "/rs/config/loctype/LocType.js": ("rs/config/loctype/LocType.js", "text/javascript; charset=utf-8"),
    "/rs/config/loctype/LocModelType.js": ("rs/config/loctype/LocModelType.js", "text/javascript; charset=utf-8"),
    "/rs/config/loctype/LocTypeLoader.js": ("rs/config/loctype/LocTypeLoader.js", "text/javascript; charset=utf-8"),
    "/rs/map/MapFileLoader.js": ("rs/map/MapFileLoader.js", "text/javascript; charset=utf-8"),
    "/rs/map/MapFileIndex.js": ("rs/map/MapFileIndex.js", "text/javascript; charset=utf-8"),
    "/game/Frustum.js": ("game/Frustum.js", "text/javascript; charset=utf-8"),
    "/game/MapManager.js": ("game/MapManager.js", "text/javascript; charset=utf-8"),
    "/common/chat/chatFormatting.js": ("common/chat/chatFormatting.js", "text/javascript; charset=utf-8"),
    "/common/utils/DeviceUtil.js": ("common/utils/DeviceUtil.js", "text/javascript; charset=utf-8"),
    "/game/Caches.js": ("game/Caches.js", "text/javascript; charset=utf-8"),
    "/render/render/tick.js": ("render/render/tick.js", "text/javascript; charset=utf-8"),
    "/render/render/misc.js": ("render/render/misc.js", "text/javascript; charset=utf-8"),
    "/render/loader/FarScene.js": ("render/loader/FarScene.js", "text/javascript; charset=utf-8"),
    "/render/loc/FloorDecorationFit.js": ("render/loc/FloorDecorationFit.js", "text/javascript; charset=utf-8"),
    "/render/loader/FarMapData.js": ("render/loader/FarMapData.js", "text/javascript; charset=utf-8"),
    "/render/SceneryPolicy.js": ("render/SceneryPolicy.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/handlers/inboundSync.js": ("network/serverConnection/handlers/inboundSync.js", "text/javascript; charset=utf-8"),
    "/render/RenderDistancePolicy.js": ("render/RenderDistancePolicy.js", "text/javascript; charset=utf-8"),
    "/game/roof/RoofVisibility.js": ("game/roof/RoofVisibility.js", "text/javascript; charset=utf-8"),
    "/render/RoofCutaway.js": ("render/RoofCutaway.js", "text/javascript; charset=utf-8"),
    "/render/SceneryVisibility.js": ("render/SceneryVisibility.js", "text/javascript; charset=utf-8"),
    "/render/FollowFocal.js": ("render/FollowFocal.js", "text/javascript; charset=utf-8"),
    "/render/CameraPitchFloor.js": ("render/CameraPitchFloor.js", "text/javascript; charset=utf-8"),
    "/render/render/camera2.js": ("render/render/camera2.js", "text/javascript; charset=utf-8"),
    "/render/render/camera/roof.js": ("render/render/camera/roof.js", "text/javascript; charset=utf-8"),
    "/render/render/draw2.js": ("render/render/draw2.js", "text/javascript; charset=utf-8"),
    "/render/render/tick2.js": ("render/render/tick2.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/Overlay.js": ("ui/devoverlay/Overlay.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/HitsplatOverlay.js": ("ui/devoverlay/HitsplatOverlay.js", "text/javascript; charset=utf-8"),
    "/ui/devoverlay/HealthBarOverlay.js": ("ui/devoverlay/HealthBarOverlay.js", "text/javascript; charset=utf-8"),
    "/render/render/overlays2.js": ("render/render/overlays2.js", "text/javascript; charset=utf-8"),
    "/render/render/overlays4.js": ("render/render/overlays4.js", "text/javascript; charset=utf-8"),
    "/game/audio/SoundEffectSystem.js": ("game/audio/SoundEffectSystem.js", "text/javascript; charset=utf-8"),
    "/game/audio/audioContext.js": ("game/audio/audioContext.js", "text/javascript; charset=utf-8"),
    "/game/sync/InventoryStopTransmit.js": ("game/sync/InventoryStopTransmit.js", "text/javascript; charset=utf-8"),
    "/game/sync/NpcSpecificEffects.js": ("game/sync/NpcSpecificEffects.js", "text/javascript; charset=utf-8"),
    "/render/gfx/GfxManager.js": ("render/gfx/GfxManager.js", "text/javascript; charset=utf-8"),
    "/render/gfx/GfxRenderer.js": ("render/gfx/GfxRenderer.js", "text/javascript; charset=utf-8"),
    "/render/gfx/SpotAnimGpuCache.js": ("render/gfx/SpotAnimGpuCache.js", "text/javascript; charset=utf-8"),
    "/rs/audio/SoundEffectLoader.js": ("rs/audio/SoundEffectLoader.js", "text/javascript; charset=utf-8"),
    "/rs/audio/legacy/AudioFilter.js": ("rs/audio/legacy/AudioFilter.js", "text/javascript; charset=utf-8"),
    "/rs/audio/legacy/Instrument.js": ("rs/audio/legacy/Instrument.js", "text/javascript; charset=utf-8"),
    "/rs/audio/legacy/SoundEffect.js": ("rs/audio/legacy/SoundEffect.js", "text/javascript; charset=utf-8"),
    "/rs/audio/legacy/SoundEnvelope.js": ("rs/audio/legacy/SoundEnvelope.js", "text/javascript; charset=utf-8"),
    "/render/gfx/GfxCache.js": ("render/gfx/GfxCache.js", "text/javascript; charset=utf-8"),
    "/render/projectiles/Projectile.js": ("render/projectiles/Projectile.js", "text/javascript; charset=utf-8"),
    "/render/projectiles/ProjectileManager.js": ("render/projectiles/ProjectileManager.js", "text/javascript; charset=utf-8"),
    "/render/projectiles/ProjectileRenderer.js": ("render/projectiles/ProjectileRenderer.js", "text/javascript; charset=utf-8"),
    "/rs/config/spotanimtype/SpotAnimType.js": ("rs/config/spotanimtype/SpotAnimType.js", "text/javascript; charset=utf-8"),
    "/rs/config/spotanimtype/SpotAnimTypeLoader.js": ("rs/config/spotanimtype/SpotAnimTypeLoader.js", "text/javascript; charset=utf-8"),
    "/game/worker/MapSquareCache.js": ("game/worker/MapSquareCache.js", "text/javascript; charset=utf-8"),
    "/game/worker/NpcPoseJob.js": ("game/worker/NpcPoseJob.js", "text/javascript; charset=utf-8"),
    "/game/worker/SparseRetry.js": ("game/worker/SparseRetry.js", "text/javascript; charset=utf-8"),
    "/game/worker/WorldMapTileJob.js": ("game/worker/WorldMapTileJob.js", "text/javascript; charset=utf-8"),
    "/game/worker/RenderDataWorker.js": ("game/worker/RenderDataWorker.js", "text/javascript; charset=utf-8"),
    "/game/worker/RenderDataWorkerPool.js": ("game/worker/RenderDataWorkerPool.js", "text/javascript; charset=utf-8"),
    "/game/GameContainer.css": ("game/GameContainer.css", "text/css; charset=utf-8"),
    "/game/render/RenderStats.js": ("game/render/RenderStats.js", "text/javascript; charset=utf-8"),
    "/game/render/Renderer.js": ("game/render/Renderer.js", "text/javascript; charset=utf-8"),
    "/render/DrawBackend.js": ("render/DrawBackend.js", "text/javascript; charset=utf-8"),
    "/render/SceneFrameHold.js": ("render/SceneFrameHold.js", "text/javascript; charset=utf-8"),
    "/render/SceneResolution.js": ("render/SceneResolution.js", "text/javascript; charset=utf-8"),
    "/render/WebGLOsrsRenderer.js": ("render/WebGLOsrsRenderer.js", "text/javascript; charset=utf-8"),
    "/render/render/settings.js": ("render/render/settings.js", "text/javascript; charset=utf-8"),
    "/render/render/quality.js": ("render/render/quality.js", "text/javascript; charset=utf-8"),
    "/ui/Canvas.js": ("ui/Canvas.js", "text/javascript; charset=utf-8"),
    "/game/GameContainer.js": ("game/GameContainer.js", "text/javascript; charset=utf-8"),
    "/game/login/GameState.js": ("game/login/GameState.js", "text/javascript; charset=utf-8"),
    "/game/plugins/notes/NotesPanel.js": ("game/plugins/notes/NotesPanel.js", "text/javascript; charset=utf-8"),
    "/game/plugins/notes/NotesPlugin.js": ("game/plugins/notes/NotesPlugin.js", "text/javascript; charset=utf-8"),
    "/game/performance/DisplayFps.js": ("game/performance/DisplayFps.js", "text/javascript; charset=utf-8"),
    "/game/performance/PerformanceConfig.js": ("game/performance/PerformanceConfig.js", "text/javascript; charset=utf-8"),
    "/game/performance/PerformancePlugin.js": ("game/performance/PerformancePlugin.js", "text/javascript; charset=utf-8"),
    "/game/performance/PerformancePolicy.js": ("game/performance/PerformancePolicy.js", "text/javascript; charset=utf-8"),
    "/game/sidebar/BrowserSidebarPersistence.js": ("game/sidebar/BrowserSidebarPersistence.js", "text/javascript; charset=utf-8"),
    "/game/sidebar/PluginHub.css": ("game/sidebar/PluginHub.css", "text/css; charset=utf-8"),
    "/game/sidebar/Sidebar.css": ("game/sidebar/Sidebar.css", "text/css; charset=utf-8"),
    "/game/sidebar/Sidebar.js": ("game/sidebar/Sidebar.js", "text/javascript; charset=utf-8"),
    "/game/sidebar/SidebarPanel.js": ("game/sidebar/SidebarPanel.js", "text/javascript; charset=utf-8"),
    "/game/sidebar/SidebarPanels.css": ("game/sidebar/SidebarPanels.css", "text/css; charset=utf-8"),
    "/game/sidebar/SidebarRail.js": ("game/sidebar/SidebarRail.js", "text/javascript; charset=utf-8"),
    "/game/sidebar/SidebarStore.js": ("game/sidebar/SidebarStore.js", "text/javascript; charset=utf-8"),
    "/game/sidebar/SidebarToggleArrow.js": ("game/sidebar/SidebarToggleArrow.js", "text/javascript; charset=utf-8"),
    "/game/sidebar/SidebarTooltip.js": ("game/sidebar/SidebarTooltip.js", "text/javascript; charset=utf-8"),
    "/game/sidebar/sidebarShortcuts.js": ("game/sidebar/sidebarShortcuts.js", "text/javascript; charset=utf-8"),
    "/game/sidebar/useSidebarMode.js": ("game/sidebar/useSidebarMode.js", "text/javascript; charset=utf-8"),
    "/game/state/GameStateMachine.js": ("game/state/GameStateMachine.js", "text/javascript; charset=utf-8"),
    "/game/useResponsiveGameframe.js": ("game/useResponsiveGameframe.js", "text/javascript; charset=utf-8"),
    "/network/serverConnection/timing.js": ("network/serverConnection/timing.js", "text/javascript; charset=utf-8"),
    "/game/useSubscribedGameState.js": ("game/useSubscribedGameState.js", "text/javascript; charset=utf-8"),
    "/runelite/config_edit_icon.png": ("public/runelite/config_edit_icon.png", "image/png"),
    "/runelite/config_icon.png": ("public/runelite/config_icon.png", "image/png"),
    "/runelite/notes_icon.png": ("public/runelite/notes_icon.png", "image/png"),
    "/runelite/open_rs.png": ("public/runelite/open_rs.png", "image/png"),
    "/runelite/search.png": ("public/runelite/search.png", "image/png"),
    "/runelite/star_on.png": ("public/runelite/star_on.png", "image/png"),
    "/runelite/switcher_on.png": ("public/runelite/switcher_on.png", "image/png"),
    "/runelite/api/GameState.js": ("runelite/api/GameState.js", "text/javascript; charset=utf-8"),
    "/runelite/api/events/ConfigChanged.js": ("runelite/api/events/ConfigChanged.js", "text/javascript; charset=utf-8"),
    "/runelite/api/events/GameStateChanged.js": ("runelite/api/events/GameStateChanged.js", "text/javascript; charset=utf-8"),
    "/runelite/api/events/GameTick.js": ("runelite/api/events/GameTick.js", "text/javascript; charset=utf-8"),
    "/runelite/api/events/PluginChanged.js": ("runelite/api/events/PluginChanged.js", "text/javascript; charset=utf-8"),
    "/runelite/api/events/index.js": ("runelite/api/events/index.js", "text/javascript; charset=utf-8"),
    "/runelite/client/RuneLite.js": ("runelite/client/RuneLite.js", "text/javascript; charset=utf-8"),
    "/runelite/client/config/ConfigItem.js": ("runelite/client/config/ConfigItem.js", "text/javascript; charset=utf-8"),
    "/runelite/client/config/ConfigManager.js": ("runelite/client/config/ConfigManager.js", "text/javascript; charset=utf-8"),
    "/runelite/client/config/ConfigStorage.js": ("runelite/client/config/ConfigStorage.js", "text/javascript; charset=utf-8"),
    "/runelite/client/config/FontType.js": ("runelite/client/config/FontType.js", "text/javascript; charset=utf-8"),
    "/runelite/client/config/Keybind.js": ("runelite/client/config/Keybind.js", "text/javascript; charset=utf-8"),
    "/runelite/client/config/RuneLiteConfig.js": ("runelite/client/config/RuneLiteConfig.js", "text/javascript; charset=utf-8"),
    "/runelite/client/eventbus/EventBus.js": ("runelite/client/eventbus/EventBus.js", "text/javascript; charset=utf-8"),
    "/runelite/client/plugins/Plugin.js": ("runelite/client/plugins/Plugin.js", "text/javascript; charset=utf-8"),
    "/runelite/client/plugins/PluginInjector.js": ("runelite/client/plugins/PluginInjector.js", "text/javascript; charset=utf-8"),
    "/runelite/client/plugins/PluginManager.js": ("runelite/client/plugins/PluginManager.js", "text/javascript; charset=utf-8"),
    "/runelite/client/plugins/config/ConfigPlugin.js": ("runelite/client/plugins/config/ConfigPlugin.js", "text/javascript; charset=utf-8"),
    "/runelite/client/plugins/config/configurationRequests.js": ("runelite/client/plugins/config/configurationRequests.js", "text/javascript; charset=utf-8"),
    "/runelite/client/plugins/index.js": ("runelite/client/plugins/index.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/ClientToolbar.js": ("runelite/client/ui/ClientToolbar.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/NavigationButton.js": ("runelite/client/ui/NavigationButton.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/SidebarLayout.js": ("runelite/client/ui/SidebarLayout.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/config/ConfigPanel.js": ("runelite/client/ui/config/ConfigPanel.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/plugin/PluginConfigView.js": ("runelite/client/ui/plugin/PluginConfigView.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/plugin/PluginListItem.js": ("runelite/client/ui/plugin/PluginListItem.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/plugin/PluginListPanel.js": ("runelite/client/ui/plugin/PluginListPanel.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/plugin/PluginToggleButton.js": ("runelite/client/ui/plugin/PluginToggleButton.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/plugin/pinnedPlugins.js": ("runelite/client/ui/plugin/pinnedPlugins.js", "text/javascript; charset=utf-8"),
    "/runelite/client/ui/runeliteImages.js": ("runelite/client/ui/runeliteImages.js", "text/javascript; charset=utf-8"),
    "/runelite/impl/GameStateMapping.js": ("runelite/impl/GameStateMapping.js", "text/javascript; charset=utf-8"),
    "/media/RuneScape-Bold-12.ttf": ("media/RuneScape-Bold-12.ttf", "font/ttf"),
    "/media/RuneScape-Plain-11.ttf": ("media/RuneScape-Plain-11.ttf", "font/ttf"),
    "/media/RuneScape-Plain-12.ttf": ("media/RuneScape-Plain-12.ttf", "font/ttf"),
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


def ground_target(registry, item, session):
    return registry.find_visible(item.obj_id, *item.coord_key, session.username,
                                 area=getattr(session, "private_area", None))


def visible_ground_items(game, session):
    registry = game.ground_objs
    ride = getattr(session, "worldentity_ride", None)
    current_world = ride[0] if ride else None
    for item in registry._by_uid.values():
        visible, world = ground_item_view(registry, item, session)
        if not visible:
            continue
        definition = game.entity_defs.objs.get(item.obj_id)
        primary_take = not definition or (definition.ops.get(3) or "Take").casefold() == "take"
        target = ground_target(registry, item, session)
        yield {"uid": item.uid, "itemId": item.obj_id, "name": obj_name(game, item.obj_id),
               "count": item.count, "x": item.x, "z": item.z, "level": item.level,
               "opFlags": item.op_flags, "take": primary_take and target is item and current_world == world,
               **({"worldViewId": world} if world is not None else {})}


def ground_item_view(registry, item, session):
    ride = getattr(session, "worldentity_ride", None)
    deck = boat_at(item.x, item.z)
    area = getattr(session, "private_area", None)
    if deck is None:
        plane = ride[3] if ride else session.cur_level
        return (registry.is_visible(item, plane, session.username, area=area)
                and zone_key(item.x, item.z, item.level) in session.visible_zone_keys), None
    tracker = getattr(session, "we_tracker", None)
    tracked = tracker is not None and tracker.allocations.get(deck.we_index) is deck.allocation
    aboard = ride is not None and ride[0] == deck.we_index
    return ((tracked or aboard) and can_see_boat(session, deck)
            and registry.is_visible(item, item.level, session.username, area=area)), deck.we_index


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
    position["combatLevel"] = getattr(session.player_info_state, "combat_level", 3)
    if observer is None:
        values = getattr(getattr(session, "varps", None), "varps", {})
        target = values.get(1075, -1)  # revision 243 playertarget
        position["combatTargetPlayerIndex"] = -1 if target == -1 else target & 0x7ff
    info = session.player_info_state
    registry = getattr(info, "registry", None)
    position["allocation"] = registry.allocation(info.local_index) if registry else 0
    prayer = getattr(info, "overhead_icon", None)
    if prayer is not None and prayer >= 0:
        position["headIconPrayer"] = prayer
    if getattr(info, "render_teleport", False):
        position["gait"] = "teleport"
    traversal = getattr(info, "render_traversal", None)
    if traversal is not None:
        position["traversal"] = traversal
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None and in_instance_area(session.cur_x):
        position["onWorldEntity"] = True
        position["worldViewId"] = ride[0]
    position["orientation"] = getattr(info, "active_face_angle", 0)
    if getattr(info, "active_face_entity", None) is not None:
        position["interactionIndex"] = info.active_face_entity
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
        if npc is not None and same_area(session, npc):
            yield 0, index, npc.type_id, npc
    if views:
        from content.skills.sailing.sailing_defs import BOAT_TYPES
        for view, (type_id, _, _) in views.items():
            for boat in BOAT_TYPES.values():
                if boat.we_type_id == type_id:
                    yield view, boat.hp_npc_index, boat.hp_npc_id, None
                    break


_EFFECT_PACKET_TYPES = {
    ServerProt.SYNTH_SOUND[0]: "sound",
    ServerProt.NPC_SPOTANIM_SPECIFIC_V2[0]: "npc_spot",
    ServerProt.PLAYER_SPOTANIM_SPECIFIC_V2[0]: "player_spot",
}

_SCENERY_PACKET_TYPES = {
    ServerProt.MAP_ANIM[0]: "map_anim",
    ServerProt.MAP_ANIM_SPECIFIC[0]: "map_anim_specific",
    ServerProt.UPDATE_ZONE_PARTIAL_FOLLOWS_V2[0]: "zone_partial",
    ServerProt.UPDATE_ZONE_FULL_FOLLOWS_V2[0]: "zone_full",
    ServerProt.LOC_ADD_CHANGE_V3[0]: "loc_add_change_v3",
    ServerProt.LOC_ADD_CHANGE_V4[0]: "loc_add_change_v4",
    ServerProt.LOC_DEL[0]: "loc_del",
    ServerProt.LOC_ANIM[0]: "loc_anim",
}

_UI_PACKET_TYPES = {
    ServerProt.MESSAGE_GAME[0]: "message_game",
    ServerProt.HIDENPCOPS[0]: "hide_npc_ops",
    ServerProt.HIDEOBJOPS[0]: "hide_obj_ops",
    ServerProt.SET_PLAYER_OP[0]: "set_player_op",
    ServerProt.CAM_TARGET_V4[0]: "camera_target",
    ServerProt.CAM_RESET[0]: "camera_reset",
    ServerProt.SET_INTERACTION_MODE[0]: "set_interaction_mode",
    ServerProt.RESET_INTERACTION_MODE[0]: "reset_interaction_mode",
    ServerProt.SET_MAP_FLAG_V2[0]: "set_map_flag_v2",
    ServerProt.HINT_ARROW[0]: "hint_arrow",
    ServerProt.CHAT_FILTER_SETTINGS[0]: "chat_filter_settings",
    ServerProt.CHAT_FILTER_SETTINGS_PRIVATECHAT[0]: "chat_filter_private",
    ServerProt.TRIGGER_ONDIALOGABORT[0]: "trigger_ondialogabort",
    ServerProt.IF_OPENTOP[0]: "if_open_top",
    ServerProt.IF_OPENSUB[0]: "if_open_sub",
    ServerProt.IF_CLOSESUB[0]: "if_close_sub",
    ServerProt.IF_SETOBJECT[0]: "if_set_object",
    ServerProt.IF_SETANIM[0]: "if_set_anim",
    ServerProt.IF_SETNPCHEAD[0]: "if_set_npc_head",
    ServerProt.IF_SETPLAYERHEAD[0]: "if_set_player_head",
    ServerProt.IF_SETTEXT[0]: "if_set_text",
    ServerProt.IF_SETHIDE[0]: "if_set_hide",
    ServerProt.IF_SETEVENTS_V2[0]: "if_set_events_v2",
    ServerProt.RUNCLIENTSCRIPT[0]: "run_client_script",
    ServerProt.VARP_SMALL[0]: "varp_small",
    ServerProt.VARP_LARGE[0]: "varp_large",
    ServerProt.VARP_LONG[0]: "varp_long",
    ServerProt.VARP_RESET[0]: "varp_reset",
    ServerProt.UPDATE_INV_STOPTRANSMIT[0]: "update_inv_stoptransmit",
    ServerProt.UPDATE_INV_FULL[0]: "update_inv_full",
    ServerProt.UPDATE_INV_PARTIAL[0]: "update_inv_partial",
    ServerProt.UPDATE_STAT_V2[0]: "update_stat",
    ServerProt.UPDATE_RUNENERGY_V2[0]: "run_energy",
    ServerProt.UPDATE_RUNWEIGHT[0]: "run_weight",
}


async def relay_ticks(ws, native, session=None, game=None, selectors=None, previous_vars=None,
                      *, has_npc_archive=False, widget_actions=None):
    """Drain native output and let the page show a live server connection."""
    tick = 0
    world = level = 0
    base = getattr(native, "npc_build_base", None)
    player_info_tick = 0
    contacts = ((), ())
    origins = {}
    views = {}
    world_entity_rebuilds = []
    world_entity_infos = []
    world_entity_scenery = []
    deck_bases = {}
    server_packets = []
    root_packet = None
    fade_open = False
    while True:
        opcode, payload = await native.receive()
        # if_move_gameframe sends the root and all IF_MOVESUBs together.
        # Collect the native source/destination pairs before replacing the root.
        if root_packet is not None:
            if opcode == ServerProt.IF_MOVESUB[0]:
                dest, source = struct.unpack(">II", payload)
                root_packet.setdefault("transfers", []).append((source, dest))
                continue
            if widget_actions is not None:
                widget_actions.set_root(root_payload, root_packet.get("transfers", ()))
            root_packet = None
        after_fade_open = fade_open
        fade_open = opcode == ServerProt.IF_OPENSUB[0] and int.from_bytes(payload[:2], "big") == interfaces.fade_overlay
        if opcode == ServerProt.SET_ACTIVE_WORLD_V2[0]:
            world, level = decode_active_world(payload)
        elif opcode in _SCENERY_PACKET_TYPES:
            build_base = deck_bases.get(world) if world else base
            if build_base is not None:
                packets = world_entity_scenery if world else server_packets
                packets.append({
                    "type": _SCENERY_PACKET_TYPES[opcode],
                    "bytes": base64.b64encode(payload).decode("ascii"),
                    "buildBase": build_base,
                    **({"level": level} if opcode == ServerProt.MAP_ANIM_SPECIFIC[0] else {}),
                    **({"worldViewId": world} if world else {}),
                })
        elif opcode in _UI_PACKET_TYPES:
            if opcode == ServerProt.IF_OPENSUB[0] and int.from_bytes(payload[:2], "big") == interfaces.all_settings:
                if catalog := send_settings_catalog():
                    server_packets.append(catalog)
            metadata = None
            if widget_actions is not None and opcode != ServerProt.IF_OPENTOP[0]:
                metadata = widget_actions.record(_UI_PACKET_TYPES[opcode], payload, session)
            encoded = base64.b64encode(payload).decode("ascii")
            # TSPS sends the fade as an open_sub postScript. Revision 243 sends
            # the same operation as two consecutive native packets.
            if (after_fade_open and opcode == ServerProt.RUNCLIENTSCRIPT[0]
                    and int.from_bytes(payload[-4:], "big") == client_scripts.fade_overlay):
                server_packets[-1]["postScripts"] = [encoded]
            else:
                server_packets.append({"type": _UI_PACKET_TYPES[opcode], "bytes": encoded})
                if metadata:
                    server_packets[-1].update(metadata)
                if opcode == ServerProt.IF_OPENTOP[0]:
                    root_packet = server_packets[-1]
                    root_payload = payload
        elif world == 0 and opcode in (ServerProt.REBUILD_NORMAL_V3[0], ServerProt.REBUILD_REGION_V2[0]):
            instanced = opcode == ServerProt.REBUILD_REGION_V2[0]
            base = npc_build_base(payload, instanced=instanced)
            server_packets.append({
                "type": "rebuild_region" if instanced else "rebuild_normal",
                "bytes": base64.b64encode(payload).decode("ascii"),
            })
        elif opcode == ServerProt.PLAYER_INFO_V2[0]:
            player_info_tick += 1
            chat_updates = None if session is None else session.player_info_state.browser_chat_updates
            if chat_updates is not None:
                messages = chat_updates.pop(player_info_tick, None)
                if messages:
                    server_packets.append({"type": "player_public_chat", "messages": messages})
        elif opcode == ServerProt.WORLDENTITY_INFO_V7[0]:
            current = tracked_world_views(payload, views)
            for removed in views.keys() - current.keys():
                origins.pop(removed, None)
                deck_bases.pop(removed, None)
            views = current
            world_entity_infos.append({
                "type": "world_entity_info",
                "bytes": base64.b64encode(payload).decode("ascii"),
                "buildBase": base,
            })
        elif world and opcode == ServerProt.REBUILD_WORLDENTITY_V2[0]:
            config_id, size_x, size_z = views[world]
            deck_bases[world] = struct.unpack_from(">HH", payload)
            world_entity_rebuilds.append({
                "type": "rebuild_worldentity",
                "configId": config_id,
                "sizeX": size_x,
                "sizeZ": size_z,
                "bytes": base64.b64encode(payload).decode("ascii"),
                "worldViewId": world,
            })
        elif opcode == ServerProt.SET_NPC_UPDATE_ORIGIN[0]:
            origins[world] = tuple(payload)
        elif opcode == ServerProt.PROJANIM_SPECIFIC_V5[0]:
            server_packets.append({
                "type": "projectile",
                "bytes": base64.b64encode(payload).decode("ascii"),
                **({"worldViewId": world} if world else {}),
            })
        elif opcode in _EFFECT_PACKET_TYPES:
            packet_type = _EFFECT_PACKET_TYPES[opcode]
            server_packets.append({
                "type": packet_type,
                "bytes": base64.b64encode(payload).decode("ascii"),
                **({"worldViewId": world} if world else {}),
            })
        elif opcode in (ServerProt.NPC_INFO_SMALL_V6[0], ServerProt.NPC_INFO_LARGE_V6[0]):
            x, z = origins.get(world, (0, 0))
            replaced = None
            if world == 0:
                x, z = base[0] + x, base[1] + z
                updates = getattr(getattr(session, "npc_info_state", None), "browser_replacements", None)
                if updates:
                    replaced = updates.pop(player_info_tick, None)
            server_packets.append({
                **({"replacedSlots": replaced} if replaced else {}),
                "bytes": base64.b64encode(payload).decode("ascii"),
                "large": opcode == ServerProt.NPC_INFO_LARGE_V6[0],
                "localTileX": x, "localTileY": z, "level": level,
                **({"worldViewId": world} if world else {}),
            })
        if opcode == ServerProt.SERVER_TICK_END[0]:
            tick += 1
            data = {"tick": tick}
            if base is not None:
                data["buildBase"] = None if getattr(session, "worldentity_ride", None) is not None else base
            if tick == 1 and session is not None:
                if catalog := send_settings_catalog():
                    server_packets.insert(0, catalog)
            if world_entity_rebuilds or world_entity_infos or world_entity_scenery or server_packets:
                # TSPS sends the deck, its placement, then its locs before actor sync.
                data["serverPackets"] = (
                    world_entity_rebuilds + world_entity_infos + world_entity_scenery + server_packets
                )
                world_entity_rebuilds = []
                world_entity_infos = []
                world_entity_scenery = []
                server_packets = []
            if session is not None:
                if selectors is not None:
                    current_vars = scenery_vars(session.varps, selectors)
                    if current_vars != previous_vars:
                        data["sceneryVars"] = previous_vars = current_vars
                now = monotonic()
                # This observer's own lists can change while a line is visible.
                social = getattr(session, "_social", None)
                current = (tuple(social.friends), tuple(social.ignores)) if social else ((), ())
                if current != contacts:
                    contacts = current
                    data["chatContacts"] = {"friends": current[0], "ignores": current[1]}
                data["position"] = browser_player_position(session, now, game)
                players = []
                for index in sorted(session.player_info_state._high_res_set - {session.player_index}):
                    other = game._players.get(index)
                    if other is None or not other.logged_in or not other.fully_ready or not same_area(session, other):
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
            return opcode == ServerProt.LOGOUT[0]


async def authenticate(ws, upstream_port, modulus, *, interactive):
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
    display = LoginDisplay.PREVIEW
    if interactive:
        display = LoginDisplay.MOBILE if message.get("mobile") is True else LoginDisplay.WEB
    native = await NativeClientR243.connect(
        "127.0.0.1", upstream_port, modulus, username, password, display=display)
    return native, username, message.get("hasNpcArchive") is True


def visible_browser_npc(session, game, index):
    if type(index) is not int or not 0 < index < 65535 or index not in session.npc_info_state.high_res:
        return None
    npc = game.npc_world.get(index)
    return npc if npc is not None and same_area(session, npc) and session.npc_info_state.tracks(npc) else None


def visible_browser_obj(session, game, uid, *, for_action=False):
    if type(uid) is not int:
        return None
    registry = game.ground_objs
    item = registry._by_uid.get(uid)
    if item is None:
        return None
    visible, world = ground_item_view(registry, item, session)
    ride = getattr(session, "worldentity_ride", None)
    if not visible:
        return None
    if for_action and ((ride[0] if ride else None) != world or ground_target(registry, item, session) is not item):
        return None
    return item


def visible_browser_player(session, game, index):
    if type(index) is not int or index == session.player_index or index not in session.player_info_state._high_res_set:
        return None
    target = game._players.get(index)
    return target if target is not None and target.logged_in and target.fully_ready and same_area(session, target) else None


async def relay_input(ws, native, session, game, widget_actions=None):
    async for raw in ws:
        if session is None or not isinstance(raw, str):
            continue
        try:
            message = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(message, dict):
            continue
        if welcome_screen.awaiting_play(session):
            if message.get("type") == "widget_action":
                uid, op = message.get("uid"), message.get("op")
                if (type(uid) is int and type(op) is int and op == 1
                        and message.get("slot", -1) == -1 and message.get("itemId", -1) == -1
                        and "subOpId" not in message and uid >> 16 == welcome_screen.ROOT
                        and (uid & 0xffff) in welcome_screen.BUTTONS):
                    await native.if_buttonx(uid, op)
            continue
        if message.get("type") == "if_script_trigger":
            uid, slot, crc = message.get("uid"), message.get("slot"), message.get("crc")
            args = message.get("args")
            if (widget_actions is not None and type(uid) is int and type(slot) is int
                    and type(crc) is int and 0 <= crc < 1 << 32 and message.get("itemId") == -1
                    and isinstance(args, list) and 1 <= len(args) <= 2
                    and all(type(value) is int and -(1 << 31) <= value < 1 << 31 for value in args)
                    and widget_actions.allows_trigger(uid, slot, game.bus)):
                await native.if_script_trigger(uid, slot, crc, args)
            continue
        if message.get("type") == "world_map_click":
            coordinate = message.get("coordinate")
            if (native.staff_mod_level == 2 and worldmap.is_open(session)
                    and type(coordinate) is int and 0 <= coordinate <= 0x3FFFFFFF):
                await native.clickworldmap(coordinate)
            continue
        if message.get("type") == "logout":
            comp = components.logout_logout
            if session.ui.contains_overlay(comp[0]):
                await native.if_buttonx((comp[0] << 16) | comp[1], 1)
            continue
        if message.get("type") == "close_modal":
            await native.close_modal()
            continue
        if message.get("type") == "chat_filter":
            modes = [message.get(key) for key in ("publicMode", "privateMode", "tradeMode")]
            if all(type(mode) is int and 0 <= mode <= limit for mode, limit in zip(modes, (4, 2, 2))):
                await native.set_chat_filter_settings(*modes)
            continue
        if message.get("type") == "chat":
            payload = message.get("payload")
            if not isinstance(payload, dict) or payload.get("messageType") != "public":
                continue
            text, chat_type, colour, effect = (payload.get(key) for key in ("text", "chatType", "colorId", "effectId"))
            pattern = payload.get("pattern", [])
            if (not isinstance(text, str) or not text.strip() or len(text) > 80
                    or not all(32 <= ord(char) <= 126 or 160 <= ord(char) <= 255 for char in text)
                    or not all(type(value) is int for value in (chat_type, colour, effect))
                    or chat_type != 0 or not 0 <= colour <= 20 or not 0 <= effect <= 5
                    or not isinstance(pattern, list) or len(pattern) != max(0, colour - 12)
                    or not all(type(value) is int and 0 <= value <= 35 for value in pattern)):
                continue
            # TSPS routes the :: prefix to the command dispatcher before public chat.
            if text.startswith("::"):
                command = text[2:].strip()
                if command:
                    await native.client_cheat(command)
                continue
            codec = getattr(session.player_info_state, "huffman", None)
            if codec is None:
                continue
            try:
                encoded = codec.encode(text)
            except ValueError:
                continue
            if 3 + len(pattern) + len(encoded) <= 255:
                await native.message_public(chat_type, colour, effect, pattern, encoded)
            continue
        if message.get("type") == "widget_drag":
            args = [message.get(key) for key in ("sourceWidgetId", "sourceSlot", "sourceItemId",
                                                 "targetWidgetId", "targetSlot", "targetItemId")]
            if (widget_actions is not None and all(type(n) is int for n in args)
                    and widget_actions.accept_request(message, session)
                    and widget_actions.allows_drag(session, game.bus, *args)):
                uid, source, item, target_uid, target, other = args
                await native.if_buttond(uid, source, target, item, other, target_uid=target_uid)
            continue
        if message.get("type") == "inventory_move":
            backpack = interfaces.inventory << 16
            uid = message.get("uid", backpack)
            source, target = message.get("from"), message.get("to")
            source_item, target_item = message.get("sourceItem"), message.get("targetItem")
            if (all(type(value) is int for value in (uid, source, target, source_item, target_item))
                    and 0 <= source < 28 and 0 <= target < 28 and source != target
                    and 0 <= source_item < 65535 and -1 <= target_item < 65535):
                if uid == backpack:
                    if not session.ui.contains_overlay(interfaces.inventory):
                        continue
                elif widget_actions is None or not widget_actions.allows_equipment_move(uid, source, target):
                    continue
                await native.if_buttond(uid, source, target, source_item, target_item)
            continue
        if message.get("type") == "inventory_use_on":
            payload = message.get("payload")
            target = payload.get("target") if isinstance(payload, dict) else None
            if not isinstance(target, dict) or not session.ui.contains_overlay(149):
                continue
            source, source_item = payload.get("slot"), payload.get("itemId")
            if (type(source) is not int or type(source_item) is not int
                    or not 0 <= source < 28 or not 0 <= source_item < 65535):
                continue
            if target.get("kind") == "inv":
                dest, dest_item = target.get("slot"), target.get("itemId")
                if (type(dest) is int and type(dest_item) is int
                        and 0 <= dest < 28 and dest != source and 0 <= dest_item < 65535):
                    await native.if_buttont(149 << 16, source, dest, source_item, dest_item)
            elif target.get("kind") == "npc":
                index = target.get("index")
                backpack = session.invs.get(INV_INVENTORY)
                item = backpack[source] if backpack is not None and source < len(backpack) else None
                if visible_browser_npc(session, game, index) is not None and item and item[0] == source_item:
                    await native.opnpct(149 << 16, source, source_item, index, ctrl=target.get("ctrl") is True)
            elif target.get("kind") in ("obj", "player"):
                backpack = session.invs.get(INV_INVENTORY)
                item = backpack[source] if backpack is not None and source < len(backpack) else None
                if not item or item[0] != source_item:
                    continue
                ctrl = target.get("ctrl") is True
                if target["kind"] == "obj":
                    ground = visible_browser_obj(session, game, target.get("uid"), for_action=True)
                    if ground is not None:
                        await native.opobjt(149 << 16, source, source_item, ground.obj_id, ground.x, ground.z, ctrl=ctrl)
                elif visible_browser_player(session, game, target.get("index")) is not None:
                    await native.opplayert(149 << 16, source, source_item, target["index"], ctrl=ctrl)
            elif target.get("kind") == "loc":
                tile = target.get("tile")
                if not isinstance(tile, dict):
                    continue
                loc_id, x, z = target.get("id"), tile.get("x"), tile.get("y")
                if (all(type(value) is int for value in (loc_id, x, z))
                        and 0 <= loc_id < 0xFFFFFF and 0 <= x < 16384 and 0 <= z < 16384):
                    await native.oploct(149 << 16, source, source_item, loc_id, x, z,
                                           ctrl=target.get("ctrl") is True)
            continue
        if message.get("type") == "resume_countdialog":
            amount = message.get("amount")
            if (type(amount) is int and -(1 << 31) <= amount < 1 << 31
                    and widget_actions is not None and widget_actions.accept_count(message, session)):
                await native.resume_countdialog(amount)
            continue
        if message.get("type") == "resume_namedialog":
            name = message.get("name")
            if isinstance(name, str) and len(name) <= 20 and "\0" not in name:
                await native.resume_namedialog(name)
            continue
        if message.get("type") == "resume_pause_button":
            uid, slot = message.get("uid"), message.get("slot")
            if (widget_actions is not None and type(uid) is int and type(slot) is int
                    and widget_actions.allows_resume(uid, slot, game.bus, session)):
                await native.resume_pause_button(uid, slot)
            continue
        if message.get("type") == "widget_action":
            uid, op = message.get("uid"), message.get("op")
            slot = message.get("slot", -1)
            if type(uid) is not int or type(op) is not int or type(slot) is not int:
                continue
            sub_op_id = message.get("subOpId", 0)
            if type(sub_op_id) is not int or not 0 <= sub_op_id <= 20:
                continue
            if uid >> 16 in (interfaces.bankmain, interfaces.bankside):
                item = message.get("itemId", -1)
                if (widget_actions is not None and not sub_op_id and type(item) is int
                        and widget_actions.accept_request(message, session)
                        and widget_actions.allows_bank_action(uid, op, slot, item, game.bus, session)):
                    await native.if_buttonx(uid, op, slot, item)
                continue
            if (widget_actions is not None and sub_op_id == 0
                    and widget_actions.allows_action(uid, op, slot, game.bus, session)):
                item_id = message.get("itemId", -1)
                if type(item_id) is int and -1 <= item_id < 65535:
                    await native.if_buttonx(uid, op, slot, item_id)
                continue
            group = uid >> 16
            if group in (interfaces.wornitems, interfaces.equipment):
                if group == interfaces.equipment:
                    if widget_actions is None or not widget_actions.pair_open(interfaces.equipment, interfaces.equipment_side):
                        continue
                    slots = game.combat_system.equipment_slot_comps
                else:
                    if not session.ui.contains_overlay(group):
                        continue
                    slots = game.combat_system.worn_slot_comps
                item_id = message.get("itemId", -1)
                if (slot != -1 or type(item_id) is not int or not -1 <= item_id < 65535
                        or not game.bus.contains("if_subop" if sub_op_id else "if_buttonx", uid)):
                    continue
                component = (group, uid & 0xffff)
                wearpos = next((pos for pos, comp in slots.items()
                                if comp == component), None)
                item = session.worn[wearpos] if wearpos is not None else None
                if item is None or item_id not in (-1, item[0]):
                    continue
                if sub_op_id:
                    if 2 <= op <= 9 and game.bus.contains(f"worn_subop{op}", item[0]):
                        await native.if_subop(uid, op, slot, item[0], sub_op_id)
                elif op in (1, 10) or (2 <= op <= 9 and game.bus.contains(f"worn_op{op}", item[0])):
                    await native.if_buttonx(uid, op, slot, item[0])
                continue
            if uid == (149 << 16) and op in (2, 3, 4, 6, 7, 10) and session.ui.contains_overlay(149):
                item_id = message.get("itemId")
                # Native input validates the item in packet order, including after a queued swap.
                if type(item_id) is int and 0 <= item_id < 65535 and 0 <= slot < 28:
                    if sub_op_id == 0:
                        await native.if_buttonx(uid, op, slot, item_id)
                    elif op != 10:
                        await native.if_subop(uid, op, slot, item_id, sub_op_id)
                continue
            if op != 1 or sub_op_id:
                continue
            if (slot == -1
                    and uid in ((593 << 16) | child for child in (6, 10, 14, 18, 23, 28, 32, 41, 57, 67))
                    and session.ui.contains_overlay(593)):
                await native.if_buttonx(uid, op)
            elif uid == ((201 << 16) | 1) and 0 <= slot <= 58 and session.ui.contains_overlay(201):
                await native.if_buttonx(uid, op, slot)
            continue
        if message.get("type") == "loc_interact":
            loc_id, op, x, z = (message.get(field) for field in ("id", "op", "x", "z"))
            if (all(type(value) is int for value in (loc_id, op, x, z))
                    and 0 <= loc_id < 0xFFFFFF and 1 <= op <= 5
                    and 0 <= x < 16384 and 0 <= z < 16384):
                await native.oploc(op, loc_id, x, z, ctrl=message.get("ctrl") is True)
        elif message.get("type") == "loc_examine":
            loc_id = message.get("id")
            if type(loc_id) is int and 0 <= loc_id < 0xFFFFFF:
                await native.examine_loc(loc_id)
        elif message.get("type") == "npc_interact":
            index, op = message.get("index"), message.get("op")
            if type(op) is int and 1 <= op <= 5 and visible_browser_npc(session, game, index) is not None:
                await native.opnpc(op, index, ctrl=message.get("ctrl") is True)
        elif message.get("type") == "npc_examine":
            npc = visible_browser_npc(session, game, message.get("index"))
            if npc is not None:
                npc_type = resolve_npc_type(npc.type_id, game.npc_world.npc_types, session.varps)
                if npc_type is not None:
                    await native.examine_npc(npc_type.id)
        elif message.get("type") == "obj_interact":
            item = visible_browser_obj(session, game, message.get("uid"), for_action=True)
            op = message.get("op")
            if (item is not None and type(op) is int and 1 <= op <= 5
                    and item.op_flags & (1 << (op - 1))):
                await native.opobj(op, item.obj_id, item.x, item.z, ctrl=message.get("ctrl") is True)
        elif message.get("type") == "obj_examine":
            item = visible_browser_obj(session, game, message.get("uid"))
            if item is not None:
                await native.examine_obj(item.obj_id, item.x, item.z)
        elif message.get("type") == "player_interact":
            index, op = message.get("index"), message.get("op")
            if type(op) is int and 1 <= op <= 8 and visible_browser_player(session, game, index) is not None:
                await native.opplayer(op, index, ctrl=message.get("ctrl") is True)
        elif message.get("type") == "world_entity_option":
            index, op = message.get("index"), message.get("op")
            if type(index) is int and 0 <= index < 65536 and type(op) is int and 1 <= op <= 5:
                await native.opworldentity(op, index)
        elif message.get("type") == "set_heading":
            heading = message.get("heading")
            if type(heading) is int and 0 <= heading < 16:
                await native.set_heading(heading)
        elif message.get("type") == "walk":
            x, z = message.get("x"), message.get("z")
            if type(x) is int and type(z) is int and 0 <= x < 16384 and 0 <= z < 16384:
                ctrl = message.get("ctrl") is True
                click = message.get("minimap")
                if click is None:
                    await native.move_gameclick(x, z, ctrl=ctrl)
                elif isinstance(click, dict):
                    fields = [click.get(k) for k in ("dx", "dy", "yaw", "fineX", "fineY")]
                    limits = ((-128, 127), (-128, 127), (0, 2047), (0, 65535), (0, 65535))
                    if all(type(v) is int and lo <= v <= hi for v, (lo, hi) in zip(fields, limits)):
                        keys = 2 if ctrl and click.get("shift") is True else int(ctrl)
                        await native.move_minimapclick(x, z, keys, *fields)
        elif message.get("type") == "take" and type(message.get("uid")) is int:
            item = visible_browser_obj(session, game, message["uid"], for_action=True)
            if item is None:
                await send(ws, "item_notice", message="That item is no longer available.")
                continue
            definition = game.entity_defs.objs.get(item.obj_id)
            if definition and (definition.ops.get(3) or "Take").casefold() != "take":
                continue
            await native.opobj(3, item.obj_id, item.x, item.z)


async def handle_browser(ws, upstream_port, modulus, game=None, selectors=None):
    session = None
    native = None
    tasks = set()
    try:
        await send(ws, "welcome", protocol=1, revision=CURRENT_REVISION)
        try:
            native, username, has_npc_archive = await authenticate(
                ws, upstream_port, modulus, interactive=game is not None)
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
            session = None
            await send(ws, "login_error", message="Could not bind the browser to the game session.")
            return
        if session is not None:
            # The rebuild can arrive before the server has restored the save.
            if session.login_ready is None:
                await send(ws, "login_error", message="Missing browser login state.")
                return
            try:
                await asyncio.wait_for(session.login_ready.wait(), 10)
            except TimeoutError:
                await send(ws, "login_error", message="Game login timed out.")
                return
            if not session.logged_in:
                await send(ws, "login_error", message="The game session closed during login.")
                return
            session.browser_client = True
            session.player_info_state.browser_chat_updates = {}
            session.npc_info_state.browser_replacements = {}
        initial_vars = scenery_vars(session.varps, selectors) if session is not None and selectors is not None else None
        position = (browser_player_position(session, monotonic(), game) if session is not None
                    else {"x": x, "z": z, "level": level})
        await send(ws, "login_ok", username=username, position=position, optionChatVarp=varps.option_chat,
                   buildBase=getattr(native, "npc_build_base", None),
                   walking=session is not None, sceneryVars=initial_vars,
                   welcomeScreen=welcome_screen.awaiting_play(session))
        from net.browser_widget_actions import BrowserWidgetActions
        widget_actions = BrowserWidgetActions()
        tick_relay = asyncio.create_task(relay_ticks(
            ws, native, session, game, selectors, initial_vars, has_npc_archive=has_npc_archive,
            widget_actions=widget_actions))
        tasks = {tick_relay,
                 asyncio.create_task(relay_input(ws, native, session, game, widget_actions))}
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            if task.result() and task is tick_relay:
                await send(ws, "logout_response", payload={"success": True})
    except (ConnectionClosed, EOFError, OSError):
        logger.debug("Browser session ended")
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if session is not None and getattr(session, "browser_client", False):
            session.browser_client = False
            session.player_info_state.browser_chat_updates = None
            session.npc_info_state.browser_replacements = None
        if native is not None:
            await asyncio.gather(native.close(), return_exceptions=True)



class CacheScenes:
    """Read browser cache assets off the game loop, coalescing duplicate requests."""

    def __init__(self, cache_dir, *, workers=2, map_loader=None, cache_only=False):
        from api.cache.cache_store import ArchiveIndex, CacheStore
        from web.cache_transport import CACHE_ID, REVISION, SCHEMA, validate_cache

        self.cache_dir = Path(cache_dir)
        self.open_cache = CacheStore
        cache = self.open_cache(self.cache_dir)
        try:
            validate_cache(cache)
            if cache_only:
                self.scenery_selectors = None
            elif map_loader is None:
                # Standalone compatibility/profiling servers have no game map loader.
                from engine.map.map_loader import load_loc_types
                varbits, varps = set(), set()
                load_loc_types(cache, (varbits, varps))
                self.scenery_selectors = sorted(varbits), sorted(varps)
            else:
                self.scenery_selectors = map_loader.scenery_selectors
            indices = {i: ArchiveIndex.parse(cache, i).group_file_ids for i in (0, 1, 2, 3, 4, 5, 7, 9, 12, 13, 14, 15, 17, 18, 19, 20, 22)}
            indices[2] = {g: indices[2][g] for g in (1, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 19, 32, 33, 34, 35, 38, 39, 72)}
            music = ArchiveIndex.parse(cache, 6)
            indices[6] = music.group_file_ids
            sprites = ArchiveIndex.parse(cache, 8)
            self.sprite_names = sprites.name_to_group
            indices[8] = sprites.group_file_ids
            binary = ArchiveIndex.parse(cache, 10)
            self.binary_names = binary.name_to_group
            indices[10] = binary.group_file_ids
        finally:
            cache.close()
        self.cache_indices = indices
        self.cache_metadata = dict(schema=SCHEMA, revision=REVISION, cache=CACHE_ID, source="cache")
        self.build_slots = asyncio.Semaphore(workers)
        self.inflight = {}
        from web.cache_transport import encode
        self.browser_indices = dict(indices=self.cache_indices, binaryNames=self.binary_names, spriteNames=self.sprite_names,
                                    musicNames=music.name_to_group)
        self.live_index_data = lru_cache(maxsize=1)(lambda: encode(dict(self.cache_metadata, **self.browser_indices)))
        self.cache_group = lru_cache(maxsize=128)(self._cache_group)
        self.executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="web-assets")

    def _cache_group(self, index, group):
        if group not in self.cache_indices[index]:
            return None
        cache = self.open_cache(self.cache_dir)
        try:
            raw = cache.read_group(index, group)
        finally:
            cache.close()
        if not raw:
            raise ValueError("Missing indexed cache group")
        return raw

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

    async def respond_cache_file(self, connection, request, filename):
        from web.cache_transport import InvalidDat2Range, read_cache_file

        try:
            body, etag, content_range = await self.get(
                read_cache_file, self.cache_dir, filename, tuple(request.headers.get_all("Range")),
            )
        except InvalidDat2Range as error:
            response = connection.respond(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, "Unsupported DAT2 range.\n")
            response.headers["Accept-Ranges"] = "bytes"
            response.headers["Content-Range"] = f"bytes */{error.size}"
            return response
        except FileNotFoundError:
            return connection.respond(HTTPStatus.NOT_FOUND, "Cache file not found.\n")
        except OSError:
            logger.exception("Could not read cache file %s", filename)
            return connection.respond(HTTPStatus.INTERNAL_SERVER_ERROR, "Cache file could not be read.\n")

        status = HTTPStatus.OK
        headers = Headers({
            "Content-Type": "application/octet-stream",
            "Content-Length": str(len(body)),
            "Cache-Control": "no-store",
            "ETag": etag,
            "X-Content-Type-Options": "nosniff",
        })
        if content_range is not None:
            status = HTTPStatus.PARTIAL_CONTENT
            headers["Accept-Ranges"] = "bytes"
            headers["Content-Range"] = content_range
        return Response(status, status.phrase, headers, body)

    async def respond(self, connection, request):
        url = urlsplit(request.path)
        path = url.path
        cache_id = self.cache_metadata["cache"]
        file_match = re.fullmatch(rf"/scene/cache/{cache_id}/(main_file_cache\.(?:dat2|idx[0-9]{{1,3}}))", path)
        if file_match:
            return await self.respond_cache_file(connection, request, file_match[1])
        group_match = re.fullmatch(rf"/scene/cache/{cache_id}/([0-9]{{1,2}})/([0-9]{{1,10}})\.dat2", path)
        if group_match and int(group_match[1]) in self.cache_indices:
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
        if path != "/scene/manifest.json":
            return connection.respond(HTTPStatus.NOT_FOUND, "Asset not found.\n")

        accepts_gzip = any(value.strip() == "gzip"
                           for value in request.headers.get("Accept-Encoding", "").split(","))
        try:
            encoded = await self.get(self.live_index_data)
            body = encoded if accepts_gzip else await self.get(gzip.decompress, encoded)
        except (OSError, EOFError, ValueError, IndexError, KeyError, struct.error, zlib.error):
            logger.exception("Could not prepare scene asset %s", path)
            return connection.respond(HTTPStatus.INTERNAL_SERVER_ERROR, "Asset could not be prepared.\n")
        headers = Headers({
            "Content-Type": "application/json; charset=utf-8",
            "Content-Length": str(len(body)),
            "Vary": "Accept-Encoding",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        })
        if accepts_gzip:
            headers["Content-Encoding"] = "gzip"
        return Response(HTTPStatus.OK, HTTPStatus.OK.phrase, headers, body)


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
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; img-src 'self' blob: data:; object-src 'none'; "
        "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    )
    return response


@asynccontextmanager
async def serve_browser(port, upstream_port, modulus, scene_dir=None, game=None, *,
                        cache_dir=None, asset_workers=2, cache_only=False, probe=None):
    cache_scenes = None
    if cache_dir:
        cache_scenes = await asyncio.to_thread(
            CacheScenes, cache_dir,
            workers=asset_workers, map_loader=getattr(game, "map_loader", None), cache_only=cache_only,
        )
    async def handler(ws):
        if probe and ws.request.path == probe.path:
            return await probe.collect(ws)
        with world_scope(game):
            await handle_browser(ws, upstream_port, modulus, game,
                                 cache_scenes.scenery_selectors if cache_scenes else None)

    async def process_request(connection, request):
        try:
            path = urlsplit(request.path).path
        except ValueError:
            return handle_http(connection, request, scene_dir)
        if probe and request.path == probe.path:
            return probe.handshake(connection, request, origins)
        if probe and request.path == probe.path + "/probe.mjs":
            return probe.module(connection)
        if cache_scenes and path.startswith("/scene/"):
            cache_asset = path.startswith("/scene/cache/")
            if scene_dir is None or cache_asset:
                return await cache_scenes.respond(connection, request)
        response = handle_http(connection, request, scene_dir, cache_scenes)
        if probe and response is not None:
            probe.instrument(path, response)
        return response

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
    parser.add_argument("--scene-dir", type=Path, default=PROJECT_ROOT / "web-assets", help="Directory written by web.export_scene")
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
