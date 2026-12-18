// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";
const getTargetWidget = (ctx, intOp) => intOp === 1 ? ctx.dotWidget : ctx.activeWidget;


export function registerWidgetEventOps(handlers) {
    for (const [opcode, event] of [
        [Opcodes.CC_SETONMAPPOST, "onMapPost"],
        [Opcodes.CC_SETONKEY, "onKey"],
        [Opcodes.CC_SETONFRIENDTRANSMIT, "onFriendTransmit"],
        [Opcodes.CC_SETONCLANTRANSMIT, "onClanTransmit"],
        [Opcodes.CC_SETONCLANSETTINGSTRANSMIT, "onClanSettingsTransmit"],
        [Opcodes.CC_SETONMISCTRANSMIT, "onMiscTransmit"],
        [Opcodes.CC_SETONCHATTRANSMIT, "onChatTransmit"],
        [Opcodes.CC_SETONHOLD, "onHold"],
        [Opcodes.CC_SETONSCROLLWHEEL, "onScroll"],
        [Opcodes.CC_SETONDRAG, "onDrag"],
        [Opcodes.CC_SETONDRAGCOMPLETE, "onDragComplete"],
        [Opcodes.CC_SETONMOUSEREPEAT, "onMouseRepeat"],
        [Opcodes.CC_SETONTARGETENTER, "onTargetEnter"],
        [Opcodes.CC_SETONTARGETLEAVE, "onTargetLeave"],
    ]) {
        handlers.set(opcode, (ctx, intOp) => ctx.setEventHandler(getTargetWidget(ctx, intOp), event));
    }
    handlers.set(Opcodes.IF_SETONDRAGCOMPLETE, ctx => ctx.setEventHandlerByUid("onDragComplete"));
    handlers.set(Opcodes.IF_SETONDRAG, ctx => ctx.setEventHandlerByUid("onDrag"));
    handlers.set(Opcodes.IF_SETONTARGETLEAVE, ctx => ctx.setEventHandlerByUid("onTargetLeave"));
    handlers.set(Opcodes.IF_SETONTARGETENTER, ctx => ctx.setEventHandlerByUid("onTargetEnter"));
    handlers.set(Opcodes.IF_SETONDIALOGABORT, ctx => ctx.setEventHandlerByUid("onDialogAbort"));
    handlers.set(Opcodes.IF_SETONKEY, ctx => ctx.setEventHandlerByUid("onKey"));
    handlers.set(Opcodes.IF_SETONFRIENDTRANSMIT, ctx => ctx.setEventHandlerByUid("onFriendTransmit"));
    handlers.set(Opcodes.IF_SETONCLANTRANSMIT, ctx => ctx.setEventHandlerByUid("onClanTransmit"));
    handlers.set(Opcodes.IF_SETONCLANSETTINGSTRANSMIT, ctx => ctx.setEventHandlerByUid("onClanSettingsTransmit"));
    handlers.set(Opcodes.IF_SETONMISCTRANSMIT, ctx => ctx.setEventHandlerByUid("onMiscTransmit"));
    handlers.set(Opcodes.IF_SETONCHATTRANSMIT, ctx => ctx.setEventHandlerByUid("onChatTransmit"));
    handlers.set(Opcodes.IF_SETONKEYDOWN, ctx => ctx.setEventHandlerByUid("onKeyDown"));
    handlers.set(Opcodes.IF_SETONKEYUP, ctx => ctx.setEventHandlerByUid("onKeyUp"));
    handlers.set(Opcodes.IF_SETONINVTRANSMIT, ctx => ctx.setEventHandlerByUid("onInvTransmit"));
    handlers.set(Opcodes.IF_SETONSTATTRANSMIT, ctx => ctx.setEventHandlerByUid("onStatTransmit"));
    handlers.set(Opcodes.CC_SETONCLICK, (ctx, intOp) => {
        ctx.setEventHandler(getTargetWidget(ctx, intOp), "onClick");
    });

    handlers.set(Opcodes.CC_SETONMOUSEOVER, (ctx, intOp) => {
        ctx.setEventHandler(getTargetWidget(ctx, intOp), "onMouseOver");
    });

    handlers.set(Opcodes.CC_SETONMOUSELEAVE, (ctx, intOp) => {
        ctx.setEventHandler(getTargetWidget(ctx, intOp), "onMouseLeave");
    });

    handlers.set(Opcodes.CC_SETONOP, (ctx, intOp) => {
        ctx.setEventHandler(getTargetWidget(ctx, intOp), "onOp");
    });

    handlers.set(Opcodes.CC_SETONVARTRANSMIT, (ctx, intOp) => {
        ctx.setEventHandler(getTargetWidget(ctx, intOp), "onVarTransmit");
    });

    handlers.set(Opcodes.CC_SETONINVTRANSMIT, (ctx, intOp) => {
        ctx.setEventHandler(getTargetWidget(ctx, intOp), "onInvTransmit");
    });

    handlers.set(Opcodes.CC_SETONSTATTRANSMIT, (ctx, intOp) => {
        ctx.setEventHandler(getTargetWidget(ctx, intOp), "onStatTransmit");
    });

    handlers.set(Opcodes.CC_SETONTIMER, (ctx, intOp) => {
        ctx.setEventHandler(getTargetWidget(ctx, intOp), "onTimer");
    });

    handlers.set(Opcodes.IF_SETONCLICKREPEAT, ctx => ctx.setEventHandlerByUid("onClickRepeat"));
    handlers.set(Opcodes.IF_SETONSCROLLWHEEL, ctx => ctx.setEventHandlerByUid("onScroll"));
    handlers.set(Opcodes.IF_SETONMOUSEOVER, ctx => ctx.setEventHandlerByUid("onMouseOver"));
    handlers.set(Opcodes.IF_SETONCLICK, (ctx) => {
        ctx.setEventHandlerByUid("onClick");
    });

    handlers.set(Opcodes.IF_SETONMOUSELEAVE, (ctx) => {
        ctx.setEventHandlerByUid("onMouseLeave");
    });

    handlers.set(Opcodes.IF_SETONVARTRANSMIT, (ctx) => {
        ctx.setEventHandlerByUid("onVarTransmit");
    });

    handlers.set(Opcodes.IF_SETONTIMER, (ctx) => {
        ctx.setEventHandlerByUid("onTimer");
    });

    handlers.set(Opcodes.IF_SETONOP, (ctx) => {
        ctx.setEventHandlerByUid("onOp");
    });

    handlers.set(Opcodes.IF_SETONMOUSEREPEAT, (ctx) => {
        ctx.setEventHandlerByUid("onMouseRepeat");
    });

    handlers.set(Opcodes.IF_SETONSUBCHANGE, (ctx) => {
        ctx.setEventHandlerByUid("onSubChange");
    });

    handlers.set(Opcodes.IF_SETONRESIZE, (ctx) => {
        ctx.setEventHandlerByUid("onResize");
    });
}
