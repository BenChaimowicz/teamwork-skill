# Geometry construction and topology

Choose the construction method from the actual shape. Primitives are tools,
not a substitute for modeling: a complex object is rarely well represented by a
pile of individually transformed primitives.

## Contents

- [Choosing a technique](#choosing-a-technique)
- [When custom geometry is required](#when-custom-geometry-is-required)
- [Recipes with the template helpers](#recipes-with-the-template-helpers)
- [Mesh quality](#mesh-quality)
- [Organisation](#organisation)

## Choosing a technique

| Shape | Technique |
|---|---|
| Limbs, torsos, heads, bottles, anything describable as a stack of cross-sections | Cross-sectional lofting (`ring` + `loft`) |
| Rotationally symmetric forms: vases, wheels, knobs, columns | Lathe (`lathe`) |
| Constant cross-section along a path: mouldings, pipes, straps, rails | Profile extrusion, or a curve with a bevel profile |
| Faces, hoods, shells, panels with controlled curvature | Explicit surface grid of vertices and quads |
| Anything precise and irregular | Explicit vertex and face definitions, BMesh operations |
| Mirror-symmetric subjects | Model one half, mirror modifier, break symmetry late |
| Smooth organic surfaces from a coarse cage | Controlled subdivision (a low cage plus a subdivision modifier) |
| Cut-outs, recesses, panel openings | Boolean operations, then check the result's shading |
| Repetition | Array modifiers, radial repetition, instanced components |
| Rule-driven variation and scattering | Geometry Nodes, procedural deformation |
| A standard form that is slow to build well by script | Modify an existing base mesh, when one is available and permitted |

Other tools worth reaching for: parametric surfaces, curve-based construction,
custom bevel profiles, lattice and shrinkwrap deformation.

## When custom geometry is required

Build a custom mesh rather than assembling primitives when:

- the silhouette is important
- surface continuity matters
- the shape is organic
- the object has distinctive curvature
- primitive intersections are visibly artificial
- one feature flows continuously into another surface

The usual sign that primitives have run out is a clay render where every part
is recognisably a sphere, cylinder or box and the joints between them are hard
intersections. Tuning their scales will not fix that; rebuilding the form as
one surface will.

## Recipes with the template helpers

`src/scene_utils.py` in the project template provides these. They are ordinary
project code: extend them when a shape needs more.

**Loft through cross-sections.** Each ring is a list of points; all rings need
the same count. Moving one ring moves the silhouette at that height.

```python
import scene_utils as su

rings = [
    su.ring(0, 0.00, 0.00, 0.10, 0.09, n=16),            # ankle
    su.ring(0, 0.01, 0.25, 0.16, 0.15, n=16),            # calf, pushed back
    su.ring(0, 0.00, 0.48, 0.12, 0.12, n=16),            # knee
    su.ring(0, -0.02, 0.90, 0.20, 0.19, n=16, power=2.4)  # thigh, slightly squared
]
leg = su.loft("Leg", rings, subject)
```

`power` shapes the section: 2 is an ellipse, 4 a rounded box, below 2 pinches
toward a diamond. Rings need not be horizontal or centred: build them, then
transform the points, to bend a form. For an asymmetric section, write the
points out explicitly instead of using `ring`.

**Lathe a profile.**

```python
profile = [(0.0, 0.0), (0.30, 0.0), (0.34, 0.05), (0.22, 0.40), (0.26, 0.62), (0.0, 0.62)]
vase = su.lathe("Vase", profile, subject, segments=32)
```

A radius of 0 at an end closes it with a pole.

**Low cage, subdivided, mirrored.**

```python
obj = su.new_mesh_object("Head", verts, faces, subject, smooth=True)   # half, on +X
su.add_mirror(obj)
su.add_subsurf(obj, levels=2)
```

Keep the cage coarse enough that each vertex has a job. Add an edge loop where
the surface needs to turn sharply; two close loops hold an edge under
subdivision.

**Hard edges on smooth shading.**

```python
su.set_smooth(obj, True, sharp_angle=35)   # edges steeper than 35 degrees stay hard
su.add_bevel(obj, width=0.004, segments=2) # width in world units, proportional to the object
```

**Explicit surface grid.** For a face or a curved panel, compute a rows by
columns array of points from the measurements, then join neighbours into quads:

```python
verts = [point(u, v) for v in range(rows) for u in range(cols)]
faces = [(r*cols + c, r*cols + c + 1, (r+1)*cols + c + 1, (r+1)*cols + c)
         for r in range(rows - 1) for c in range(cols - 1)]
```

Face winding sets the normal: counter-clockwise when seen from outside. If a
part renders dark or inside-out, the winding is reversed; fix the order in the
source rather than recalculating normals afterwards.

## Mesh quality

Run `inspect_mesh.py` after each structural change and look at `clay`,
`wireframe` and `normals` renders. Check for:

- incorrect normals
- degenerate faces
- duplicate vertices
- accidental non-manifold geometry
- unintentional internal faces
- visible self-intersections
- z-fighting
- floating components
- excessively stretched polygons
- unwanted shading artifacts
- inconsistent mesh density

What the renders show:

| Symptom in a render | Usual cause |
|---|---|
| Dark or black patches in clay; colour jumps in `normals` | Flipped faces, or a mix of winding orders |
| Faceting on a surface meant to be smooth | Flat shading, or too few segments along the curve |
| Pinching and star-shaped highlights | Poles with many edges on a curved area; move them to flat regions |
| Dents and dark streaks on a curved surface | N-gons or long thin triangles |
| Shimmering, noisy patches | Two coplanar surfaces overlapping |
| Rounded-off corners after subdivision | Missing support loops near the edge |
| A visible seam down the middle | Mirror not merged: centre vertices are off X = 0 |

Do not weld, remesh or decimate automatically without understanding what it
does to the intended shape. Those operations are the fastest way to lose
deliberate edge flow and silhouette. Fix the cause in the construction.

Put density where the form changes and keep it sparse on broad simple surfaces.
Uniform density is rarely the right answer.

## Organisation

- Keep intentionally separate parts as separate objects.
- Give objects and collections meaningful names: `Head`, `Jacket_Collar`,
  `Wheel_FL`, never `Cube.004`.
- Keep important dimensions adjustable in `config.py`.
- Keep modifiers live (unapplied) in the editable `.blend` unless a later
  operation needs real geometry; `export.py` applies them on the way out.
