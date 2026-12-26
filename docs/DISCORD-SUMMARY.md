**New maps in 7.62 Hard Life: it can be done** (retail HLA.exe)

We built an original shanty town and then a jungle village, put them on the world map, travelled there, loaded in and, in the village, took and finished a new quest.

**The recipe**
1. **Source files:** meshes as text `.x`, a collision copy, a walking grid with corner points (`marks.cp`), a few small config files
2. **Compile** with the compiler still inside the game: `HLA.exe -levelbuild <src>\ <out>\`
3. **Pack** as `<Name>.azp` + `_geom.mesh` + `_phys.mesh` into `Data\Media.pack`, textures (`.dds`) into `Data\Media`
4. **Define the sector:** `Data\WorldINI\Sectors\<Name>.ini` (world map position) and `.ini.places` (entry/exit and car spots)
5. **Add it to the quest script.** The script, not the engine, puts your squad on the map. Needs a new game

**Gotchas**
• `.places` must end with `END` or the world map hangs
• No `ExitPlace` = crash on arrival
• No `LEVELCAMPHYS` box = black screen when the camera moves
• Fast turns only work where you place turn points

**Works:** own geometry, textures and lighting (day, night, lamps), enterable buildings, world map square, a new town with its own script, character, quest, enemies and reward, played start to finish in a new game

**Try it:** River Village, one zip to extract into the game: <https://github.com/dbuffington3/762-Map-Kit/tree/main/examples/river-village>

**Not yet**
• Arriving at the chosen entry point (not verified) and leaving the map (not tested)
• A new ambush map in game, and loading older saves with the added quest
• Loot, loading picture

Scripts and step-by-step instructions: <https://github.com/dbuffington3/762-Map-Kit>
Quest tooling used: <https://github.com/dbuffington3/762-Quest-Editor>
