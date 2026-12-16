"""Load the server's typed YAML before constructing game state."""
from dataclasses import MISSING, fields, is_dataclass
import logging
from pathlib import Path
from typing import get_args, get_origin

from third_party import yaml

from api.server_config.same_instance_central_config_validation import SameInstanceCentralConfigValidation
from api.server_config.same_instance_central_world_migrator import SameInstanceCentralWorldMigrator
from api.server_config.server_config import (
    CURRENT_REVISION, CentralPostgresYaml, GameDatabaseYaml, PostgresDbYaml, ServerConfig,
    require_current_revision,
)


def _decode(kind, value, path):
    if type(None) in get_args(kind):
        if value is None:
            return None
        kind = get_args(kind)[0]
    if is_dataclass(kind) and isinstance(value, dict):
        schema = {f.name.replace("_", "-"): f for f in fields(kind)}
        if kind in (CentralPostgresYaml, PostgresDbYaml) and value.keys() - schema.keys():
            raise ValueError(f"Unrecognised setting in {path}")
        args = {}
        for key, field in schema.items():
            if key in value:
                args[field.name] = _decode(field.type, value[key], f"{path}.{key}")
            elif field.default is MISSING:
                raise ValueError(f"Missing {path}.{key}")
        return kind(**args)
    if get_origin(kind) in (tuple, frozenset) and isinstance(value, list):
        return get_origin(kind)(_decode(str, item, path) for item in value)
    if kind is float and type(value) is int:
        return float(value)
    if type(value) is kind:
        return value
    raise ValueError(f"Invalid type for {path}")


def _encode(value):
    if is_dataclass(value):
        return {f.name.replace("_", "-"): _encode(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, (tuple, frozenset)):
        return list(value)
    return value


class _YamlMapper:
    @staticmethod
    def _read_mapping(path):
        try:
            return yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            # A YAML parser's source excerpt may contain a password.
            mark = getattr(exc, "problem_mark", None)
            location = f" on line {mark.line + 1}" if mark else ""
            raise ValueError(f"Invalid YAML in {path}{location}") from None

    def read(self, path):
        config = _decode(ServerConfig, self._read_mapping(path), str(path))
        require_current_revision(config.revision)
        return config

    def update_world(self, path, world):
        # Keep settings belonging to extensions, including unknown YAML keys.
        raw = self._read_mapping(path)
        raw["world"] = world
        path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")


class ServerConfigLoader:
    DEFAULT_WORLD = 255

    def __init__(self):
        self._mapper = _YamlMapper()

    def load_or_create(self, file: Path) -> ServerConfig:
        return self.load(file) if file.exists() else self.create(file)

    def load(self, file: Path) -> ServerConfig:
        SameInstanceCentralWorldMigrator.migrate_if_needed(
            file, file.with_name("game.example.yml"), self._mapper)
        config = self._mapper.read(file)
        SameInstanceCentralConfigValidation.validate_after_load(file, config)
        return config

    def create(self, file: Path) -> ServerConfig:
        config = self.create_default()
        contents = yaml.safe_dump(_encode(config), sort_keys=False)
        with file.open("x", encoding="utf-8") as stream:
            stream.write(contents)
        logging.getLogger(__name__).info("Created default server config in %s", file)
        return config

    def create_default(self) -> ServerConfig:
        return ServerConfig(
            name="OpenRune", game_port=43594, revision=CURRENT_REVISION,
            environment="LIVE", world=self.DEFAULT_WORLD,
            database=GameDatabaseYaml(PostgresDbYaml(jdbc_url="jdbc:postgresql://127.0.0.1:5432/openrune_game")),
        )
