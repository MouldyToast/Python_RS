"""Exercise the TSPS widget mount and transmit path with revision-243 cache 2796."""

from base64 import b64encode
import logging
import os
from unittest import TestCase, skipUnless
from unittest.mock import patch

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE

from net import interface_output, interface_codecs
from net.player_codecs import run_energy, update_stat
from net.script_codecs import run_client_script
from api.player_output.output import _send_inv, _send_inv_partial
from api.stats.stats import xp_for_level
from net.packet_framing import JagBuf


def packet(kind, payload):
    return {"type": kind, "bytes": b64encode(payload).decode("ascii")}


def varp(id, value):
    payload = JagBuf()
    if -128 <= value <= 127:
        payload.p1_alt1(value)
        payload.p2_alt3(id)
        return packet("varp_small", payload.to_bytes())
    payload.p4_alt3(value)
    payload.p2_alt2(id)
    return packet("varp_large", payload.to_bytes())


@skipUnless(TEST_CACHE, CACHE_REQUIRED)
class CombatOptionsTests(TestCase):
    def test_resizable_combat_mount_and_weapon_changes(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        cache = TEST_CACHE
        logger = logging.getLogger("websockets.server")
        self.addCleanup(logger.setLevel, logger.level)
        logger.setLevel(logging.CRITICAL)

        # Native gameframe mounts group 593 at 161:76. Cache scripts 7592,
        # 7593 and 7603 use worn inv 94 and DB table 78 for names and stances.
        worn = [None] * 14
        with patch("api.player_output.output._send") as capture:
            worn[3] = (1323, 1)
            _send_inv(None, 94, worn)
            scimitar = packet("update_inv_full", capture.call_args.args[2])
            worn[3] = (841, 1)
            _send_inv_partial(None, 94, worn, [3])
            shortbow = packet("update_inv_partial", capture.call_args.args[2])
            worn[3] = (5698, 1)
            _send_inv_partial(None, 94, worn, [3])
            dagger = packet("update_inv_partial", capture.call_args.args[2])
            worn[3] = (1381, 1)
            _send_inv_partial(None, 94, worn, [3])
            staff = packet("update_inv_partial", capture.call_args.args[2])
            worn[3], worn[5] = (5698, 1), (34719, 1)
            _send_inv(None, 94, worn)
            dual_special = packet("update_inv_full", capture.call_args.args[2])

        with cache_server(cache) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
            )
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/")
                result = page.evaluate("""async packets => {
                    const { OsrsClient } = await import("/game/OsrsClient.js");
                    const { WidgetActionRouter } = await import("/game/widgets/WidgetActionRouter.js");
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    const client = new OsrsClient();
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    const manager = client.widgetManager;
                    manager.resize(1000, 640);
                    const send = key => client.applyServerPacket(packets[key], performance.now(), 1);
                    const widget = child => manager.getWidgetByUid((593 << 16) | child);
                    const pane = (161 << 16) | 76;
                    const stone = manager.getWidgetByUid.bind(manager, (161 << 16) | 59);
                    const active = () => [client.cs2Vm.varManager.getVarcInt(171),
                        manager.isEffectivelyHidden(pane), stone().spriteId, stone().actions[0]];
                    const read = () => [
                        widget(3).text,
                        [6, 10, 14, 18].flatMap(id => widget(id).hidden ? [] : [widget(id + 3).text]),
                        widget(36).text,
                    ];
                    await Promise.all([send("root"), send("mount")]);
                    client.stopClientTickLoop();
                    await send("loginSetup");
                    const tabs = [active()];
                    const sent = [];
                    const router = new WidgetActionRouter(client, () => ({
                        readyState: WebSocket.OPEN,
                        send: json => sent.push(JSON.parse(json)),
                    }));
                    const clickTab = () => router.handleWidgetAction(stone(), 1);
                    await clickTab();
                    await send("loginSetup");
                    tabs.push(active());
                    await clickTab();
                    tabs.push(active());
                    const states = [read()];
                    const transmit = () => {
                        client.widgetTransmitProcessor.processWidgetTransmits();
                        return client.processScriptEvents();
                    };
                    await send("orbs");
                    client.stopClientTickLoop();
                    const orb = child => manager.getWidgetByUid((160 << 16) | child);
                    const initialEnergy = orb(29).text;
                    await send("runEnergy");
                    await transmit();
                    manager.ensureLayout(orb(31));
                    const energy = [initialEnergy, client.cs2Vm.context.getRunEnergy(), orb(29).text, orb(31).height];
                    await Promise.all([send("scimitar"), send("swordCategory")]);
                    await transmit();
                    states.push(read());
                    client.handleSidePanelHotkey({key: "Escape", preventDefault() {}});
                    await client.widgetPacketQueue;
                    tabs.push(active());
                    await Promise.all([send("shortbow"), send("bowCategory"), send("stat")]);
                    await transmit();
                    const hiddenState = read();
                    await clickTab();
                    await transmit();
                    tabs.push(active());
                    states.push(read());
                    await send("retaliateOff");
                    await transmit();
                    states.push(read());
                    client.widgetPointer = {x: 850, y: 350};
                    const retaliate = widget(32);
                    await client.executeScriptListener(retaliate, retaliate.onMouseRepeat);
                    await client.widgetTransmitProcessor.processWidgetTimers();
                    await client.processScriptEvents();
                    await Promise.all([send("hitpoints"), send("magic"), send("dagger"), send("specialEnergy")]);
                    await transmit();
                    const combatLevel = widget(4).text;
                    const special = [widget(38).hidden, widget(45).text, widget(45).textColor];
                    await router.handleWidgetAction(widget(41), 1);
                    await send("specialArmed");
                    await transmit();
                    special.push(widget(45).textColor);
                    await Promise.all([send("staff"), send("staffCategory"), send("selector"), send("picker"), send("spellFlags")]);
                    client.stopClientTickLoop();
                    const spells = manager.getWidgetByUid((201 << 16) | 1).children;
                    await client.executeScriptListener(spells[1], spells[1].onMouseOver);
                    const picker = [spells[0].actions[0], spells[1].actions[0],
                        manager.getWidgetByUid((201 << 16) | 2).children[1].text];
                    await router.handleWidgetAction(spells[1], 1);
                    await router.handleWidgetAction(spells[0], 1);
                    await send("mount");
                    client.stopClientTickLoop();
                    await Promise.all([send("selectedSpell"), send("defensive")]);
                    await transmit();
                    const selectedIcon = widget(25).spriteId;
                    const castingMode = client.cs2Vm.varManager.getVarp(43);
                    await send("clearSpell");
                    await transmit();
                    const restoredMode = client.cs2Vm.varManager.getVarp(43);
                    await Promise.all([send("dualSpecial"), send("shieldCharges")]);
                    await transmit();
                    const shieldBar = [manager.isEffectivelyHidden(widget(67).uid), widget(72).text];
                    await router.handleWidgetAction(widget(67), 1);
                    await send("raft");
                    await send("showSwitch");
                    await send("panel");
                    await send("switchFlags");
                    const panel = child => manager.getWidgetByUid((937 << 16) | child);
                    await router.handleWidgetAction(panel(35), 1);
                    await router.handleWidgetAction(panel(1).children[11], 1);
                    await send("mount");
                    await router.handleWidgetAction(widget(48), 1);
                    await send("close");

                    await send("buffBar");
                    client.stopClientTickLoop();
                    let clock = 100;
                    client.cs2Vm.context.getClientClock = () => clock;
                    for (const key of ["initBuffs", "veilActive", "veilCooldown", "mapClock", "duration", "cooldown"]) {
                        await send(key);
                    }
                    const timers = () => manager.getWidgetByUid(651 << 16 | 4).children
                        ?.map(child => child.text).filter(Boolean) ?? [];
                    const buffs = [timers()];
                    for (const deadline of [160, 1610, 1910]) {
                        while (clock < deadline) {
                            clock += 10;
                            await client.widgetTransmitProcessor.processWidgetTimers();
                            await client.processScriptEvents();
                        }
                        buffs.push(timers());
                    }
                    await send("clearVeil");
                    await send("endVeil");
                    await send("clearCooldown");
                    await send("energyActive");
                    await send("adrenaline");
                    const raidBuff = (varc, item) => [
                        client.cs2Vm.varManager.getVarcInt(varc),
                        manager.getWidgetByUid(651 << 16 | 4).children?.some(child => child.itemId === item) ?? false,
                        timers(),
                    ];
                    const adrenaline = [raidBuff(1097, 27339)];
                    await send("endAdrenaline");
                    await send("energyInactive");
                    adrenaline.push(raidBuff(1097, 27339));
                    await send("silk");
                    const silk = [raidBuff(1095, 27323)];
                    await send("endSilk");
                    silk.push(raidBuff(1095, 27323));
                    await send("scarab");
                    const scarab = [raidBuff(1096, 27335)];
                    await send("endScarab");
                    scarab.push(raidBuff(1096, 27335));
                    await send("spellbook");
                    await router.handleWidgetAction(manager.getWidgetByUid(161 << 16 | 65), 1);
                    await transmit();
                    const teleports = [26, 37, 50].map(child => manager.getWidgetByUid(218 << 16 | child));
                    const menu = () => teleports.map(spell => [1, 2, 3, 10].map(op => spell.actions[op - 1] || ""));
                    const towns = menu();
                    for (const spell of teleports) await router.handleWidgetAction(spell, 2);
                    await send("alternateTowns");
                    await send("yanille");
                    await transmit();
                    const alternates = menu();
                    for (const spell of teleports) await router.handleWidgetAction(spell, 3);
                    await send("arceuus");
                    await transmit();
                    await router.handleWidgetAction(manager.getWidgetByUid(218 << 16 | 175), 1);
                    await send("prayerbook");
                    await send("filterFlags");
                    await router.handleWidgetAction(manager.getWidgetByUid(161 << 16 | 64), 1);
                    await router.handleWidgetAction(manager.getWidgetByUid(541 << 16 | 9), 1);
                    const filter = manager.getWidgetByUid(541 << 16 | 6);
                    await client.executeScriptListener(filter, filter.onClick);
                    await router.handleWidgetAction(manager.getWidgetByUid(541 << 16 | 42).children[0], 1);
                    await router.handleWidgetAction(orb(20), 2);
                    await send("quickPrayers");
                    await send("quickFlags");
                    await router.handleWidgetAction(manager.getWidgetByUid(77 << 16 | 4).children[0], 1);
                    await router.handleWidgetAction(manager.getWidgetByUid(77 << 16 | 5), 1);
                    await send("closeQuick");
                    await send("prayerbook");
                    await router.handleWidgetAction(orb(20), 1);
                    await send("mark");
                    const mark = timers();
                    await send("markHidden");
                    await send("mark");
                    const hiddenMark = timers();
                    return {
                        states, energy, buffs, adrenaline, silk, scarab, mark, hiddenMark, towns, alternates,
                        tabs,
                        hiddenState,
                        stat: client.widgetStats.get(0),
                        combatLevel, special, picker, selectedIcon, castingMode, restoredMode, shieldBar,
                        actions: sent.filter(action => action.uid >>> 16 !== 161),
                        closed: !widget(3) && !manager.interfaceParents.has((161 << 16) | 76),
                    };
                }""", {
                    "loginSetup": packet("run_client_script", run_client_script(876, 0, 0, "Test", "REGULAR")[1]),
                    "buffBar": packet("if_open_sub", interface_codecs.open_sub(651, 161, 6, 1)),
                    "initBuffs": packet("run_client_script", run_client_script(5929)[1]),
                    "endVeil": packet("run_client_script", run_client_script(5931, 3122, 0)[1]),
                    "clearVeil": varp(1042, 0),
                    "clearCooldown": varp(2972, 0),
                    "veilActive": varp(1042, 1 << 22),
                    "veilCooldown": varp(2972, 1 << 8),
                    "mapClock": varp(3079, 150),
                    "silk": packet("run_client_script", run_client_script(5931, 4373, 245)[1]),
                    "endSilk": packet("run_client_script", run_client_script(5931, 4373, 0)[1]),
                    "scarab": packet("run_client_script", run_client_script(5931, 4374, 182)[1]),
                    "endScarab": packet("run_client_script", run_client_script(5931, 4374, 0)[1]),
                    "energyActive": varp(3590, 6),
                    "energyInactive": varp(3590, 4),
                    "adrenaline": packet("run_client_script", run_client_script(5931, 4375, 400)[1]),
                    "endAdrenaline": packet("run_client_script", run_client_script(5931, 4375, 0)[1]),
                    "alternateTowns": varp(318, (1 << 29) | (1 << 18)),
                    "yanille": varp(635, 1 << 21),
                    "arceuus": varp(439, 3),
                    "prayerbook": packet("if_open_sub", interface_codecs.open_sub(541, 161, 81, 1)),
                    "filterFlags": packet("if_set_events_v2", interface_codecs.set_events(541, 42, 0, 4, 1 << 32)),
                    "quickPrayers": packet("if_open_sub", interface_codecs.open_sub(77, 161, 81, 1)),
                    "quickFlags": packet("if_set_events_v2", interface_codecs.set_events(77, 4, 0, 28, 1 << 32)),
                    "closeQuick": packet("if_close_sub", interface_output.close_sub(161, 81)[1]),
                    "spellbook": packet("if_open_sub", interface_codecs.open_sub(218, 161, 82, 1)),
                    "mark": packet("run_client_script", run_client_script(5931, 3120, 180)[1]),
                    "markHidden": varp(3075, 1 << 3),
                    "duration": packet("run_client_script", run_client_script(5931, 3122, 150)[1]),
                    "cooldown": packet("run_client_script", run_client_script(5931, 3121, 150)[1]),
                    "orbs": packet("if_open_sub", interface_codecs.open_sub(160, 161, 33, 1)),
                    "runEnergy": packet("run_energy", run_energy(4575)[1]),
                    "root": packet("if_open_top", interface_output.open_top(161)[1]),
                    "mount": packet("if_open_sub", interface_codecs.open_sub(593, 161, 76, 1)),
                    "raft": varp(5117, 8110),
                    "showSwitch": varp(5111, 8),
                    "panel": packet("if_open_sub", interface_codecs.open_sub(937, 161, 76, 1)),
                    "switchFlags": packet("if_set_events_v2", interface_codecs.set_events(937, 1, 11, 11, 1 << 32)),
                    "close": packet("if_close_sub", interface_output.close_sub(161, 76)[1]),
                    "scimitar": scimitar,
                    "shortbow": shortbow,
                    "swordCategory": varp(843, 9),
                    "bowCategory": varp(843, 3),
                    "retaliateOff": varp(172, 1),
                    "stat": packet("update_stat", update_stat(0, 15, 1154, 3)[1]),
                    "hitpoints": packet("update_stat", update_stat(3, 10, xp_for_level(10))[1]),
                    "magic": packet("update_stat", update_stat(6, 67, xp_for_level(60))[1]),
                    "dagger": dagger,
                    "specialEnergy": varp(300, 650),
                    "specialArmed": varp(301, 1),
                    "staff": staff,
                    "staffCategory": varp(843, 18),
                    "selector": varp(664, -1),
                    "picker": packet("if_open_sub", interface_codecs.open_sub(201, 161, 76, 1)),
                    "spellFlags": packet("if_set_events_v2", interface_codecs.set_events(201, 1, 0, 58, 0x100000002)),
                    "selectedSpell": varp(108, 3),
                    "defensive": varp(439, 256),
                    "clearSpell": varp(108, 0),
                    "dualSpecial": dual_special,
                    "shieldCharges": varp(5925, 20 << 4),
                })
            finally:
                browser.close()
        self.assertEqual(result["buffs"], [["36s", "30s"], ["35s", "29s"], ["<col=0xff0000>6s</col>"], []])
        self.assertEqual(result["adrenaline"], [[400, True, ["2m"]], [0, False, []]])
        self.assertEqual(result["silk"], [[245, True, ["57s"]], [0, False, []]])
        self.assertEqual(result["scarab"], [[182, True, ["20s"]], [0, False, []]])
        names = ["Grand Exchange", "Seers'", "Yanille"]
        self.assertEqual(result["towns"], [["Cast", name, "", "Configure"] for name in names])
        self.assertEqual(result["alternates"], [["", name, "Cast", "Configure"] for name in names])
        self.assertEqual(result["mark"], ["1m"])
        self.assertEqual(result["hiddenMark"], [])
        self.assertEqual(result["energy"], ["100", 4575, "45", 14])
        self.assertEqual(result["states"], [
            ["Unarmed", ["Punch", "Kick", "Block"], "Auto Retaliate<br>(On)"],
            ["Iron scimitar", ["Chop", "Slash", "Lunge", "Block"], "Auto Retaliate<br>(On)"],
            ["Shortbow", ["Accurate", "Rapid", "Longrange"], "Auto Retaliate<br>(On)"],
            ["Shortbow", ["Accurate", "Rapid", "Longrange"], "Auto Retaliate<br>(Off)"],
        ])
        self.assertEqual(result["tabs"], [
            [3, True, -1, "Combat Options"],
            [0, False, 1026, "Combat Options"],
            [0, False, 1026, "Combat Options"],
            [3, True, -1, "Combat Options"],
            [0, False, 1026, "Combat Options"],
        ])
        self.assertEqual(result["hiddenState"], result["states"][1])
        self.assertEqual(result["stat"], {"id": 0, "xp": 1154, "level": 15, "baseLevel": 10, "invisibleBoost": 3})
        self.assertEqual(result["combatLevel"], "Combat Lvl: 32")
        self.assertEqual(result["special"], [False, "Special Attack: 65%", 16, 16776960])
        self.assertEqual(result["picker"], ["Cancel", "Wind Strike", "Level 1: Wind Strike"])
        self.assertEqual(result["selectedIcon"], 65)
        self.assertEqual((result["castingMode"], result["restoredMode"]), (4, 0))
        self.assertEqual(result["shieldBar"], [False, "20/20"])
        self.assertEqual(result["actions"], [
            {"type": "widget_action", "uid": (593 << 16) | 41, "op": 1, "slot": -1},
            {"type": "widget_action", "uid": (201 << 16) | 1, "op": 1, "slot": 1},
            {"type": "widget_action", "uid": (201 << 16) | 1, "op": 1, "slot": 0},
            {"type": "widget_action", "uid": (593 << 16) | 67, "op": 1, "slot": -1},
            {"type": "widget_action", "uid": (937 << 16) | 35, "op": 1, "slot": -1},
            {"type": "widget_action", "uid": (937 << 16) | 1, "op": 1, "slot": 11},
            {"type": "widget_action", "uid": (593 << 16) | 48, "op": 1, "slot": -1},
            *({"type": "widget_action", "uid": (218 << 16) | child, "op": op, "slot": -1}
              for op in (2, 3) for child in (26, 37, 50)),
            {"type": "widget_action", "uid": (218 << 16) | 175, "op": 1, "slot": -1},
            {"type": "widget_action", "uid": (541 << 16) | 9, "op": 1, "slot": -1},
            {"type": "widget_action", "uid": (541 << 16) | 42, "op": 1, "slot": 0},
            {"type": "widget_action", "uid": (160 << 16) | 20, "op": 2, "slot": -1},
            {"type": "widget_action", "uid": (77 << 16) | 4, "op": 1, "slot": 0},
            {"type": "widget_action", "uid": (77 << 16) | 5, "op": 1, "slot": -1},
            {"type": "widget_action", "uid": (160 << 16) | 20, "op": 1, "slot": -1},
        ])
        self.assertTrue(result["closed"])
