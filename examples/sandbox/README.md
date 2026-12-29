# Sandbox: try script and Lua calls

A ten-metre yard that New Game starts in, with a concrete wall to stand behind. It is where each entry of
[CAPABILITIES.md](../../docs/CAPABILITIES.md) marked **[game]** was tried.

- **The Tester:** script kills and blasts, placing and blowing up objects, and rifle shots from Lua (at a spot, at a
  character, at your soldier, and from 200 metres off with a short and a long carry).
- **The Director:** a companion joining, leaving and rejoining the squad, walking by quest script and by Lua, placing
  someone at once, and walking your own soldier.

```powershell
python kit\make_map.py examples\sandbox\mk_sandbox.json --install
python kit\quest.py examples\sandbox\mk_sandbox.json --no-fixes --install --drop
```

The second command installs a quest script with only this map in it; run `quest.py` again with your own maps to get
them back. Save before trying anything new: a wrong Lua call crashes the game.

`PROPS` and the shot positions in the story file are world coordinates, taken from the sector's `.places` file: change
them if the layout moves.
