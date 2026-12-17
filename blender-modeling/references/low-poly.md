# Stylized and low-poly modeling

Low-poly is an artistic language, not merely a low polygon count.

## Which style is it?

Distinguish between these before building, because each implies different
geometry and shading:

- deliberate faceting
- simplified forms
- hand-painted textures
- retro game geometry
- flat-shaded surfaces
- stylized smooth geometry
- pixelated texture treatment

## Deliberate topology

Place geometry where it defines:

- silhouette changes
- important anatomical planes
- surface direction changes
- characteristic highlights
- intentional hard edges
- recognisable shape transitions

Use larger faces on broad simple surfaces and denser geometry around important
features. Do not distribute polygons uniformly without an artistic reason:
every vertex in a low-poly model is visible and should be placed, not
generated.

Build these meshes from explicit vertices and faces. That is the only way to
decide where each plane falls.

For a face, placing each vertex by hand and letting a constrained
triangulation list the triangles has been tried:
[faces-and-hands.md](faces-and-hands.md#side-note-a-faceted-face-from-hand-placed-vertices).

## Avoid indiscriminate decimation

Random decimation frequently destroys:

- facial identity
- expression
- silhouette
- intentional planes
- edge flow
- symmetry
- highlight placement

Use decimation only when the inspected result supports the intended style. A
decimate modifier on a high-poly mesh produces a low polygon count, not a
low-poly design.

## Faceted shading

Control:

- flat versus smooth shading
- face orientation
- triangle placement
- normal direction
- hard-edge placement
- local colour variation
- plane size

A randomly triangulated sphere is not a deliberately designed low-poly head.
With flat shading, the diagonal of every quad is visible: triangulate
deliberately so the split follows the form, and keep it mirrored on symmetric
subjects.

## Stylized coloration

Consider:

- per-face colours
- vertex colours and colour attributes
- painted UV textures
- subtle hue shifts
- localized saturation
- painted ambient occlusion
- intentional colour blocking
- controlled texture resolution

Do not assume a single uniform material reproduces a hand-painted reference.
Per-face colour is easy to script: one material per colour block, or a colour
attribute read by the shader, with slight hue and value shifts between
neighbouring faces to keep planes legible.

## Checking low-poly work with the toolkit

- `render.py --mode clay` with flat shading shows the plane design directly.
  Each facet should read as a decision.
- `render.py --mode wireframe` shows triangle placement; check that diagonals
  follow the form and mirror correctly.
- `silhouette.py` matters more here than anywhere: with so few polygons the
  outline is most of the design.
- `inspect_mesh.py` reports triangle totals when a budget was given, and
  `shading` per object so an accidentally smooth-shaded part is caught.
- Colour management: use the `Standard` view transform for flat and painted
  styles so authored colours come out as authored.
