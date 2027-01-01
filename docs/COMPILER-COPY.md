# Secondary level compilers

The game's level compiler is inside `HLA.exe` (`HLA.exe -levelbuild <source>\ <out>\`). A stripped copy of the game
with the exe renamed compiles while other copies compile and while the game is running.

## Make them

Run once, after the kit has installed at least one map (so its ground and grass textures are in the game):

    pwsh scripts/make_compiler_copy.ps1 -Game "<game folder>" -Out D:\HL-compile\copies -Count 5

Then set `MAPKIT_COMPILERS=D:\HL-compile\copies` before `build_all.py`. Without it the kit compiles one map at a
time in the game folder. Make the copies again after patching `HLA.exe`, changing `settings.xml`, or adding new
ground or grass textures.

## How many copies to use

Start with two and add one at a time while the machine has room: stop when the processor stays near 90% or free
memory runs low. Each running compile took about 350 MB of memory here, and each copy about 250 MB of disk.
`--jobs` of `build_all.py` is the other dial: lighting and baking are the heavier work, so use more jobs than copies
(here, 32 threads: 9 jobs, 5 copies).

To add one more to an existing set, make `c<n+1>` by copying `c1` without its `Log` files and renaming its exe to
`mkc<n+1>.exe`. `build_all.py` looks for free copies each time it compiles, so a copy added during a run is used.

## Files a copy needs

| Path | What |
|---|---|
| `mkc<n>.exe` | `HLA.exe`, renamed; the name must not start with `HLA` |
| `*.dll` | `Lua52`, `libogg`, `libtheora`, `libtheoraplayer`, `libvorbis`, `sqlite3`, `steam_api` |
| `*.asi`, `*.ini` beside them | the memory stability plug-in, if installed |
| `settings.xml`, `Config.e6c`, `GameComplexity.e6c`, `AutoCamera.cfg`, `Autoexec`, `keys.cfg`, `lang.cfg` | settings; without `settings.xml` the exe opens E6Config instead of compiling |
| `Data/HardLife.zip`, `Data/lang.*.zip` | game data |
| `Data/Media/ground_*`, `Data/Media/plant_*` | ground and grass textures |
| `Log/` | empty; each copy needs its own, the compile script finds its log there |

About 250 MB each. Not needed: `Media.pack`, `Mods`, `Saves`, `RenderedItems` (the compiler writes an empty one), the other data archives.

## How the list was found, and its limits

Files were removed from a full copy one group at a time, recompiling a town map after each and comparing the
output sizes with the full copy's. A missing DLL shows as a Windows error box. The trimming used one map, so the
ground and grass textures are copied as a whole set. The small config files were kept without testing each one.
