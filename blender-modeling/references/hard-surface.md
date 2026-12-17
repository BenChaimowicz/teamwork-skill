# Hard-surface modeling

For mechanical objects, furniture, architecture and manufactured assets,
analyse how the thing is constructed before creating geometry. Manufactured
objects look right when they could plausibly be made.

## Analyse the construction

Identify:

- primary profiles
- manufacturing logic (cast, machined, folded sheet, moulded, turned, assembled)
- wall thickness
- repeating components
- panel boundaries
- fasteners
- edge radii
- recesses
- cutouts
- assembly relationships: what attaches to what, and how

## Techniques

- profile-based modeling
- extrusion
- controlled bevels
- symmetry
- arrays
- boolean operations
- radial repetition
- consistent dimensional constraints

Turned parts are lathes; extruded sections are profiles swept along a path;
sheet parts are surfaces with a solidify modifier for wall thickness; panel
gaps are real recesses, not painted lines, when they catch light in the
reference.

## Edges

Avoid perfectly sharp edges where the reference shows edge highlights. Nearly
every manufactured edge has a radius, and that thin highlight is much of what
makes a render read as a real object.

Bevel widths should be proportional to the object's scale. A bevel that suits a
phone is invisible on a building and absurd on a watch screw. Keep widths in
`config.py` so a family of parts shares them.

Under subdivision, hold an edge with support loops rather than creasing
everything; under plain smooth shading, use a bevel modifier with an angle
limit plus sharp-angle shading (`set_smooth(obj, True, sharp_angle=...)`).

## Repetition and restraint

Build a repeated component once and reuse it (instances, arrays, radial
copies), so every bolt, slat or spoke is identical and one edit fixes all of
them.

Do not add surface detail merely to look complex. Greebles that the reference
does not show, or that have no function, read as noise.

## Checking hard-surface work with the toolkit

- `inspect_mesh.py` after every boolean: booleans leave n-gons, slivers,
  duplicate vertices and non-manifold edges. Coplanar overlaps between parts
  are reported as z-fighting risks.
- `render.py --mode clay` shows whether bevels catch light; `--mode normals`
  exposes shading breaks around cutouts; `--mode wireframe --cage` shows the
  control mesh.
- `render.py --mode ids` confirms that parts which should be separate objects
  are, and that repeated parts are consistent.
- Orthographic `--view front|right|top` renders are the hard-surface
  equivalent of a blueprint check: parallel edges must stay parallel, spacing
  must be even, concentric things must be concentric.
- Landmarks: corners, hole centres, axle centres, panel-line intersections.
  Proportions: wheelbase to length, seat height to overall height, and other
  ratios that define the design.
