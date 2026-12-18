# Faces and hands: construction recipes

Faces and hands take most of the effort on a character, and the measurements
stop helping early: landmarks land within a pixel or two while the face still
reads wrong. These recipes give a construction for each part and the mistakes
that cost the most iterations. Everything marked *tried* was built and compared
against a reference with this toolkit.

## Contents

- [One style across the figure](#one-style-across-the-figure)
- [Placing parts from pixels](#placing-parts-from-pixels)
- [Face](#face)
  - [Side note: a faceted face from hand-placed vertices](#side-note-a-faceted-face-from-hand-placed-vertices)
- [Hands](#hands)

## One style across the figure

Decide the plane language once and build every part in it. Look at the parts
already built: how many sides do their cross-sections have, and at what angle
do their planes meet?

- A part made of four-sided boxes next to parts lofted from six- or
  eight-sided sections reads as a different, more **cubic** style, even at the
  right size and pose. Give small parts the same obtuse edges as the large
  ones: six or eight sides, tapered, with a chamfered end.
- Separate pieces with gaps between them read as an assembly. Overlap the
  pieces and start each one inside its neighbour, so the part reads as one mass
  that splits where the reference splits.
- A lit, uniformly coloured part looks flat next to painted ones. Paint each
  plane one tone by the way it faces.

Exit test: in a clay render, cover the part's label and ask whether it could
belong to the same figure as the torso.

## Placing parts from pixels

`px2world.py` turns pixels measured on a `crop.py --grid` sheet into positions
(options in [toolkit.md](toolkit.md#px2worldpy)).

1. After each rebuild, `px2world.py --landmarks all` lists, per landmark, the
   world-space `delta` that would put it on its measured pixel. Apply the delta
   to the config value that owns that feature.
2. For a part that is turned in space (a hand, a foot, a tilted hat), measure
   its outline in the part's own axes:
   `px2world.py a=336,750 b=357,772 --plane-point <origin> --plane-normal <axis> --local "<axis1>;<axis2>"`.
   The plane is the one the part bends in; `local` gives each point as offsets
   along the two axes, which are the numbers the build script takes.
3. Sizes: a feature `p` pixels wide is `p / 100 * units_per_100px` wide at that
   depth.

## Face

Order of work. Each step is done when its check passes in an image you opened.

1. **Head mass** from horizontal cross-section rows. Check: head silhouette and
   clay profile, before any feature exists.
2. **A surface function** for the head, such as `surface_y(x, z)`: the depth of
   the face surface at a point. Every fitted feature (lids, brows, lips,
   strokes) takes its depth from it plus a small offset. Check: no feature
   floats or sinks in the three-quarter view.
3. **Landmarks** for both pupils, brow inner and outer ends, nose tip, nostril
   wings, mouth corners, chin; weight 4 or more. Place the features, then use
   `px2world.py --landmarks all` until each is within its limit.
4. **Features**, in the constructions below.
5. **Expression**: compare a face crop at `--res 1536 --panel-size 768`. Read
   the emotion of the reference crop and of the render crop separately and
   write both down. They must be the same word.
6. **Paint**, last. Compare tones as numbers as well as by eye: take the median
   colour of the same small boxes (forehead, eye socket, cheek, nose tip, chin,
   under the chin) in the reference and in the render, and repaint the regions
   that differ most. Blender's Python reads both images with OpenImageIO and
   numpy in about twenty lines.

Constructions, all *tried* on a stylised character:

| Feature | Construction | What goes wrong |
|---|---|---|
| Nose | A separate small mesh of about 20 named vertices placed by hand (bridge, tip, underside, wings), mirrored across X, faces listed explicitly. Underside in a slightly darker skin tone; nostrils as two small triangles. | A bump in the head's grid reads as a strip. Large dark nostril planes read as an animal's nose. |
| Eyes | White, iris, pupil and glint as stacked flat discs, each a hair in front of the last; upper and lower lids as separate strips with thickness and a lash line. Iris radius near 6% of the head's width, pupil near half the iris. Read the opening off the gridded crop as points: both corners and four or five points along each lid, measured inside the lash line. Measure the pupil separately: it can sit a few pixels to one side of the opening's centre. | Lid openness and pupil size set the emotion more than anything else on the eye. An opening drawn from a formula comes out too even: the reference's lid peaks off-centre and its outer corner sits lower. The lash band and the corners turning round the ball make the eye read smaller than its numbers. |
| Brows | A strip through 4 or 5 stations. The height of the inner end is the expression control. | Level brows on a worried face. |
| Mouth | Stations across half the mouth: x, top and bottom of the upper lip, top and bottom of the lower lip. A closed mouth has upper-lip bottom equal to lower-lip top. The height of the corners against the centre sets the expression. | Teeth and a wide gap read as a grimace or as singing. Add teeth only where the reference shows them. |
| Lines, stubble, creases | Short strokes, each split into pieces no longer than about 2% of the head's width, every piece seated on the surface function. | One long flat stroke disappears under the curve of the face. |
| Glasses | Frame swept along its outline; lens faces with alpha near 0.05. Set `visible_shadow = False` on the glasses when the reference shows no frame shadows. | Frame shadows draw extra lines across the eyes. |
| Skin paint | A colour attribute multiplied into the base colour: blush as soft spots on cheeks, nose tip and ears; plane variation of about ±6%, evaluated once per face so each plane is one tone. The multipliers act on linear colour ([materials.md](materials.md#building-materials)). | Variation above about ±10% looks blotchy. Evaluated per corner it smears and the planes vanish. A shadow or blush sized as if it were a screen value barely shows. |

Smooth or faceted? Decide from the face crop before step 1.

- **Smooth with painted planes** (*tried*): shade the head smooth with a sharp
  angle near 30°, and let the paint carry the planes.
- **Faceted** (*tried*): designed facets need hand-placed vertices. A regular
  grid shaded flat gives many equal small facets, which reads as noise, not
  design (*tried, rejected*). The side note below is the construction that
  worked.

### Side note: a faceted face from hand-placed vertices

This applies to flat-shaded, faceted styles only. A smooth or subdivided face
is built from quad loops round the eyes and mouth, not from this. *Tried*
once: a chibi character with glasses, matched to a front-view reference.

The face is one flat-shaded mesh. Every vertex is named and placed by hand, a
constrained triangulation lists the triangles, and nose, lips and the eye and
mouth openings are outlines inside that triangulation, so every part shares its
edges with its neighbours. Steps 1 to 6 of the face order above still apply;
this replaces how the surface and the nose, lids and lips are built.

1. **Skull without features.** Keep the head mass from step 1 as a function
   with no bumps for brow, cheek or chin: `base_y(x, z)`.
2. **Vertices** as `(x, z, push)`: a point on the skull moved `push` towards
   the viewer, negative to sink it. Design the half with x >= 0 and mirror it.
   Put a vertex wherever two planes of the reference meet: down the centre
   line, two rows on the forehead, the brow ridge, round the socket (inner
   corner, lid crease, outer corner, bag), cheek, lips, chin, jaw. The build
   that worked used about 60 on the face, 23 on the nose and 12 round the eye
   opening. Run `px2world.py --surface --objects Head` on a grid of pixels
   once to get the pixel-to-(x, z) scale, then read positions off the gridded
   crop.
3. **Eye opening** vertices come from the eye's own frame, not from the skull,
   so the lid edge sits just proud of the ball all the way round.
4. **Outlines**: closed loops of vertex names, each with a material. `None`
   marks an opening. List every nose plane as its own outline (bridge, bulb,
   wing lobe, underside, nostril), then each lip, the eye opening and the
   mouth opening.
5. **Pinned edges**: pairs of names that must be a triangle edge, for creases
   that carry the design (brow ridge, lid crease, bag under the eye, the fold
   from nose wing to mouth corner, chin, jaw line).
6. **Triangulate** in wrap space, not in (x, z): `u = WRAP * angle`, `v = z`.
   The angle runs round the head in radians: 0 on the front centre line, 90°
   at the side, 180° at the back; for a face vertex it is
   `asin(|x| / half_width(z))`. `WRAP` is near the head's radius, so `u` is
   close to distance along the surface and the sides of the head stay spread
   out. A coarse grid of skull points at fixed angles and heights covers the
   sides and back and makes the domain a rectangle; a fan closes the top and
   the underside.

   ```python
   from mathutils import Vector
   from mathutils.geometry import delaunay_2d_cdt

   names = list(points)                               # points[name] = (x, y, z); uv[name] = (u, v)
   index = {n: i for i, n in enumerate(names)}
   loops = [[index[n] for n in loop] for loop, material in outlines]   # counter-clockwise in uv
   pins = [(index[a], index[b]) for a, b in pinned_edges]
   _, _, tris, from_vert, _, from_loop = delaunay_2d_cdt(
       [Vector(uv[n]) for n in names], pins, loops, 0, 1e-7)
   for tri, inside in zip(tris, from_loop):
       material = outlines[max(inside)][1] if inside else "skin"      # the later outline wins
       if material is not None:
           faces.append(([names[from_vert[i][0]] for i in tri], material))
   ```

   An output vertex with an empty `from_vert` entry is new: two outlines or
   pinned edges cross there. Raise an error that prints its position.
7. **Surface function** for brows, strokes and stubble reads the finished
   mesh: of the front triangles that contain (x, z), the frontmost, by
   barycentric weights.
8. **Closures**: walls and a back behind the mouth opening; a strip from each
   lid edge in to the ball, dark on the upper lid (the lash line) and light on
   the lower.
9. **Paint** one tone per plane from its normal: planes turned away from the
   viewer darker, steep undersides darker again. Tint whole planes by region
   (eye sockets, bulb and wings of the nose). Lay soft effects over the top
   per corner (blush, the shadow a hat casts on the forehead).

Done when, in a three-quarter clay render, each facet reads as a decision; a
`render.py --mode normals` render shows no flipped triangle; and the expression check
of step 5 passes.

What goes wrong, each seen in practice:

| Looks like | Cause | Fix |
|---|---|---|
| A dark chin and lower lip | The skull falls away below the mouth, so those planes face the floor | Raise `push` on the lower vertices, or the skull's lowest rows, until the chin plane is near vertical |
| A dark bar or an X under the nose | The tip is the lowest forward point, so everything below it is underside | Add a vertex under the tip that stands almost as far forward; keep the underside a light tone and the nostrils small |
| Two dark fangs between the eyes | A tint for sideways planes reached the nose bridge | Apply it to the bulb and wings only |
| The triangulation reports a crossing | An outline pokes through a pinned edge or another outline, such as a nostril through the edge of the underside | Move the vertex the error points at |

Not tried: a face that is not mirrored, a reference seen from the side, and
any style other than flat-shaded facets.

## Hands

`templates/components/hand.py` in this skill is a relaxed, loosely curled hand
(*tried*). Copy it into `src/components/` and call it once per side:

```python
from components import hand

obj, marks = hand.build("Hand_L", subject, wrist=(-0.37, -0.03, 0.44), side=-1, palm_len=0.10)
for name, at in marks.items():                    # hand_bottom, thumb_tip, knuckle_outer
    su.add_landmark(name + "_L", at, subject, parent=obj)
hand.paint_planes(obj, hand.frame(-1, hand.SPEC["turn_deg"], hand.SPEC["tilt_deg"])[1])
```

`palm_len` (wrist to knuckle row) scales everything; `spec={...}` overrides
entries of `hand.SPEC`. The values there are for a chunky stylised hand.

For a rig, `hand.joints(wrist, side, palm_len, spec)` returns the wrist, the
knuckle row and the joint positions along each finger and the thumb, from the
same numbers as the mesh; [rigging.md](rigging.md#weight-rules) weights the
hand from them.

How it is built, so it can be changed:

- **Axes**: `r` along the knuckle row from index to little finger, `n` out of
  the back of the hand, `d` down the hand. `turn_deg` and `tilt_deg` aim them.
- **Palm**: one loft through five stations with an irregular six-sided outline.
- **Fingers**: four tubes with upright-sided outlines, 1.18 finger spacings
  wide so neighbours merge and only a shallow groove shows. The root ring is
  shrunk to stay inside the palm. Three segments curl towards the palm, and a
  smaller closing ring chamfers the tip.
- **Ball of the thumb**: a short fat tube that fills the web between thumb and
  palm.
- **Thumb**: a tapered tube leaving the palm at the wrist on the index side.

Steps:

1. Decide which side of the hand the camera sees and set `turn_deg`. A hand
   hanging at the side shows its thumb edge: the fingers then stack in depth
   and the curl is in full view.
2. Add landmarks for the outer knuckle corner, the lowest point of the fingers
   and the thumb tip, and measure the outline as in
   [Placing parts from pixels](#placing-parts-from-pixels): plane through the
   wrist with the `r` axis as normal, `--local "<n axis>;<d axis>"`.
3. Fit in this order: `tilt_deg` and the palm stations to the back-of-hand
   outline; finger `angles` and `lengths` to the outer finger outline; thumb
   and ball-of-thumb points to the gap.
4. Compare a crop of each hand, then look from the side and from behind
   (`--mode detail --focus knuckle_outer_L --view orbit:-60:10`).

Done when the three landmarks are within their limits, the gap between thumb
and fingers has the reference's shape, and the hand reads as a hand from the
side and from behind.

What goes wrong, each seen in practice:

| Looks like | Cause | Fix |
|---|---|---|
| A comb | Fingers spread across the screen, or hexagonal outlines whose pointed sides leave deep grooves | Stack the fingers in depth for an edge-on hand; use the upright-sided outline |
| Cubes | Four-sided segments with square ends and gaps | Six or eight sides, taper, closing ring, overlap |
| A bracelet at the knuckles | Finger roots wider or thicker than the palm's end | Shrink the root ring (`root`) |
| A tall triangular gap from the cuff down | No ball of the thumb | Lengthen the `thenar` tube until the gap starts where the reference's does |
| A fist | Hidden fingers curl further than the front one and fill the gap | Lower `finger_curl` and the last angle |
| One sharp point at the bottom | All four fingers bend at the same place | Vary `finger_length` and `finger_drop` |

An open hand uses the same pieces with small angles. The component has no
setting for fanning the fingers apart, and that pose has not been tried: check
it from every side before trusting it.
