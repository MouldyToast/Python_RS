from api.area_checker.area_checker import AreaChecker


class AreaCheckerModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(AreaChecker, AreaChecker)
