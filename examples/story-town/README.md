# Example: a town with a scripted story

A made-up street and square that uses the story layer: New Game takeover, a conversation that opens itself,
branching and paid replies, a choice of hired helper, an item given, a timed scripted death, hostile squads (one
walking in), a watcher step, journal and popups, locked exits, an ending, and an ordinary quest declared in the
layout. See [docs/AGENT-STORY.md](../../docs/AGENT-STORY.md).

| File | What |
|---|---|
| `ex_town.json` | the layout |
| `story_ex_town.py` | the story, built on [`kit/storylib.py`](../../kit/storylib.py) |

**State: not tried in the game.** It has not been through the game's level compiler. The offline checks
(`kit\check_map.py`, `kit\urban_check.py --layout`) find no unreachable places or walking points and no open corner
without a turn point. Sight lines of up to 96 m remain.

**Installing it replaces the game's New Game** and the preset characters' starting gear until removed. Back up
first ([docs/AGENT-CHECKING.md](../../docs/AGENT-CHECKING.md)).

```powershell
python kit\make_map.py examples\story-town\ex_town.json --install
python kit\quest.py examples\story-town\ex_town.json --no-fixes --install   # plus any other installed layouts
```
