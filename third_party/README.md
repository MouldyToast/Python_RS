# Bundled libraries

## PyYAML 6.0.3

The server uses `third_party.yaml.safe_load` and `safe_dump` for `game.yml`.
The [PyYAML source](https://github.com/yaml/pyyaml/tree/6.0.3/lib/yaml)
is distributed under the [MIT license](yaml/LICENSE).

To update, copy the Python files from the release's `yaml/` directory,
excluding the optional LibYAML binding `cyaml.py`. Include the license,
strip trailing whitespace and run `python -m unittest tests.test_server_config`.
Keep imports under `third_party` so the server never shadows a system YAML package.
