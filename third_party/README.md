# Bundled libraries

## PyYAML 6.0.3

The server uses `third_party.yaml.safe_load` and `safe_dump` for `game.yml`.
The [PyYAML source](https://github.com/yaml/pyyaml/tree/6.0.3/lib/yaml)
is distributed under the [MIT license](yaml/LICENSE).

To update, copy the Python files from the release's `yaml/` directory,
excluding the optional LibYAML binding `cyaml.py`. Include the license,
strip trailing whitespace and run `python -m unittest tests.test_server_config`.
Keep imports under `third_party` so the server never shadows a system YAML package.

## Tomli-W 1.2.0

The TOML object mapper writes with [Tomli-W](https://github.com/hukkin/tomli-w)
under the [MIT license](tomli_w/LICENSE). Reads use the standard library's tomllib.
The 1.2.0 wheel has SHA-256
`188306098d013b691fcadc011abd66727d3c414c571bb01b1a174ba8c983cf90`.
Copy the package's two Python files and license. Use a relative import for
`_writer` so the server does not depend on an installed copy.
