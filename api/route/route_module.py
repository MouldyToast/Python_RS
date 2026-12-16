from api.route.bound_validator import BoundValidator


class RouteModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(BoundValidator, BoundValidator)
