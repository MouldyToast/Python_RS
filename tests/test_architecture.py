"""Keep reverse imports visible, including function-local and type-only imports."""
import ast
from collections import Counter
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def sources():
    yield from ROOT.glob("*.py")
    for package in ("api", "engine", "net", "server", "central_common"):
        yield from (ROOT / package).rglob("*.py")


def dependencies(tree):
    guarded = {id(child) for node in ast.walk(tree) if isinstance(node, ast.If)
               and ast.unparse(node.test) in ("TYPE_CHECKING", "typing.TYPE_CHECKING")
               for stmt in node.body for child in ast.walk(stmt)}
    for node in ast.walk(tree):
        kind = "type" if id(node) in guarded else "runtime"
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield kind, alias.name
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                yield kind, f"{node.module or ''}.{alias.name}"
        elif isinstance(node, ast.Call) and node.args:
            func = node.func
            if getattr(func, "attr", getattr(func, "id", "")) in ("import_module", "__import__"):
                name = node.args[0]
                yield "dynamic", name.value if isinstance(name, ast.Constant) else "<computed>"


def reverse_edges(source):
    return Counter((kind, name) for kind, name in dependencies(ast.parse(source))
                   if name.split(".")[0] == "content" or name == "<computed>")


# Delete entries with their callers. Never regenerate to accept new violations.
BASELINE = {
    "api/cheat/commands.py": Counter({
        ('runtime', 'content.skills.runecrafting.essence_pouch.repair_pouches'): 1,
    }),
    "api/sailing/boat_lifecycle.py": Counter({
        ('runtime', 'content.skills.sailing.sailing_defs.COMP_BOAT_SEL_CLICK_LAYER'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.CS2_BOAT_SELECTION_INIT'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.CS2_CHAT_RESTORE_INPUT'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.CS2_MAINMODAL_OPEN'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.IF_BOAT_SELECTION'): 6,
        ('runtime', 'content.skills.sailing.sailing_defs.INV_BANK_ID'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.SLOT_MAINMODAL'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.VB_BOAT_SELECTION_TYPE'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.VB_MINIMAP_STATE'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VP_BOAT_SELECTION_DOCK'): 2,
    }),
    "api/sailing/boat_part_definitions.py": Counter({
        ('runtime', 'content.skills.sailing.sailing_defs.DeckLoc'): 2,
    }),
    "api/sailing/boat_scene.py": Counter({
        ('runtime', 'content.skills.sailing.sailing_defs.BOAT_WE_INDEX'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.DeckLoc'): 1,
    }),
    "api/sailing/facility_definitions.py": Counter({
        ('runtime', 'content.skills.sailing.sailing_defs.VB_SIDEPANEL_HOTSPOTS_ALL'): 2,
    }),
    "api/sailing/sailing_content.py": Counter({
        ('runtime', 'content.skills.sailing.sailing_charting_defs.CHART_INTERACTIONS'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.BOAT_TYPES'): 1,
    }),
    "api/sailing/sailing_state.py": Counter({
        ('runtime', 'content.skills.sailing.sailing_defs.BOAT_TYPES'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VB_BOARDED_BOAT_NAME_1'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VB_BOARDED_BOAT_NAME_2'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VB_BOARDED_BOAT_NAME_3'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VB_LAST_PERSONAL_BOAT'): 1,
    }),
    "api/sailing/sailing_ui_helpers.py": Counter({
        ('runtime', 'content.skills.sailing.sailing_defs.COMP_FADE_MESSAGE'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.COMP_HPBAR_CONTAINER'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.COMP_HPBAR_HP'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.CS2_CC_DELETEALL'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.CS2_FADE_OVERLAY'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.IF_FADE_OVERLAY'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.MUSIC_FADE_IN_DELAY'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.MUSIC_FADE_IN_SPEED'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.MUSIC_FADE_OUT_DELAY'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.MUSIC_FADE_OUT_SPEED'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.SLOT_OVERLAY_ATMO'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.VB_MINIMAP_STATE'): 2,
        ('runtime', 'content.skills.sailing.sailing_defs.VP_SIDEPANEL_CRUSH_DEF'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VP_SIDEPANEL_HEAVY_RANGE'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VP_SIDEPANEL_LIGHT_RANGE'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VP_SIDEPANEL_MAGIC_DEF'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VP_SIDEPANEL_SLASH_DEF'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VP_SIDEPANEL_STAB_DEF'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.VP_SIDEPANEL_STD_RANGE'): 1,
    }),
    "api/skills/gathering_loc.py": Counter({
        ('runtime', 'content.pets.pet.try_skilling_pet'): 1,
    }),
    "api/stats/player_regen.py": Counter({
        ('runtime', 'content.items.skillcapes.is_wearing_cape'): 1,
    }),
    "engine/plugin/scan/plugin_classpath_scan.py": Counter({
        ('dynamic', '<computed>'): 2,
    }),
    "api/game_process/player/player_input_process.py": Counter({
        ('runtime', 'content.interfaces.welcome_screen'): 1,
    }),
    "game_server.py": Counter({
        ('runtime', 'content.skills.sailing.sailing_helm.tick_helm'): 1,
    }),
    "net/browser_server.py": Counter({
        ('runtime', 'content.interfaces.settings_plugin.send_settings_catalog'): 1,
        ('runtime', 'content.interfaces.welcome_screen'): 1,
        ('runtime', 'content.interfaces.worldmap'): 1,
        ('runtime', 'content.skills.sailing.sailing_defs.BOAT_TYPES'): 1,
    }),
}


class ArchitectureTests(unittest.TestCase):
    def test_no_new_content_edges(self):
        actual = {}
        for path in sources():
            edges = reverse_edges(path.read_text(encoding="utf-8-sig"))
            if edges:
                actual[path.relative_to(ROOT).as_posix()] = edges
        self.assertEqual(actual, BASELINE)

    def test_detects_new_dependency(self):
        self.assertEqual(reverse_edges("""
if TYPE_CHECKING:
    from content import Type
def local():
    import content.feature as feature
    importlib.import_module('content.other')
"""), Counter({("type", "content.Type"): 1, ("runtime", "content.feature"): 1,
              ("dynamic", "content.other"): 1}))
