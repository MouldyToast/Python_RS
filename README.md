# Python_RS

The revision 243 server uses OpenRS2 cache 2796. Install the server dependencies in the same environment you use to launch Python_RS.

```powershell
python -m pip install cryptography
```

Python_RS includes its YAML reader and writer. On first startup the server creates `game.yml` in the working directory. Keep it local. The default game port is 43594. The standalone server accepts an explicit `--port` override.

The server saves characters as JSON. You can run the server and the default tests without PostgreSQL or its Python packages.
