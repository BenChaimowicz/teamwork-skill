# Materials and textures

Analyse materials independently from geometry, and only after the geometry
reads correctly in clay. A material cannot rescue a wrong form, and a busy one
hides it from you.

## Per material, determine

- base colour
- colour variation
- roughness
- metallic response
- specular intensity
- surface texture
- pattern scale
- subsurface behaviour, when relevant
- transparency
- emission
- reflection characteristics

## Reading colour from a reference

Separate the material's intrinsic colour from the lighting on it. Do not
sample a shadowed pixel and call it the base colour: sample a mid-lit area
facing the light, away from highlights, and cross-check against a second area.

Account for colour management. Colours picked from an image are
display-referred (sRGB); Blender's colour inputs are scene-linear. Convert
before assigning:

```python
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

base = tuple(srgb_to_linear(v / 255) for v in (212, 96, 48))
```

The view transform changes the result as much as the material does:
`Standard` shows authored colours as authored and suits flat, stylized and
painted references; `AgX` and `Filmic` compress highlights and desaturate, and
suit physically lit, photographic references. Set it once in `config.py` and
keep it the same across every comparison.

## Building materials

Use an appropriate combination of:

- principled materials
- procedural textures
- UV-mapped textures
- colour attributes
- painted textures
- normal maps
- roughness maps
- bump maps
- stylized shader networks

Put colours on shader node inputs, finding nodes by type
(`n.type == "BSDF_PRINCIPLED"`); `material.diffuse_color` only affects solid
viewports. Keep material values in `config.MATERIALS` so they can be tuned
without touching geometry code.

A colour attribute multiplied into the base colour multiplies linear colour.
A multiplier of 0.5 shows only about a quarter darker on screen. To take a
region down to a fraction `f` of its screen value, multiply by about
`f ** 2.2`: 0.22 for half.

Wire that multiply so an exporter can read it: a Color Attribute node into
input A of a Mix node (Color, Multiply, Factor 1) with the base colour as the
constant on input B, into Base Color. The glTF exporter writes this as base
colour times vertex colour. A base colour computed any other way (an Attribute
node through Vector Math was tried) exports as a white material; `export.py`
names materials that came back white. The template's
`materials.principled(..., paint="Col")` builds this wiring. For Godot see the
import note in [rigging.md](rigging.md#godot), which applies to unrigged
painted models too.

## Restraint

- Avoid excessive procedural noise.
- Surface imperfections need an appropriate scale and intensity: too large or
  too strong reads as a different material.
- Do not use complex materials to conceal poor geometry.
- Return to `clay` periodically to confirm the underlying model still holds.

## Checking materials with the toolkit

- `render.py --mode comparison` for overall colour and value, then
  `--crop` per material region.
- Judge base colour first, then roughness and specular response from how
  highlights look, then variation. Change one property per iteration so its
  effect is attributable.
- `compare.py --previous reference` shows what the last material change did.
- Check under the project's lighting and once under neutral lighting; a
  material that only matches under one light setup is compensating for it.
- Adjacent dark materials must stay separable. If two dark surfaces merge in
  the render where the reference keeps them distinct, adjust value or roughness
  before adding light.
