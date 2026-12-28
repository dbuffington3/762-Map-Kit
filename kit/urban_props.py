"""Plaza, garden, cafe, market and facade props for the town maps.

urban_prefabs.py imports every urban_props*.py at its end, so nothing else is needed: everything here is then in
kit.assets.ASSETS and layout files can name it.  Importing this also swaps the old pitched-roof kiosk, market_stall and fit_booth for single-slope ones (see replace_huts).

Modules: urban_props_shapes (turned and extruded shapes), urban_textures_props (textures), urban_props_game
(models read from your copy of the game), urban_props_plaza, urban_props_market, urban_props_street.
"""
import assets
import urban_textures_props               # noqa: F401  (registers the textures)
import urban_props_game
import urban_props_market
import urban_props_plaza
import urban_props_street

CATALOGUE = {
    'plaza': urban_props_plaza.PLAZA,
    'planting': urban_props_plaza.PLANTING,
    'seating and cafe': urban_props_plaza.SEATING,
    'market': urban_props_market.MARKET,
    'street': urban_props_street.STREET,
    'facades': urban_props_street.FACADE,
    "game's own": list(urban_props_game.PROPS.values()),
}
PROPS = {f.__name__: f for group in CATALOGUE.values() for f in group}
_clash = sorted(n for n, f in PROPS.items() if n in assets.ASSETS and assets.ASSETS[n] is not f
                and not n.startswith('game_'))
assert not _clash, 'props with the names of existing assets: %s' % _clash
assets.CATALOGUE.update(CATALOGUE)
assets.ASSETS.update(PROPS)

