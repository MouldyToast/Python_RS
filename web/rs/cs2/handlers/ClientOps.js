import {
    DEVICE_OPTION_INTERFACE_SCALING, OSRS_INTERFACE_SCALING_MAX_PERCENT, OSRS_INTERFACE_SCALING_MIN_MOBILE_PERCENT,
    OSRS_INTERFACE_SCALING_MIN_DESKTOP_PERCENT, getDefaultInterfaceScalingPercent, normalizeOsrsInterfaceScalingPercent,
} from "../../../ui/UiScale.js";
// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { VARBIT_ROOF_REMOVAL } from "../../../common/vars.js";
import { Opcodes } from "../Opcodes.js";
import { isMobileClient, reportedClientType } from "../ClientType.js";

const LOGOUT_OP = 970;
const FIXED_GAMEFRAME_ROOT = 548;
const OSM_SIMULATE_VARBIT = 6352;

function getSafeBounds(ctx) {
    return ctx.safeBounds ?? {minX: 0, minY: 0, maxX: ctx.canvasWidth, maxY: ctx.canvasHeight};
}


export function registerClientOps(handlers) {
    handlers.set(Opcodes.SETKEYINPUTMODE_ALL, ctx => { ctx.cs2Vm.widgetKeyInputMode = 0; });
    handlers.set(Opcodes.SETKEYINPUTMODE_NONE, ctx => { ctx.cs2Vm.widgetKeyInputMode = 1; });
    handlers.set(Opcodes.SETKEYINPUTMODE_COMPONENT, ctx => {
        ctx.cs2Vm.widgetKeyInputMode = 3;
        ctx.cs2Vm.widgetKeyInputTarget = ctx.popInt();
    });
    handlers.set(Opcodes.SETKEYINPUTMODE_INTERFACE, ctx => {
        ctx.cs2Vm.widgetKeyInputMode = 2;
        ctx.cs2Vm.widgetKeyInputTarget = ctx.popInt();
    });
    handlers.set(Opcodes.SETKEYINPUTMODE_ACTIVECOMPONENT, (ctx, intOp) => {
        const widget = intOp === 1 ? ctx.dotWidget : ctx.activeWidget;
        ctx.cs2Vm.widgetKeyInputMode = 3;
        ctx.cs2Vm.widgetKeyInputTarget = widget?.fileId === -1 ? widget.parentUid ?? widget.uid : widget?.uid ?? -1;
    });
    for (const [offset, getObj, getNum, total] of [
        [0, Opcodes.INV_GETOBJ, Opcodes.INV_GETNUM, Opcodes.INV_TOTAL],
        [32768, Opcodes.INVOTHER_GETOBJ, Opcodes.INVOTHER_GETNUM, Opcodes.INVOTHER_TOTAL],
    ]) {
        handlers.set(getObj, ctx => {
            ctx.intStackSize -= 2;
            const id = ctx.intStack[ctx.intStackSize];
            const slot = ctx.intStack[ctx.intStackSize + 1];
            ctx.pushInt(ctx.getInventory?.(id + offset)?.[slot]?.itemId ?? -1);
        });
        handlers.set(getNum, ctx => {
            ctx.intStackSize -= 2;
            const id = ctx.intStack[ctx.intStackSize];
            const slot = ctx.intStack[ctx.intStackSize + 1];
            ctx.pushInt(ctx.getInventory?.(id + offset)?.[slot]?.count ?? 0);
        });
        handlers.set(total, ctx => {
            ctx.intStackSize -= 2;
            const id = ctx.intStack[ctx.intStackSize];
            const itemId = ctx.intStack[ctx.intStackSize + 1];
            let count = 0;
            for (const item of ctx.getInventory?.(id + offset) ?? []) {
                if (item?.itemId === itemId) count += item.count;
            }
            ctx.pushInt(count);
        });
    }
    handlers.set(Opcodes.INV_SIZE, ctx => {
        const id = ctx.popInt();
        ctx.pushInt(ctx.getInventorySize?.(id) ?? ctx.invTypeLoader?.load(id)?.size ?? 0);
    });
    handlers.set(Opcodes.KEYHELD, ctx => {
        const key = ctx.popInt();
        ctx.pushInt(ctx.isKeyHeld?.(key) ? 1 : 0);
    });
    handlers.set(Opcodes.GETREMOVEROOFS, ctx => ctx.pushInt(ctx.getRoofsHidden?.() ? 1 : 0));
    handlers.set(Opcodes.SETREMOVEROOFS, ctx => {
        const hidden = ctx.popInt() === 1;
        ctx.setRoofsHidden?.(hidden);
        ctx.varManager?.setVarbit(VARBIT_ROOF_REMOVAL, Number(hidden));
    });
    handlers.set(Opcodes.SETSHIFTCLICKDROP, ctx => {
        const enabled = ctx.popInt() === 1;
        ctx.setShiftClickDrop?.(enabled);
    });
    handlers.set(Opcodes.SETSIMULATEDSHIFTACTIVE, ctx => {
        ctx.simulatedShiftActive = ctx.popInt() === 1;
    });
    handlers.set(Opcodes.GETTAPTODROP, ctx => ctx.pushInt(ctx.simulatedShiftActive ? 1 : 0));
    handlers.set(Opcodes.STAT, ctx => {
        const skillId = ctx.popInt();
        ctx.pushInt(ctx.getStat?.(skillId)?.level ?? 1);
    });
    handlers.set(Opcodes.STAT_BASE, ctx => {
        const skillId = ctx.popInt();
        ctx.pushInt(ctx.getStat?.(skillId)?.baseLevel ?? 1);
    });
    handlers.set(Opcodes.IF_CLOSE, ctx => ctx.deferIfClose());
    handlers.set(Opcodes.RESUME_COUNTDIALOG, ctx => {
        const text = ctx.popString();
        const amount = /^[+-]?[0-9]+$/.test(text) ? Number(text) : 0;
        ctx.sendResumeCountDialog?.(amount >= -2147483648 && amount <= 2147483647 ? amount : 0);
    });
    handlers.set(Opcodes.RESUME_NAMEDIALOG, ctx => ctx.sendResumeNameDialog?.(ctx.popString()));
    handlers.set(Opcodes.LOGOUT, ctx => {
        // WidgetActionRouter sends the originating component after its onOp listener.
        if (ctx.currentScriptId !== LOGOUT_OP) ctx.requestLogout?.();
    });
    handlers.set(Opcodes.STAT_XP, ctx => ctx.pushInt(ctx.getStat?.(ctx.popInt())?.xp ?? 0));
    handlers.set(Opcodes.MAP_WORLD, ctx => ctx.pushInt(301));
    handlers.set(Opcodes.RUNWEIGHT_VISIBLE, ctx => ctx.pushInt(ctx.getWeight?.() ?? 0));
    handlers.set(Opcodes.RUNENERGY_VISIBLE, ctx => ctx.pushInt(Math.floor((ctx.getRunEnergy?.() ?? 10000) / 100)));
    handlers.set(Opcodes.VIEWPORT_GETEFFECTIVESIZE, ctx => {
        const widget = ctx.widgetManager.viewportWidget;
        const v = widget && ctx.cameraViewport.shape(widget.width, widget.height);
        ctx.pushInt(v?.width ?? -1);
        ctx.pushInt(v?.height ?? -1);
    });
    handlers.set(Opcodes.VIEWPORT_CLAMPFOV, ctx => {
        const maxRatio = ctx.popInt(), minRatio = ctx.popInt(), max = ctx.popInt();
        ctx.cameraViewport.setClamp(ctx.popInt(), max, minRatio, maxRatio);
    });
    handlers.set(Opcodes.VIEWPORT_SETFOV, ctx => {
        const high = ctx.popInt();
        ctx.cameraViewport.setFov(ctx.popInt(), high);
    });
    handlers.set(Opcodes.VIEWPORT_GETFOV, ctx => {
        for (const value of ctx.cameraViewport.getFov()) ctx.pushInt(value);
    });
    handlers.set(Opcodes.VIEWPORT_SETZOOM, ctx => {
        const high = ctx.popInt();
        ctx.cameraViewport.setZoom(ctx.popInt(), high);
    });
    handlers.set(Opcodes.VIEWPORT_GETZOOM, ctx => {
        ctx.pushInt(ctx.cameraViewport.zoomLow);
        ctx.pushInt(ctx.cameraViewport.zoomHigh);
    });
    for (const [opcode, key] of [
        [Opcodes.SETSHOWMOUSEOVERTEXT, "showMouseOverText"],
        [Opcodes.SETSHOWMOUSECROSS, "showMouseCross"],
        [Opcodes.SETSHOWLOADINGMESSAGES, "showLoadingMessages"],
        [Opcodes.SETFEEDBACKSHOWPOPUPTEXT, "feedbackShowPopupText"],
        [Opcodes.MOUSECAM, "mouseCam"],
        [Opcodes.RENDERSELF, "renderSelf"],
        [Opcodes.SETFOLLOWEROPSLOWPRIORITY, "followerOpsLowPriority"],
    ]) handlers.set(opcode, ctx => { ctx[key] = ctx.popInt() === 1; });
    handlers.set(Opcodes.SETFEEDBACKSPRITE, ctx => {
        ctx.intStackSize -= 2;
        const ripple = ctx.intStack[ctx.intStackSize + 1];
        ctx.feedbackShowRipple = ripple === 1;
    });
    handlers.set(Opcodes.CAM_FORCEANGLE, ctx => {
        ctx.intStackSize -= 2;
        const pitch = ctx.intStack[ctx.intStackSize];
        const yaw = ctx.intStack[ctx.intStackSize + 1];
        ctx.setCameraAngles?.(pitch, yaw);
    });
    handlers.set(Opcodes.CAM_GETANGLE_XA, ctx => ctx.pushInt(ctx.getCameraAngles?.()?.pitch ?? 128));
    handlers.set(Opcodes.CAM_GETANGLE_YA, ctx => ctx.pushInt(ctx.getCameraAngles?.()?.yaw ?? 0));
    handlers.set(Opcodes.CAM_SETFOLLOWHEIGHT, ctx => {
        ctx.cameraViewport.followHeight = Math.max(0, ctx.popInt());
    });
    handlers.set(Opcodes.CAM_GETFOLLOWHEIGHT, ctx => ctx.pushInt(ctx.cameraViewport.followHeight));
    // The desktop sidebar lives outside the canvas, as in TSPS.
    handlers.set(Opcodes.SIDEBAR_SETWIDTH, ctx => { ctx.intStackSize -= 2; });
    handlers.set(Opcodes.SIDEBAR_CLEARWIDTH, ctx => ctx.popInt());
    // Like TSPS, enhanced client menu slots are separate from the native menu.
    handlers.set(Opcodes.CLIENTOP_NPC_SET, ctx => { ctx.intStackSize -= 2; ctx.popString(); });
    handlers.set(Opcodes.CLIENTOP_NPC_DEL, ctx => ctx.popInt());
    handlers.set(Opcodes.CLIENTOP_PLAYER_DEL, ctx => ctx.popInt());
    handlers.set(Opcodes.CLIENTOP_TILE_SET, ctx => { ctx.intStackSize -= 2; ctx.popString(); });
    handlers.set(Opcodes.CLIENTOP_TILE_DEL, ctx => ctx.popInt());
    // Enhanced highlighting settings can be initialized before the scene has highlight consumers.
    for (const [opcode, kind] of [
        [Opcodes.HIGHLIGHT_NPC_SETUP, "npc"],
        [Opcodes.HIGHLIGHT_NPCTYPE_SETUP, "npcType"],
        [Opcodes.HIGHLIGHT_LOC_SETUP, "loc"],
        [Opcodes.HIGHLIGHT_LOCTYPE_SETUP, "locType"],
        [Opcodes.HIGHLIGHT_OBJ_SETUP, "obj"],
        [Opcodes.HIGHLIGHT_OBJTYPE_SETUP, "objType"],
        [Opcodes.HIGHLIGHT_PLAYER_SETUP, "player"],
    ]) handlers.set(opcode, ctx => {
        ctx.intStackSize -= 5;
        const i = ctx.intStackSize;
        ctx.modelHighlights?.[kind]?.configure(ctx.intStack[i], ctx.intStack[i + 1],
            ctx.intStack[i + 2], ctx.intStack[i + 3], ctx.intStack[i + 4]);
    });
    for (const [kind, on, clear] of [
        ["npcType", Opcodes.HIGHLIGHT_NPCTYPE_ON, Opcodes.HIGHLIGHT_NPCTYPE_CLEAR],
        ["locType", Opcodes.HIGHLIGHT_LOCTYPE_ON, Opcodes.HIGHLIGHT_LOCTYPE_CLEAR],
    ]) {
        handlers.set(on, ctx => {
            ctx.intStackSize -= 2;
            const id = ctx.intStack[ctx.intStackSize];
            const slot = ctx.intStack[ctx.intStackSize + 1];
            ctx.modelHighlights?.[kind]?.set(slot, id, 0, true);
        });
        handlers.set(clear, ctx => {
            const slot = ctx.popInt();
            ctx.modelHighlights?.[kind]?.clear(slot);
        });
    }
    handlers.set(Opcodes.HIGHLIGHT_LOCTYPE_OFF, ctx => {
        ctx.intStackSize -= 2;
        const id = ctx.intStack[ctx.intStackSize];
        const slot = ctx.intStack[ctx.intStackSize + 1];
        ctx.modelHighlights?.locType?.set(slot, id, 0, false);
    });
    handlers.set(Opcodes.HIGHLIGHT_OBJTYPE_ON, ctx => { ctx.intStackSize -= 2; });
    handlers.set(Opcodes.HIGHLIGHT_OBJTYPE_OFF, ctx => { ctx.intStackSize -= 2; });
    handlers.set(Opcodes.HIGHLIGHT_OBJTYPE_GET, ctx => {
        ctx.intStackSize -= 2;
        ctx.pushInt(0);
    });
    handlers.set(Opcodes.HIGHLIGHT_GROUP_SETUP, ctx => { ctx.intStackSize -= 5; });
    handlers.set(Opcodes.HIGHLIGHT_TILE_CLEAR, ctx => {
        const slot = ctx.popInt();
        ctx.clearTileHighlights?.(slot);
    });
    handlers.set(Opcodes.HIGHLIGHT_TILE_SETUP, ctx => {
        ctx.intStackSize -= 5;
        const slot = ctx.intStack[ctx.intStackSize];
        const color = ctx.intStack[ctx.intStackSize + 1];
        const thickness = ctx.intStack[ctx.intStackSize + 2];
        const alphaPercent = ctx.intStack[ctx.intStackSize + 3];
        const flags = ctx.intStack[ctx.intStackSize + 4];
        ctx.configureTileHighlight?.(slot, color >= 0 ? color : undefined, thickness, alphaPercent, flags);
    });
    handlers.set(Opcodes.CLIENT_VERSION, ctx => {
        ctx.pushInt(243);
        ctx.pushInt(0);
    });
    handlers.set(Opcodes.MINIMAP_SETZOOMABLE, ctx => { const enabled = ctx.popInt() === 1; ctx.setMinimapZoomable?.(enabled); });
    handlers.set(Opcodes.MINIMAP_SETICONZOOMLIMIT, ctx => {
        const limit = ctx.popInt();
        ctx.setMinimapIconZoomLimit(limit);
    });
    handlers.set(Opcodes.STRINGVECTOR_CONTAINS, ctx => {
        const alternate = ctx.popInt(), ignoreCase = ctx.popInt();
        const vector = ctx.stringVectors?.get(ctx.popInt()) ?? [];
        const value = ctx.popString() ?? "";
        const found = ignoreCase || alternate
            ? vector.some(entry => entry.toLowerCase() === value.toLowerCase())
            : vector.includes(value);
        ctx.pushInt(found ? 1 : 0);
    });
    handlers.set(Opcodes.STRINGVECTOR_CLEAR, ctx => {
        const vectors = ctx.stringVectors ??= new Map();
        vectors.set(ctx.popInt(), []);
    });
    // TSPS exposes an empty loot history and ignore lists on login.
    for (const opcode of [Opcodes.LOOTTRACKER_SOURCENAMECOUNT, Opcodes.LOOTTRACKER_IGNORELOOTCOUNT,
        Opcodes.LOOTTRACKER_IGNORESOURCECOUNT]) {
        handlers.set(opcode, ctx => ctx.pushInt(0));
    }
    handlers.set(Opcodes.LOOTTRACKER_SOURCEQUERY_NEW, ctx => {
        ctx.intStackSize -= 3;
        ctx.pushInt(0);
    });
    handlers.set(Opcodes.MINIMENU_TOGGLESCROLL, ctx => {
        ctx.minimenuScrollEnabled = !ctx.minimenuScrollEnabled;
    });
    handlers.set(Opcodes.MINIMENU_GETSCROLL, ctx => ctx.pushInt(ctx.minimenuScrollEnabled ? 1 : 0));
    handlers.set(Opcodes.MINIMENU_SETBLOCKMODE, ctx => {
        const mode = ctx.popInt(), block = ctx.popInt();
        if (block >= 0) ctx.setMinimenuBlockMode(block, mode);
    });
    handlers.set(Opcodes.MINIMAP_GETZOOM, ctx => ctx.pushInt(ctx.getMinimapZoom?.() ?? 4));
    handlers.set(Opcodes.MINIMAP_SETZOOM, ctx => { const zoom = ctx.popInt(); ctx.setMinimapZoom?.(zoom); });
    handlers.set(Opcodes.IDLETIMER_GET, ctx => ctx.pushInt(ctx.getIdleTimerRemainingMs?.() ?? 0x7fffffff));
    handlers.set(Opcodes.TRANSLATIONS_SET, ctx => {
        const text = ctx.popString(), key = ctx.popString();
        ctx.widgetManager.textMacros.set(key, text);
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.TRANSLATIONS_CLEAR, ctx => {
        ctx.widgetManager.textMacros.clear();
        ctx.widgetManager.invalidateWidgetRender();
    });
    handlers.set(Opcodes.GAMEOPTION_SET, ctx => {
        ctx.intStackSize -= 2;
        const id = ctx.intStack[ctx.intStackSize];
        const value = ctx.intStack[ctx.intStackSize + 1];
        (ctx.gameOptions ??= new Map()).set(id, value);
        ctx.setGameOption?.(id, value);
    });
    handlers.set(Opcodes.DEVICEOPTION_SET, ctx => {
        ctx.intStackSize -= 2;
        const id = ctx.intStack[ctx.intStackSize];
        const value = ctx.intStack[ctx.intStackSize + 1];
        ctx.setDeviceOption?.(id, value);
    });
    handlers.set(Opcodes.DEVICEOPTION_GET, ctx => {
        const id = ctx.popInt();
        ctx.pushInt(ctx.getDeviceOption?.(id) ?? 0);
    });
    const mobileUiZoom = ctx => isMobileClient(ctx.widgetManager.rootInterface) || ctx.varManager.getVarbit(OSM_SIMULATE_VARBIT) === 1;
    handlers.set(Opcodes.DEVICEOPTION_GETRANGE, ctx => {
        if (ctx.popInt() === DEVICE_OPTION_INTERFACE_SCALING) {
            ctx.pushInt(mobileUiZoom(ctx) ? OSRS_INTERFACE_SCALING_MIN_MOBILE_PERCENT : OSRS_INTERFACE_SCALING_MIN_DESKTOP_PERCENT);
            ctx.pushInt(OSRS_INTERFACE_SCALING_MAX_PERCENT);
        } else {
            ctx.pushInt(0);
            ctx.pushInt(100);
        }
    });
    handlers.set(Opcodes.UIZOOM_SET, ctx => ctx.setDeviceOption?.(DEVICE_OPTION_INTERFACE_SCALING,
        normalizeOsrsInterfaceScalingPercent(ctx.popInt(), mobileUiZoom(ctx))));
    handlers.set(Opcodes.UIZOOM_GET, ctx => {
        const mobile = mobileUiZoom(ctx);
        ctx.pushInt(normalizeOsrsInterfaceScalingPercent(ctx.getDeviceOption?.(DEVICE_OPTION_INTERFACE_SCALING) ??
            getDefaultInterfaceScalingPercent(mobile), mobile));
    });
    handlers.set(Opcodes.UIZOOM_RESET, ctx => ctx.setDeviceOption?.(DEVICE_OPTION_INTERFACE_SCALING,
        getDefaultInterfaceScalingPercent(mobileUiZoom(ctx))));
    handlers.set(Opcodes.UIZOOM_GETDEFAULT, ctx => ctx.pushInt(getDefaultInterfaceScalingPercent(mobileUiZoom(ctx))));
    handlers.set(Opcodes.STAFFMODLEVEL, ctx => ctx.pushInt(0));
    handlers.set(Opcodes.MOBILE_KEYBOARDHIDE, ctx => ctx.hideMobileKeyboard?.());
    handlers.set(Opcodes.MAP_MEMBERS, ctx => ctx.pushInt(ctx.membersWorld === false ? 0 : 1));
    handlers.set(Opcodes.MOUSE_GETX, ctx => ctx.pushInt(Math.floor(ctx.getWidgetPointer?.()?.x ?? -1)));
    handlers.set(Opcodes.MOUSE_GETY, ctx => ctx.pushInt(Math.floor(ctx.getWidgetPointer?.()?.y ?? -1)));
    const getMinMenuSnapshot = ctx => ctx.getMinMenuSnapshot?.();
    handlers.set(Opcodes.MINIMENU_TYPE, ctx => ctx.pushInt(getMinMenuSnapshot(ctx)?.type ?? 0));
    handlers.set(Opcodes.MINIMENU_ENTRY, ctx => {
        const snapshot = getMinMenuSnapshot(ctx);
        ctx.pushString(snapshot?.option ?? "");
        ctx.pushString(snapshot?.target ?? "");
    });
    handlers.set(Opcodes.MINIMENU_ISOPEN, ctx => ctx.pushInt(ctx.isMinMenuOpen?.() ? 1 : 0));
    handlers.set(Opcodes.MINIMENU_FINDCOMPONENT, ctx => ctx.pushInt(getMinMenuSnapshot(ctx)?.hasComponentHover ? 1 : 0));
    handlers.set(Opcodes.MINIMENU_FINDOBJ, ctx => ctx.pushInt(getMinMenuSnapshot(ctx)?.type === 4 ? 1 : 0));
    handlers.set(Opcodes.MINIMENU_FINDPLAYER, ctx => ctx.pushInt(getMinMenuSnapshot(ctx)?.type === 6 ? 1 : 0));
    handlers.set(Opcodes.MINIMENU_NUMOPS, ctx => ctx.pushInt(getMinMenuSnapshot(ctx)?.numOps ?? 0));
    handlers.set(Opcodes.REBOOTTIMER, ctx => ctx.pushInt(ctx.rebootTimer ?? 0));
    handlers.set(Opcodes.CLIENTCLOCK, (ctx) => {
        ctx.pushInt(ctx.getClientClock());
    });

    handlers.set(Opcodes.COORD, ctx => {
        const position = ctx.getPlayerPosition?.();
        ctx.pushInt(position ? (position.level << 28) | (position.x << 14) | position.z : -1);
    });

    handlers.set(Opcodes.MOVECOORD, ctx => {
        ctx.intStackSize -= 4;
        const packed = ctx.intStack[ctx.intStackSize];
        const x = ctx.intStack[ctx.intStackSize + 1];
        const plane = ctx.intStack[ctx.intStackSize + 2];
        const y = ctx.intStack[ctx.intStackSize + 3];
        ctx.pushInt(packed + ((plane << 28) | (x << 14) | y));
    });
    handlers.set(Opcodes.COORDX, (ctx) => {
        const packed = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt((packed >> 14) & 0x3fff);
    });

    handlers.set(Opcodes.COORDY, (ctx) => {
        const packed = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(packed & 0x3fff);
    });

    handlers.set(Opcodes.COORDZ, ctx => ctx.pushInt((ctx.popInt() >> 28) & 3));

    handlers.set(Opcodes.GETWINDOWMODE, (ctx) => {
        // Fixed mode is a property of the active gameframe, so the root wins over
        // the local preference (the settings layout dropdown reads this back).
        const root = ctx.widgetManager.rootInterface;
        if (root === FIXED_GAMEFRAME_ROOT) {
            ctx.pushInt(1);
            return;
        }
        const mode = ctx.windowMode ?? 2;
        ctx.pushInt(mode);
    });

    handlers.set(Opcodes.SAFEAREA_GETMINX, (ctx) => {
        ctx.pushInt(getSafeBounds(ctx).minX | 0);
    });

    handlers.set(Opcodes.SAFEAREA_GETMINY, (ctx) => {
        ctx.pushInt(getSafeBounds(ctx).minY | 0);
    });

    handlers.set(Opcodes.SAFEAREA_GETMAXX, (ctx) => {
        ctx.pushInt(getSafeBounds(ctx).maxX | 0);
    });

    handlers.set(Opcodes.SAFEAREA_GETMAXY, (ctx) => {
        ctx.pushInt(getSafeBounds(ctx).maxY | 0);
    });

    handlers.set(Opcodes.SOUND_SYNTH, (ctx) => {
        const delay = ctx.intStack[--ctx.intStackSize];
        const loops = ctx.intStack[--ctx.intStackSize];
        const soundId = ctx.intStack[--ctx.intStackSize];
        if (loops !== 0) ctx.playSoundEffect?.(soundId, delay, loops - 1);
    });

    handlers.set(Opcodes.ON_MOBILE, ctx => {
        const simulated = ctx.varManager.getVarbit(OSM_SIMULATE_VARBIT) === 1;
        ctx.pushInt(simulated || isMobileClient(ctx.widgetManager.rootInterface) ? 1 : 0);
    });

    handlers.set(Opcodes.CLIENTTYPE, ctx => {
        ctx.pushInt(reportedClientType(ctx.widgetManager.rootInterface));
    });

    handlers.set(Opcodes.MES, ctx => {
        const text = ctx.stringStack[--ctx.stringStackSize];
        ctx.getChatHistory?.()?.addMessage(0, text);
    });

    handlers.set(Opcodes.MES_TYPED, ctx => {
        const text = ctx.stringStack[--ctx.stringStackSize];
        const type = ctx.popInt();
        ctx.getChatHistory?.()?.addMessage(type, text);
    });
}
