# Lighting and presentation

Lighting should reveal the geometry and support the reference. Begin with
neutral, readable lighting, and match the reference's artistic lighting only
once geometry and materials are settled.

## Evaluate

- key light
- fill light
- rim light
- shadow direction
- shadow softness
- ambient occlusion
- contact shadows
- specular response
- background contrast
- exposure
- view transform

## Reading the reference's lighting

- **Key direction**: from which side forms are brightest, and where cast
  shadows fall.
- **Shadow softness**: a hard shadow edge means a small or distant source; a
  soft one means a large source. For a sun lamp this is `angle`; for area
  lamps, size.
- **Fill**: how dark the shadow side is relative to the lit side.
- **Rim**: a bright edge on the side away from the key means a light behind
  the subject.
- **Ambient**: the floor of brightness in the deepest shadows.
- **Contact shadows**: dark where the subject meets the ground; without them
  the subject floats.
- **Background**: its value and colour, and whether it lights the subject.

## Avoid

- crushed blacks that hide geometry
- blown highlights
- excessive bloom
- unnecessary depth of field
- distracting backgrounds
- dramatic lighting that obscures defects

If the reference uses dark materials, preserve visible separation between
adjacent dark surfaces. Lighting that makes a flaw disappear has hidden it,
not fixed it; `clay` and `multiview` renders ignore the project's lights
precisely so that flaws stay visible.

Keep colour management identical across everything you compare: same view
transform, same exposure.

## Checking lighting with the toolkit

- `render.py --mode comparison`, then change one light per iteration: key
  direction first, then key-to-fill ratio, then softness, then rim and
  background.
- `render.py --mode final` for the presentation render (Cycles, GPU when
  available). EEVEE and Cycles differ in shadows, reflections and indirect
  light, so confirm the look in `final` before calling the lighting done, and
  do not tune it only in `preview`.
- `preview`, `reference` and `final` add a neutral key and fill when the scene
  has no lights, and report it as `"lighting"` in the result. That is a working
  light, not a design.
- Presentation: a plain background that separates from the subject, a ground
  plane in the `Stage` collection when contact shadows matter, and a
  three-quarter view alongside the reference view.
