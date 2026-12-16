"""Instance specifications registered by the scripts in one world."""
from api.instances.instance_settings import InstanceSettings


class BossInstanceRegistry:
    def __init__(self):
        self._specs: dict[str, InstanceSettings] = {}

    def register(self, key: str, spec: InstanceSettings):
        if key != spec.key:
            raise ValueError(f"Instance key {key} does not match {spec.key}")
        self._specs[key] = spec

    def get(self, key: str):
        return self._specs.get(key)

    def first(self):
        return next(iter(self._specs.values()), None)

    def keys(self):
        return self._specs.keys()
