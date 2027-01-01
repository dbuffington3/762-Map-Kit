# A low-poly vehicle from one photograph

The kit's box truck (`kit/urban_props_cars.py`, `box_truck`) reads a model from `MAPKIT_MODELS/box_truck/`
(`mesh.npz`, `texture.tga`); the kit's own is `models/box_truck/`. Without one, the game's civilian truck
stands in. Its texture is taken from a CC BY-SA 4.0 photograph (`models/box_truck/CREDIT.txt`), so the model
is shared under the same licence. The photograph itself is not in the repository.

    python -I scripts/vehicle_from_photo/build_truck.py <photo.jpg> <MAPKIT_MODELS>/box_truck

`build_truck.py` and `camera.json` are tied to one photograph (a Hino 338 box lorry, from Wikimedia Commons,
CC BY-SA 4.0): for another photo, solve the camera again with `solve_camera.py` and re-read the points. Credit the
photographer beside whatever you build from their picture.

## What was learned

- Image-to-3D (ComfyUI, Pixal3D) gave wavy panels, torn far sides and lumpy wheels: not clean enough for a vehicle.
- What worked: simple geometry built to the photograph's proportions, mirrored left and right, with the texture
  sampled from the photograph through a solved camera.
- Draw wheels face-on; sampling them from an angled photograph stretches the rim.
- Match the game's own vehicles for size: 870-960 triangles for small cars, 5,700-11,000 for trucks and jeeps,
  21,700 for the Unimog. This truck is about 3,100.
- Keep the cargo box short enough for the parking spots, and give it a closed invisible shell so that sight and
  bullets stop on it.
- Judge the shape on untextured and wireframe renders before working on textures.
