# OpenRune-Server: api/route/src/main/kotlin/org/rsmod/api/route/RouteModule.kt
from api.route.route_factory import RouteFactory
from api.route.step_factory import StepFactory
from api.route.bound_validator import BoundValidator


class RouteModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(BoundValidator, BoundValidator)
        bindings.bind(RouteFactory, RouteFactory)
        bindings.bind(StepFactory, StepFactory)
