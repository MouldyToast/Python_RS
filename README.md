# Python_RS

The revision 243 server uses OpenRS2 cache 2796. Install the server dependencies in the same environment you use to launch Python_RS.

```powershell
python -m pip install cryptography "PyYAML>=6,<7"
```

On first startup the server creates `game.yml` in the working directory. Keep it local. The default game port is 43594. The standalone server accepts an explicit `--port` override. Account saves still use the existing JSON repository while database services are being restored.

The PostgreSQL integration tests require an unprivileged user and the bundled PostgreSQL 16 binaries. They start temporary loopback-only databases with local trust authentication. Run them on a private development machine. The live server still uses JSON saves.

```powershell
python -m pip install -r tools/requirements-postgres.txt
python -m unittest tests.test_foreign_postmaster_pid tests.test_embedded_postgres
```
