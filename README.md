# Python_RS

The revision 243 server uses OpenRS2 cache 2796. Install the server dependencies in the same environment you use to launch Python_RS.

```powershell
python -m pip install cryptography "PyYAML>=6,<7"
```

On first startup the server creates `game.yml` in the working directory. Keep it local. The default game port is 43594. The standalone server accepts an explicit `--port` override. Account saves still use the existing JSON repository while database services are being restored.
