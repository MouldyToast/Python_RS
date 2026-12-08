// Route pointer and shortcut operations into the same TSPS-style action path.
import { findWidgetAtPoint, processWidgetClickInput } from "./input/widgetClickInput.js";
import { processWidgetShortcutInput } from "./input/widgetShortcutInput.js";
import { WidgetActionRouter } from "./WidgetActionRouter.js";

export class WidgetInputController {
    constructor(client, overlay, getSocket) {
        const router = new WidgetActionRouter(client, getSocket);
        const manager = () => client.widgetManager;
        const handleAction = (...args) => {
            void router.handleWidgetAction(...args).catch(error => console.warn("Widget action failed", error));
        };
        overlay.canvas.addEventListener("click", event => processWidgetClickInput(overlay, event, manager(), handleAction));
        overlay.canvas.addEventListener("keydown", event => processWidgetShortcutInput(manager(), event, handleAction));

        const onHover = widget => {
            const previous = this.hovered;
            if (previous === widget) return;
            this.hovered = widget;
            void client.enqueueWidgetWork(async () => {
                if (previous?.onMouseLeave) await client.executeScriptListener(previous, previous.onMouseLeave, undefined, undefined, "onMouseLeave");
                if (this.hovered !== widget || !widget) return;
                const event = widget.onMouseOver ? "onMouseOver" : "onMouseRepeat";
                if (widget[event]) await client.executeScriptListener(widget, widget[event], undefined, undefined, event);
            }).catch(() => {});
        };
        overlay.canvas.addEventListener("pointermove", event => {
            const bounds = overlay.canvas.getBoundingClientRect();
            client.widgetPointer = {x: event.clientX - bounds.left, y: event.clientY - bounds.top};
            onHover(findWidgetAtPoint(overlay, event,
                widget => widget.onMouseOver || widget.onMouseRepeat || widget.onMouseLeave));
        });
        overlay.canvas.addEventListener("pointerleave", () => {
            client.widgetPointer = undefined;
            onHover(undefined);
        });
    }
}
