// Revision 243. chatdefault_stopinput (2157) detaches script 73 from 162:0.
// Prompts also detach it, but use meslayermode instead of snapshot_open.
const CHAT = 162;
const SETTINGS = 134;
const FLOATER_SEARCH_LISTEN_FOR_KEYBOARD = 16074;
const SNAPSHOT_OPEN = 11;
const MESLAYER_MODE = 5;
export const RESTORE_CHAT_INPUT = 2158;

// RUNCLIENTSCRIPT has no source widget. These scripts invoke 2157 only
// when their shortcut mode is enabled. Widget events supply their own group.
const SERVER_MENU = new Map([
    [217, 187], [9142, 947], // numbered menus
    [1406, 458], [1685, 590], // furniture and jewellery box
    [8621, 934], // boat selection
]);

export class ChatKeyboard {
    owners = new Set();

    constructor(client) {
        this.client = client;
    }

    scriptStarted(id, caller) {
        if (id !== 2157 && id !== 4079) return;
        const {widgetManager: manager, cs2Vm: vm} = this.client;
        const source = vm.sourceScriptEvent?.widget?.groupId;
        if (id === 4079) {
            // Search controls can release the keyboard while staying open.
            this.owners.delete(source);
            return;
        }
        // Settings uses a direct 2157 packet. The generic 4020 wrapper
        // has no widget argument, so only associate an unambiguous modal.
        const script = caller?.currentFrame.script.id;
        let group = source ?? (caller ? SERVER_MENU.get(script) : SETTINGS);
        if (source == null && script === 4020) {
            const modals = [...manager.interfaceParents.values()].filter(p => p.type === 0 || p.type === 3);
            if (modals.length === 1) group = modals[0].group;
        }
        if (manager.groups.has(group)) this.owners.add(group);
    }

    scriptFinished(id) {
        // A prompt close (299), chat remount (925) or search completion
        // (4079) can reinstall chat while a different menu still owns keys.
        if (id !== 299 && id !== 925 && id !== 4079) return;
        if (!this.owners.size) return;
        const {widgetManager: manager, cs2Vm: vm} = this.client;
        vm.varManager.setVarcInt(SNAPSHOT_OPEN, 1);
        const chat = manager.groups.get(CHAT)?.widgets.get(CHAT << 16);
        if (chat) chat.onKey = null;
    }

    onInterfaceClosed(group) {
        if (this.client.widgetManager.groups.has(group) || !this.owners.delete(group)) return;
        return this.restore();
    }

    serverRestore() {
        // The settings category button ends a search without closing the panel.
        // Other server releases can precede IF_CLOSESUB or echo a local IF_CLOSE.
        const vars = this.client.cs2Vm.varManager;
        if (!vars.getVarbit(FLOATER_SEARCH_LISTEN_FOR_KEYBOARD)) this.owners.delete(SETTINGS);
        return this.restore();
    }

    async restore() {
        const client = this.client;
        const {widgetManager: manager, cs2Vm: vm} = client;
        const vars = vm.varManager;
        if (this.owners.size || vars.getVarcInt(SNAPSHOT_OPEN) !== 1) return;
        const group = manager.groups.get(CHAT);
        if (!group || vars.getVarcInt(MESLAYER_MODE) > 0) {
            // chatbox_init or meslayer_close will attach the listener itself.
            vars.setVarcInt(SNAPSHOT_OPEN, 0);
            return;
        }
        const request = manager.rootRequest;
        const current = () => client.cs2Vm === vm && request === manager.rootRequest &&
            group === manager.groups.get(CHAT) && !this.owners.size;
        const scripts = await client.clientScripts.prepareScripts([RESTORE_CHAT_INPUT, 223]);
        if (!current() || vars.getVarcInt(SNAPSHOT_OPEN) !== 1) return;
        if (vars.getVarcInt(MESLAYER_MODE) > 0) {
            vars.setVarcInt(SNAPSHOT_OPEN, 0);
            return;
        }
        const chat = group.widgets.get(CHAT << 16);
        // 2158 calls 927(1) and clears snapshot_open. Redraw the existing draft
        // with 223, as in TSPS WidgetInputController.onInterfaceClosed.
        await client.runWidgetListener(chat, [RESTORE_CHAT_INPUT], undefined, scripts);
        if (current() && vars.getVarcInt(MESLAYER_MODE) <= 0) {
            await client.runWidgetListener(chat, [223], undefined, scripts);
        }
    }
}
