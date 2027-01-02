"""The sailing catalog loaded once per server before content registration."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from api.cache.cache_store import CacheStore
from api.cache.catalog_tables import CatalogTables
from api.cache.db_repository import DbRepository
from api.cache.world_entity_repository import WorldEntityRepository
from api.instances.world_entity_scene import WorldEntityScene
from api.sailing.appearance_tables import AppearanceTables, load_sailing_appearance_tables
from api.sailing.boat_collision import BoatHull
from api.sailing.boat_definitions import SailingBoatDefinition, load_sailing_boat_definitions
from api.sailing.boat_part_definitions import SailingBoatParts, load_sailing_boat_parts
from api.sailing.boat_shop import SailingShopCatalogs, load_sailing_shop_catalogs
from api.sailing.cargo import (
    SailingCargoWhitelist, load_cargo_hold_loc_ids, load_sailing_cargo_whitelist,
)
from api.sailing.charting_tables import ChartingTables, load_sailing_charting_tables, load_spyglass_views
from api.sailing.crew_tables import CrewTables, load_sailing_crew_tables
from api.sailing.dock_definitions import (
    DOCK_LIST, SailingDockDefinition, load_sailing_dock_definitions, validate_shipwright_npcs,
)
from api.sailing.facility_definitions import SailingFacilityDefinitions, SailingSchematics, load_sailing_facility_definitions, load_sailing_schematics
from api.sailing.port_task_tables import (
    PortTaskTables, PortTaskRewards, load_ledger_loc_ids, load_sailing_port_task_tables, load_port_task_rewards,
)
from api.sailing.workbench_definitions import WorkbenchDefinitions, load_workbench_definitions


@dataclass(frozen=True)
class SailingContent:
    appearance: AppearanceTables
    charting: ChartingTables
    crew: CrewTables
    port_tasks: PortTaskTables
    port_task_rewards: PortTaskRewards
    boats: Mapping[int, SailingBoatDefinition]
    docks: Mapping[int, SailingDockDefinition]
    schematics: SailingSchematics
    facilities: SailingFacilityDefinitions
    cargo_whitelist: SailingCargoWhitelist
    boat_parts: Mapping[int, SailingBoatParts]
    shops: SailingShopCatalogs
    workbench: WorkbenchDefinitions
    cargo_hold_loc_ids: frozenset[int]
    ledger_loc_ids: frozenset[int]


def validate_sailing_boat_scenes(world_entity_types: WorldEntityRepository) -> None:
    """Reject invalid player hull descriptors before the server loads game state."""
    from content.skills.sailing.sailing_defs import BOAT_TYPES

    for boat_type in BOAT_TYPES.values():
        scene = WorldEntityScene.resolve(boat_type.we_type_id, boat_type.subscene_size, world_entity_types)
        BoatHull.from_world_entity(scene.definition)


def load_sailing_content(
    cache: CacheStore, db: DbRepository, omnishop: CatalogTables, *,
    npc_types, obj_types, dumps_path: Path, loc_types, multiloc_table,
    varbit_names=None, inv_capacities=None, dbrow_names=None,
) -> SailingContent:
    from content.skills.sailing.sailing_charting_defs import CHART_INTERACTIONS

    validate_shipwright_npcs(npc_types)

    boats = load_sailing_boat_definitions(db)
    schematics = load_sailing_schematics(
        db, dumps_path, obj_types=obj_types, varbit_names=varbit_names, dbrow_names=dbrow_names,
    )
    facilities = load_sailing_facility_definitions(db, boats, schematics=schematics)
    ports = load_sailing_dock_definitions(db)
    port_tasks = load_sailing_port_task_tables(db)
    return SailingContent(
        appearance=load_sailing_appearance_tables(db),
        charting=load_sailing_charting_tables(
            db, interactions=CHART_INTERACTIONS, spyglass_views=load_spyglass_views(),
        ),
        crew=load_sailing_crew_tables(db),
        port_tasks=port_tasks,
        port_task_rewards=load_port_task_rewards(port_tasks, ports, obj_types, dumps_path),
        boats=boats,
        docks=ports,
        schematics=schematics,
        facilities=facilities,
        cargo_whitelist=load_sailing_cargo_whitelist(db),
        boat_parts=load_sailing_boat_parts(db, boats, schematics=schematics),
        shops=load_sailing_shop_catalogs(cache, db, omnishop, boats, obj_types,
                                         inv_capacities=inv_capacities),
        workbench=load_workbench_definitions(cache, obj_types, dumps_path),
        cargo_hold_loc_ids=load_cargo_hold_loc_ids(facilities, loc_types, multiloc_table),
        ledger_loc_ids=load_ledger_loc_ids(DOCK_LIST, loc_types, multiloc_table),
    )
