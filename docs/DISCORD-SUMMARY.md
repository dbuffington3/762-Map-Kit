**New maps in 7.62 Hard Life: it can be done** (retail HLA.exe)

We built an original shanty town (~100 buildings, three height levels, ramps), put it on the world map, travelled to it, loaded in and walked around.

**The recipe**
1. **Source files:** meshes as text `.x`, a collision copy, a walking grid with corner points (`marks.cp`), a few small config files
2. **Compile** with the compiler still inside the game: `HLA.exe -levelbuild <src>\ <out>\`
3. **Pack** as `<Name>.azp` + `_geom.mesh` + `_phys.mesh` into `Data\Media.pack`, textures (`.dds`) into `Data\Media`
4. **Define the sector:** `Data\WorldINI\Sectors\<Name>.ini` (world map position) and `.ini.places` (entry/exit and car spots)
5. **Register it in the quest script.** The script, not the engine, puts your squad on the map

**Gotchas**
• `.places` must end with `END` or the world map hangs
• No `ExitPlace` = crash on arrival
• No `LEVELCAMPHYS` box = black screen when the camera moves
• Fast turns only work where you place turn points

**Works:** own geometry and textures, enterable buildings, corner fast turns, world map square, minimap, four entry points, squad loads and moves

**Not yet**
• Arriving at the chosen entry point (not verified) and leaving the map (not tested)
• A proper script object for the new sector. The test borrows the Secret Sector's, so it breaks that quest. The clean version will likely need a new game
• NPCs, enemies, loot, quests

Scripts and step-by-step instructions: <https://github.com/dbuffington3/762-Map-Kit>
Quest tooling used: <https://github.com/dbuffington3/762-Quest-Editor>
