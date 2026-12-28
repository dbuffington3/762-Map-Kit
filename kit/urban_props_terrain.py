"""Loads kit/urban_terrain.py wherever the urban prefabs are used: urban_prefabs imports every urban_props*
module, so a layout with relief, water or rails builds with build.py, urban_check.py and urban_make_map.py."""
from urban_terrain import PIECES as PROPS      # noqa: F401
