from dataclasses import dataclass

from api.parsers.sym_resolve import resolve_sym
from engine.game.inv import _get_inv


PARAM_LEVELREQUIRE = 23


@dataclass(frozen=True, slots=True)
class GatherTool:
    obj: str
    anim: int
    level: int = 1


@dataclass(frozen=True, slots=True)
class ResolvedTool:
    obj_id: int
    level: int
    anim: int


def resolve_tools(tools, objects, *, by_level):
    resolved = []
    for tool in tools:
        obj_id = resolve_sym("obj", tool.obj)
        definition = objects.get(obj_id)
        required = definition.param_int(PARAM_LEVELREQUIRE, 1) if definition else 1
        resolved.append(ResolvedTool(obj_id, max(1, required, tool.level), tool.anim))
    if by_level:
        resolved.sort(key=lambda tool: tool.level, reverse=True)
    return tuple(resolved)


def best_tool(player, level, tools):
    worn = getattr(player, "worn", None) or ()
    held = {slot[0] for inventory in (_get_inv(player), worn) for slot in inventory if slot is not None}
    return next((tool for tool in tools if tool.level <= level and tool.obj_id in held), None)
