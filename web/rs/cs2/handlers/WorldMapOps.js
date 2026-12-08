import { packWorldMapCoord, unpackWorldMapCoord } from "../../map/WorldMapArea.js";
import { Opcodes } from "../Opcodes.js";
export function registerWorldMapOps(handlers) {
    handlers.set(Opcodes.WORLDMAP_INIT, (ctx)=>{
        const plane = ctx.context.getPlayerPlane?.() ?? 0;
        const x = ctx.context.getPlayerLocalX?.() ?? 0;
        const y = ctx.context.getPlayerLocalY?.() ?? 0;
        ctx.context.worldMapState?.setCurrentMapAreaAndPosition(plane, x, y);
    });
    handlers.set(Opcodes.WORLDMAP_GETMAPNAME, (ctx)=>{
        const mapAreaId = ctx.popInt();
        ctx.pushString(ctx.context.worldMapState?.getMapArea(mapAreaId)?.externalName ?? "");
    });
    handlers.set(Opcodes.WORLDMAP_SETMAP, (ctx)=>{
        const mapAreaId = ctx.popInt();
        ctx.context.worldMapState?.setCurrentMapAreaId(mapAreaId);
    });
    handlers.set(Opcodes.WORLDMAP_GETZOOM, (ctx)=>{
        ctx.pushInt(ctx.context.worldMapState?.zoomPercentage ?? 100);
    });
    handlers.set(Opcodes.WORLDMAP_SETZOOM, (ctx)=>{
        const zoom = ctx.popInt();
        ctx.context.worldMapState?.setZoomPercentage(zoom);
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_ISLOADED, (ctx)=>{
        ctx.pushInt(ctx.context.worldMapState?.isLoaded() ? 1 : 0);
    });
    handlers.set(Opcodes.WORLDMAP_JUMPTODISPLAYCOORD, (ctx)=>{
        const coord = unpackWorldMapCoord(ctx.popInt());
        ctx.context.worldMapState?.setWorldMapPositionTarget(coord.x, coord.y);
    });
    handlers.set(Opcodes.WORLDMAP_JUMPTODISPLAYCOORD_INSTANT, (ctx)=>{
        const coord = unpackWorldMapCoord(ctx.popInt());
        ctx.context.worldMapState?.setWorldMapPositionTargetInstant(coord.x, coord.y);
    });
    handlers.set(Opcodes.WORLDMAP_JUMPTOSOURCECOORD, (ctx)=>{
        const coord = unpackWorldMapCoord(ctx.popInt());
        ctx.context.worldMapState?.jumpToSourceCoord(coord.plane, coord.x, coord.y);
    });
    handlers.set(Opcodes.WORLDMAP_JUMPTOSOURCECOORD_INSTANT, (ctx)=>{
        const coord = unpackWorldMapCoord(ctx.popInt());
        ctx.context.worldMapState?.jumpToSourceCoordInstant(coord.plane, coord.x, coord.y);
    });
    handlers.set(Opcodes.WORLDMAP_GETDISPLAYPOSITION, (ctx)=>{
        ctx.pushInt(ctx.context.worldMapState?.displayX ?? -1);
        ctx.pushInt(ctx.context.worldMapState?.displayY ?? -1);
    });
    handlers.set(Opcodes.WORLDMAP_GETCONFIGORIGIN, (ctx)=>{
        const mapAreaId = ctx.popInt();
        ctx.pushInt(ctx.context.worldMapState?.getMapArea(mapAreaId)?.getOriginPacked() ?? 0);
    });
    handlers.set(Opcodes.WORLDMAP_GETCONFIGSIZE, (ctx)=>{
        const mapAreaId = ctx.popInt();
        const mapArea = ctx.context.worldMapState?.getMapArea(mapAreaId);
        ctx.pushInt(mapArea?.getWidthTiles() ?? 0);
        ctx.pushInt(mapArea?.getHeightTiles() ?? 0);
    });
    handlers.set(Opcodes.WORLDMAP_GETCONFIGBOUNDS, (ctx)=>{
        const mapAreaId = ctx.popInt();
        const bounds = ctx.context.worldMapState?.getMapArea(mapAreaId)?.getBounds();
        ctx.pushInt(bounds?.minX ?? 0);
        ctx.pushInt(bounds?.minY ?? 0);
        ctx.pushInt(bounds?.maxX ?? 0);
        ctx.pushInt(bounds?.maxY ?? 0);
    });
    handlers.set(Opcodes.WORLDMAP_GETCONFIGZOOM, (ctx)=>{
        const mapAreaId = ctx.popInt();
        ctx.pushInt(ctx.context.worldMapState?.getMapArea(mapAreaId)?.zoom ?? -1);
    });
    handlers.set(Opcodes.WORLDMAP_GETDISPLAYCOORD_CURRENT, (ctx)=>{
        const coord = ctx.context.worldMapState?.getDisplayCoord();
        ctx.pushInt(coord?.x ?? -1);
        ctx.pushInt(coord?.y ?? -1);
    });
    handlers.set(Opcodes.WORLDMAP_GETCURRENTMAP, (ctx)=>{
        ctx.pushInt(ctx.context.worldMapState?.getCurrentMapAreaId() ?? -1);
    });
    handlers.set(Opcodes.WORLDMAP_GETDISPLAYCOORD, (ctx)=>{
        const packedCoord = ctx.popInt();
        const displayPosition = ctx.context.worldMapState?.sourceToDisplay(packedCoord);
        ctx.pushInt(displayPosition?.x ?? -1);
        ctx.pushInt(displayPosition?.y ?? -1);
    });
    handlers.set(Opcodes.WORLDMAP_GETSOURCECOORD, (ctx)=>{
        const packedCoord = ctx.popInt();
        const coord = ctx.context.worldMapState?.displayToSource(packedCoord);
        ctx.pushInt(coord ? packWorldMapCoord(coord) : -1);
    });
    handlers.set(Opcodes.WORLDMAP_JUMPTOMAP, (ctx)=>{
        const fallback = unpackWorldMapCoord(ctx.popInt());
        const mapAreaId = ctx.popInt();
        const preferred = {
            plane: ctx.context.getPlayerPlane?.() ?? 0,
            x: ctx.context.getPlayerLocalX?.() ?? 0,
            y: ctx.context.getPlayerLocalY?.() ?? 0
        };
        ctx.context.worldMapState?.jumpToMapArea(mapAreaId, preferred, fallback, false);
    });
    handlers.set(Opcodes.WORLDMAP_JUMPTOMAP_INSTANT, (ctx)=>{
        const fallback = unpackWorldMapCoord(ctx.popInt());
        const mapAreaId = ctx.popInt();
        const preferred = {
            plane: ctx.context.getPlayerPlane?.() ?? 0,
            x: ctx.context.getPlayerLocalX?.() ?? 0,
            y: ctx.context.getPlayerLocalY?.() ?? 0
        };
        ctx.context.worldMapState?.jumpToMapArea(mapAreaId, preferred, fallback, true);
    });
    handlers.set(Opcodes.WORLDMAP_COORDINMAP, (ctx)=>{
        const coord = ctx.popInt();
        const mapAreaId = ctx.popInt();
        ctx.pushInt(ctx.context.worldMapState?.coordInMap(mapAreaId, coord) ? 1 : 0);
    });
    handlers.set(Opcodes.WORLDMAP_GETSIZE, (ctx)=>{
        ctx.pushInt(ctx.context.worldMapState?.displayWidth ?? 0);
        ctx.pushInt(ctx.context.worldMapState?.displayHeight ?? 0);
    });
    handlers.set(Opcodes.WORLDMAP_GETMAP, (ctx)=>{
        const coord = unpackWorldMapCoord(ctx.popInt());
        const mapArea = ctx.context.worldMapState?.mapAreaAtCoord(coord.plane, coord.x, coord.y);
        ctx.pushInt(mapArea?.id ?? -1);
    });
    handlers.set(Opcodes.WORLDMAP_SETMAXFLASHCOUNT, (ctx)=>{
        const count = ctx.popInt();
        ctx.context.worldMapState?.setMaxFlashCount(count);
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_RESETMAXFLASHCOUNT, (ctx)=>{
        ctx.context.worldMapState?.resetMaxFlashCount();
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_SETCYCLESPERFLASH, (ctx)=>{
        const cycles = ctx.popInt();
        ctx.context.worldMapState?.setCyclesPerFlash(cycles);
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_RESETCYCLESPERFLASH, (ctx)=>{
        ctx.context.worldMapState?.resetCyclesPerFlash();
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_GETNEARESTICON, (ctx)=>{
        const sourceCoord = ctx.popInt();
        const elementId = ctx.popInt();
        ctx.pushInt(ctx.context.worldMapState?.getNearestIconCoord(elementId, sourceCoord) ?? -1);
    });
    handlers.set(Opcodes.WORLDMAP_PERPETUALFLASH, (ctx)=>{
        if (ctx.context.worldMapState) ctx.context.worldMapState.perpetualFlash = ctx.popInt() === 1;
        else ctx.intStackSize--;
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_FLASHELEMENT, (ctx)=>{
        const elementId = ctx.popInt();
        ctx.context.worldMapState?.flashElement(elementId);
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_FLASHELEMENTCATEGORY, (ctx)=>{
        const categoryId = ctx.popInt();
        ctx.context.worldMapState?.flashCategory(categoryId);
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_STOPCURRENTFLASHES, (ctx)=>{
        ctx.context.worldMapState?.stopCurrentFlashes();
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_DISABLEELEMENTS, (ctx)=>{
        if (ctx.context.worldMapState) ctx.context.worldMapState.elementsEnabled = ctx.popInt() === 1;
        else ctx.intStackSize--;
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_DISABLEELEMENT, (ctx)=>{
        const enabled = ctx.popInt() === 1;
        const elementId = ctx.popInt();
        ctx.context.worldMapState?.setElementEnabled(elementId, enabled);
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_DISABLEELEMENTCATEGORY, (ctx)=>{
        const enabled = ctx.popInt() === 1;
        const categoryId = ctx.popInt();
        ctx.context.worldMapState?.setCategoryEnabled(categoryId, enabled);
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.WORLDMAP_GETDISABLEELEMENTS, (ctx)=>{
        ctx.pushInt(ctx.context.worldMapState?.elementsEnabled ? 1 : 0);
    });
    handlers.set(Opcodes.WORLDMAP_GETDISABLEELEMENT, (ctx)=>{
        const elementId = ctx.popInt();
        ctx.pushInt(ctx.context.worldMapState?.isElementEnabled(elementId) ? 1 : 0);
    });
    handlers.set(Opcodes.WORLDMAP_GETDISABLEELEMENTCATEGORY, (ctx)=>{
        const categoryId = ctx.popInt();
        ctx.pushInt(ctx.context.worldMapState?.isCategoryEnabled(categoryId) ? 1 : 0);
    });
    handlers.set(Opcodes.WORLDMAP_LISTELEMENT_START, (ctx)=>{
        const icon = ctx.context.worldMapState?.iconStart();
        ctx.pushInt(icon?.element ?? -1);
        ctx.pushInt(icon?.coord ?? -1);
    });
    handlers.set(Opcodes.WORLDMAP_LISTELEMENT_NEXT, (ctx)=>{
        const icon = ctx.context.worldMapState?.iconNext();
        ctx.pushInt(icon?.element ?? -1);
        ctx.pushInt(icon?.coord ?? -1);
    });
    handlers.set(Opcodes.WORLDMAP_ELEMENT, (ctx)=>{
        ctx.pushInt(ctx.context.worldMapState?.currentEvent?.element ?? 0);
    });
    handlers.set(Opcodes.WORLDMAP_ELEMENTCOORD1, (ctx)=>{
        ctx.pushInt(ctx.context.worldMapState?.currentEvent?.coord1 ?? 0);
    });
    handlers.set(Opcodes.WORLDMAP_ELEMENTCOORD, (ctx)=>{
        ctx.pushInt(ctx.context.worldMapState?.currentEvent?.coord2 ?? 0);
    });
}
