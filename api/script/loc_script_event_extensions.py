# OpenRune-Server: api/script/src/main/kotlin/org/rsmod/api/script/LocScriptEventExtensions.kt
"""Ordinary loc script registrations take server types or resolved numeric keys."""
from api.player.events.interact.loc_events import LocCategoryEvents, LocContentEvents, LocEvents
from api.script.script_event_extensions import on_protected_event
from engine.plugin.scripts.script_context import ScriptContext
from or_cache.types.object_server_type import ObjectServerType


def _loc_registration(event_type):
    def register(context: ScriptContext, loc: ObjectServerType | int, action) -> None:
        key = loc.id if isinstance(loc, ObjectServerType) else loc
        on_protected_event(context, event_type, key, action)

    return register


def _group_registration(event_type):
    def register(context: ScriptContext, key: int, action) -> None:
        on_protected_event(context, event_type, key, action)

    return register


on_op_loc1 = _loc_registration(LocEvents.Op1)
on_op_loc2 = _loc_registration(LocEvents.Op2)
on_op_loc3 = _loc_registration(LocEvents.Op3)
on_op_loc4 = _loc_registration(LocEvents.Op4)
on_op_loc5 = _loc_registration(LocEvents.Op5)

on_op_loc_category1 = _group_registration(LocCategoryEvents.Op1)
on_op_loc_category2 = _group_registration(LocCategoryEvents.Op2)
on_op_loc_category3 = _group_registration(LocCategoryEvents.Op3)
on_op_loc_category4 = _group_registration(LocCategoryEvents.Op4)
on_op_loc_category5 = _group_registration(LocCategoryEvents.Op5)

on_op_content_loc1 = _group_registration(LocContentEvents.Op1)
on_op_content_loc2 = _group_registration(LocContentEvents.Op2)
on_op_content_loc3 = _group_registration(LocContentEvents.Op3)
on_op_content_loc4 = _group_registration(LocContentEvents.Op4)
on_op_content_loc5 = _group_registration(LocContentEvents.Op5)

on_ap_loc1 = _loc_registration(LocEvents.Ap1)
on_ap_loc2 = _loc_registration(LocEvents.Ap2)
on_ap_loc3 = _loc_registration(LocEvents.Ap3)
on_ap_loc4 = _loc_registration(LocEvents.Ap4)
on_ap_loc5 = _loc_registration(LocEvents.Ap5)

on_ap_content_loc1 = _group_registration(LocContentEvents.Ap1)
on_ap_content_loc2 = _group_registration(LocContentEvents.Ap2)
on_ap_content_loc3 = _group_registration(LocContentEvents.Ap3)
on_ap_content_loc4 = _group_registration(LocContentEvents.Ap4)
on_ap_content_loc5 = _group_registration(LocContentEvents.Ap5)
