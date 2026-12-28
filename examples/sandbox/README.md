# Sandbox: try script effects

A ten-metre yard that New Game starts in, with a concrete wall to stand behind while things go off (whether it
stops a blast is one of the things to find out). Talk to the tester and pick: a script kill, TNT or a grenade beside
someone, a force-kill, and placing a metal locker, a wooden crate and a jeep and blowing each up. **Not yet run in the game.**

```powershell
python kit\make_map.py examples\sandbox\mk_sandbox.json --install
python kit\quest.py examples\sandbox\mk_sandbox.json --no-fixes --install --drop
```

The second command installs a quest script with only this map in it; run `quest.py` again with your own maps to
get them back. `PROPS` in the story file holds world coordinates, taken from the sector's `.places` file:
change it if the layout moves.
