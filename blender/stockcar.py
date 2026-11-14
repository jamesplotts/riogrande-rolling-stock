"""Builds the D&RGW stock cars from their folio diagrams (D&RGW Freight Car and Caboose Folio),
for Railroader:

    blender -b -P stockcar.py -- <out_dir> [single|double]

single: the 39000-39099 stock cars (built 1937, F-65, page 61): 39'-5" over end sills, 41'-0"
    over the roof, 9'-6" over the eaves, 8'-9 3/8" over the side sills, top of floor 3'-8 3/4",
    eaves 12'-11", 13'-4" overall, door opening 5'-0" x 8'-1", slatted ends with V braces.
double: the 36000-36099 double deck stock cars (built 1939-40, F-60, page 58): 37'-0 5/8" over
    end sills, 39'-0 1/4" over the roof, 9'-8 1/4" over the eaves, 9'-0 1/2" over the side sills,
    top of floor 3'-5 5/8", top deck 8'-4 3/8", eaves 12'-5 5/16", 13'-5" overall, doors 5'-0"
    wide, 3'-10" (lower) and 3'-5 3/4" (upper) high, Murphy two-piece (corrugated steel) ends.

Metres, +Y forward (the B end, with the hand brake), +Z up, rail top at z = 0, the car centred
on its origin. The side posts, braces and lettering boards are placed as scaled off each side
view (the cars are symmetrical about their middles), the end details off the end views. Writes
stockcar.obj or stockcar-double.obj with a material per paint area (paint_body, roof, frame),
and preview renders.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[0]
VARIANT = ARGS[1] if len(ARGS) > 1 else "single"
os.makedirs(OUT, exist_ok=True)

FT, IN = 0.3048, 0.0254
SLAT, PITCH = 0.115, 0.155  # slat depth and spacing up the side
POST_W = 0.13
CARS = {
    "single": dict(
        end_sill=39 * FT + 5 * IN, roof_len=41 * FT, eaves=9.5 * FT, sills=8 * FT + 9.375 * IN,
        floor=3 * FT + 8.75 * IN, eave=12 * FT + 11 * IN, top=13 * FT + 4 * IN, plate=3.50,
        deck=None, doors=[(3 * FT + 8.75 * IN, 3 * FT + 8.75 * IN + 8 * FT + 1 * IN)],
        trucks=(29 * FT + 4.75 * IN) / 2, out=0.0,
        # Each side of the middle: the door posts, two more, the corners. Braces: (top y, bottom y)
        # on the +Y half; the -Y half mirrors them. Lettering boards on the +X side (y0, y1, z0,
        # z1); the -X side has them mirrored end for end.
        posts=[0.79, 2.65, 4.48, 5.93], braces=[(2.65, 0.79), (4.48, 2.65), (4.48, 5.93)],
        boards=[(-4.56, -1.38, 1.91, 2.25), (-3.73, -2.25, 1.54, 1.71), (2.58, 5.23, 2.68, 3.05)],
        grabs=(-5.75, -5.15, (1.5, 1.9)), ladder=(5.40, 5.82), brake=(None, 2.60), steel_ends=False),
    "double": dict(
        end_sill=37 * FT + 0.625 * IN, roof_len=39 * FT + 0.25 * IN, eaves=9 * FT + 8.25 * IN,
        sills=9 * FT + 0.5 * IN, floor=3 * FT + 5.625 * IN, eave=12 * FT + 5.3125 * IN,
        top=13 * FT + 5 * IN, plate=3.62, deck=8 * FT + 4.375 * IN,
        doors=[(3 * FT + 5.625 * IN, 3 * FT + 5.625 * IN + 3 * FT + 10 * IN),
               (8 * FT + 4.375 * IN, 8 * FT + 4.375 * IN + 3 * FT + 5.75 * IN)],
        trucks=(27 * FT + 3 * IN) / 2, out=0.04,
        posts=[0.80, 2.52, 4.22, 5.60], braces=[(2.52, 0.80), (4.22, 2.52), (4.22, 5.60)],
        boards=[(-4.41, -1.30, 1.97, 2.29), (-3.61, -2.10, 1.59, 1.81), (2.46, 4.89, 2.69, 3.02)],
        grabs=(-5.40, -4.75, (1.51, 1.84)), ladder=(4.96, 5.44), brake=(None, 2.80), steel_ends=True),
}
C = CARS[VARIANT]
HALF = C["end_sill"] / 2
ROOF_HALF_LEN = C["roof_len"] / 2
EAVE_HALF = C["eaves"] / 2
SILL_HALF = C["sills"] / 2
FLOOR, EAVE, TOP, PLATE = C["floor"], C["eave"], C["top"], C["plate"]
DOOR_HALF = 2.5 * FT  # the openings, 5'-0" wide
O = C["out"]          # the double deck car is that much wider over its sides
# The coupler's pulling face this far past the end sill (the game draws the coupler out from
# there), as set in game. The pocket it rides in reaches a little beyond.
COUPLER = HALF + 0.09
SLAT_PLANE = (1.27 + O, 1.32 + O)   # slats, just inside the posts
POST_PLANE = (1.30 + O, 1.40 + O)   # posts and braces, outside the slats
BOARD_PLANE = (1.40 + O, 1.43 + O)  # lettering boards, outermost
DOOR_PLANE = (1.40 + O, 1.45 + O)   # the sliding doors, over the openings
POSTS, BRACES, BOARDS = C["posts"], C["braces"], C["boards"]

parts = {"paint_body": [], "roof": [], "frame": []}


def box(mat, x0, x1, y0, y1, z0, z1):
    me = bpy.data.meshes.new("b")
    vs = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(vs, [], fs)
    ob = bpy.data.objects.new("b", me)
    bpy.context.collection.objects.link(ob)
    parts[mat].append(ob)
    return ob


def beam_yz(mat, x0, x1, a, b, width):
    """A beam in the car's side plane from a = (y, z) to b = (y, z), `width` across."""
    d = Vector((b[0] - a[0], b[1] - a[1]))
    n = Vector((-d.y, d.x)).normalized() * (width / 2)
    corners = [Vector(a) + n, Vector(b) + n, Vector(b) - n, Vector(a) - n]
    me = bpy.data.meshes.new("beam")
    vs = [(x, c.x, c.y) for x in (x0, x1) for c in corners]
    fs = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    me.from_pydata(vs, [], fs)
    ob = bpy.data.objects.new("beam", me)
    bpy.context.collection.objects.link(ob)
    parts[mat].append(ob)


def beam_xz(mat, y0, y1, a, b, width):
    """A beam in an end's plane from a = (x, z) to b = (x, z)."""
    d = Vector((b[0] - a[0], b[1] - a[1]))
    n = Vector((-d.y, d.x)).normalized() * (width / 2)
    corners = [Vector(a) + n, Vector(b) + n, Vector(b) - n, Vector(a) - n]
    me = bpy.data.meshes.new("beam")
    vs = [(c.x, y, c.y) for y in (y0, y1) for c in corners]
    fs = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    me.from_pydata(vs, [], fs)
    ob = bpy.data.objects.new("beam", me)
    bpy.context.collection.objects.link(ob)
    parts[mat].append(ob)


def slat_levels(z0, z1):
    z = z0 + 0.02
    while z + SLAT <= z1:
        yield z, z + SLAT
        z += PITCH


def underframe():
    # Side and end sills, the floor, the centre sill and the body bolsters (on the trucks'
    # bolsters, 0.99 m on the game's Andrews trucks and 1.01 m on its Bettendorfs).
    for s in (1, -1):
        box("frame", *sorted((s * (SILL_HALF - 0.12), s * SILL_HALF)), -HALF, HALF, 0.86, FLOOR)
        box("frame", -SILL_HALF - 0.02, SILL_HALF + 0.02, *sorted((s * (HALF - 0.08), s * HALF)), 0.85, FLOOR)
        box("frame", -1.2, 1.2, s * C["trucks"] - 0.2, s * C["trucks"] + 0.2, 1.0, FLOOR - 0.05)
    box("frame", -SILL_HALF + 0.12, SILL_HALF - 0.12, -HALF + 0.08, HALF - 0.08, FLOOR - 0.07, FLOOR)
    box("frame", -0.22, 0.22, -HALF, HALF, 0.74, FLOOR - 0.07)
    # At each end the coupler's pocket, a box on the centre sill that its shank slides into, and
    # the striker casting on the end sill round it.
    for s in (1, -1):
        box("frame", -0.19, 0.19, *sorted((s * (HALF - 0.40), s * (COUPLER + 0.13))), 0.74, 1.17)
        box("frame", -0.36, 0.36, *sorted((s * HALF, s * (HALF + 0.07))), 0.70, 1.20)
    if C["deck"]:
        # The permanent upper deck, seen through the slats.
        box("frame", -SLAT_PLANE[0], SLAT_PLANE[0], -HALF + 0.1, HALF - 0.1, C["deck"] - 0.06, C["deck"])


def side(s):
    """One side: s = +1 the +X side, -1 the -X side."""
    def x(plane):
        a, b = plane
        return sorted((s * a, s * b))
    # Slats between the corner posts, gapped at the door openings.
    doors = C["doors"]
    for z0, z1 in slat_levels(FLOOR, PLATE):
        open_here = any(d0 <= z0 and z1 <= d1 for d0, d1 in doors)
        if open_here:
            box("paint_body", *x(SLAT_PLANE), -HALF + 0.08, -DOOR_HALF, z0, z1)
            box("paint_body", *x(SLAT_PLANE), DOOR_HALF, HALF - 0.08, z0, z1)
        else:
            box("paint_body", *x(SLAT_PLANE), -HALF + 0.08, HALF - 0.08, z0, z1)
    # Side plate and the solid fascia up to the eaves.
    box("paint_body", *x((SLAT_PLANE[0], POST_PLANE[1])), -HALF, HALF, PLATE, PLATE + 0.12)
    box("paint_body", *x((POST_PLANE[0], POST_PLANE[1] - 0.02)), -HALF, HALF, PLATE + 0.12, EAVE - 0.02)
    # Posts, from the side sill to the plate.
    for p in POSTS:
        for sign in (1, -1):
            w = 0.10 if p < 1 else POST_W
            y = sign * p
            box("paint_body", *x(POST_PLANE), y - w / 2, y + w / 2, 0.88, PLATE + 0.05)
    # Diagonal braces.
    for top, bottom in BRACES:
        for sign in (1, -1):
            beam_yz("paint_body", *x(POST_PLANE), (sign * top, PLATE - 0.05), (sign * bottom, FLOOR - 0.05), POST_W)
    # Lettering boards (mirrored end for end on the -X side).
    for y0, y1, z0, z1 in BOARDS:
        if s < 0:
            y0, y1 = -y1, -y0
        box("paint_body", *x(BOARD_PLANE), y0, y1, z0, z1)
    # The sliding doors, closed over their openings: a frame round slats, each hung from a track.
    dx = x(DOOR_PLANE)
    for d0, d1 in doors:
        box("paint_body", *dx, -DOOR_HALF - 0.06, -DOOR_HALF + 0.06, d0, d1)
        box("paint_body", *dx, DOOR_HALF - 0.06, DOOR_HALF + 0.06, d0, d1)
        box("paint_body", *dx, -DOOR_HALF, DOOR_HALF, d1 - 0.10, d1)
        box("paint_body", *dx, -DOOR_HALF, DOOR_HALF, d0, d0 + 0.10)
        for z0, z1 in slat_levels(d0 + 0.10, d1 - 0.10):
            box("paint_body", *x((DOOR_PLANE[0] + 0.01, DOOR_PLANE[1] - 0.01)), -DOOR_HALF, DOOR_HALF, z0, z1)
        box("frame", *x((DOOR_PLANE[0], DOOR_PLANE[1] + 0.02)), -DOOR_HALF - 0.2, DOOR_HALF + 1.7, d1 + 0.02, d1 + 0.08)
    # Grab irons at the A end, a ladder at the B end.
    gx = x((POST_PLANE[1], POST_PLANE[1] + 0.06))
    g0, g1, gz = C["grabs"]
    for z in gz:
        box("frame", *gx, g0, g1, z, z + 0.03)
    l0, l1 = C["ladder"]
    for yy in (l0, l1):
        box("frame", *gx, yy, yy + 0.04, 0.95, PLATE + 0.05)
    for z in [1.2 + 0.4 * i for i in range(int((PLATE - 1.2) / 0.4) + 1)]:
        box("frame", *gx, l0, l1 + 0.04, z, z + 0.03)


def gable(s):
    """The triangle closing an end under the roof: two triangles each side of the centreline on
    the outside face and two on the inside, and the faces between them along the slopes and the
    foot."""
    ridge = TOP - 0.07
    foot = EAVE - 0.06                      # down behind the end's top board
    out, inn = s * HALF, s * (HALF - 0.06)
    # The roof's slope runs from (EAVE_HALF, EAVE - 0.01) to (0, ridge); keep to that line.
    rise = ridge - (EAVE - 0.01)
    def slope_x(z):
        return EAVE_HALF * (1 - (z - (EAVE - 0.01)) / rise)
    xf = slope_x(foot) if foot > EAVE - 0.01 else EAVE_HALF
    pts = [(-xf, foot), (0.0, foot), (xf, foot), (0.0, ridge)]  # left foot, centre foot, right foot, apex
    vs = [(x, out, z) for x, z in pts] + [(x, inn, z) for x, z in pts]
    fs = [(0, 1, 3), (1, 2, 3),            # outside, each side of the centreline
          (4, 7, 5), (5, 7, 6),            # inside
          (0, 3, 7, 4), (3, 2, 6, 7),      # along the slopes
          (0, 4, 5, 1), (1, 5, 6, 2)]      # the foot
    if s < 0:
        fs = [tuple(reversed(f)) for f in fs]
    me = bpy.data.meshes.new("gable")
    me.from_pydata(vs, [], fs)
    ob = bpy.data.objects.new("gable", me)
    bpy.context.collection.objects.link(ob)
    parts["paint_body"].append(ob)


def end(s):
    """One end: s = +1 the B end (+Y), -1 the A end."""
    def y(a, b):
        return sorted((s * a, s * b))
    corner = SLAT_PLANE[1] + 0.01
    if C["steel_ends"]:
        # Murphy two-piece steel end: a plate pressed with horizontal corrugations.
        box("paint_body", -POST_PLANE[1], POST_PLANE[1], *y(HALF - 0.06, HALF - 0.02), FLOOR - 0.1, EAVE - 0.02)
        z = FLOOR + 0.08
        while z < PLATE - 0.05:
            box("paint_body", -POST_PLANE[1] + 0.12, POST_PLANE[1] - 0.12, *y(HALF - 0.02, HALF + 0.02), z, z + 0.09)
            z += 0.19
        for xx in (-corner, corner):
            box("paint_body", xx - 0.08, xx + 0.08, *y(HALF - 0.02, HALF + 0.04), 0.88, PLATE + 0.05)
    else:
        for z0, z1 in slat_levels(FLOOR, PLATE):
            box("paint_body", -SLAT_PLANE[0], SLAT_PLANE[0], *y(HALF - 0.06, HALF - 0.02), z0, z1)
        box("paint_body", -POST_PLANE[1], POST_PLANE[1], *y(HALF - 0.08, HALF), PLATE, EAVE - 0.02)
        # Corner and centre posts, and the V braces from the top corners to the centre posts' feet.
        for xx in (-corner, corner, -0.40, 0.40):
            box("paint_body", xx - 0.08, xx + 0.08, *y(HALF - 0.02, HALF + 0.06), 0.88, PLATE + 0.05)
        for sign in (1, -1):
            beam_xz("paint_body", *y(HALF - 0.02, HALF + 0.06), (sign * 1.22, PLATE - 0.05), (sign * 0.42, FLOOR - 0.05), POST_W)
    # The gable: a solid triangle from the end's top up to the roof's ridge, its top edges along
    # the roof's slopes (set into the roof a little, so no light shows between them).
    gable(s)
    if s > 0:
        # Hand brake: staff, wheel and step, toward the -X side of the B end. The wheel (a rim,
        # hub and six spokes) sits on the end below the eaves.
        r = 0.27
        cx, cz = -0.64, EAVE - r - 0.12
        y0, y1 = HALF + 0.14, HALF + 0.18
        box("frame", -0.66, -0.62, HALF + 0.10, HALF + 0.14, 1.0, cz)
        bpy.ops.mesh.primitive_torus_add(location=(cx, (y0 + y1) / 2, cz), rotation=(math.pi / 2, 0, 0),
                                         major_radius=r, minor_radius=0.02, major_segments=24, minor_segments=6)
        parts["frame"].append(bpy.context.active_object)
        box("frame", cx - 0.045, cx + 0.045, y0 - 0.01, y1 + 0.01, cz - 0.045, cz + 0.045)
        for k in range(6):
            a = math.pi / 6 + k * math.pi / 3
            beam_xz("frame", y0, y1, (cx, cz), (cx + r * math.cos(a), cz + r * math.sin(a)), 0.025)
        step = C["brake"][1]
        box("frame", -0.95, -0.35, HALF + 0.06, HALF + 0.30, step, step + 0.04)


def roof():
    # Murphy pressed-steel roof: two pitched panels with seams across, and the running board.
    ridge = TOP - 0.07
    for sign in (1, -1):
        beam_xz("roof", -ROOF_HALF_LEN, ROOF_HALF_LEN, (sign * EAVE_HALF, EAVE - 0.01), (0.0, ridge), 0.03)
    n = 14
    for i in range(1, n):
        yy = -ROOF_HALF_LEN + 2 * ROOF_HALF_LEN * i / n
        for sign in (1, -1):
            beam_xz("roof", yy - 0.025, yy + 0.025, (sign * EAVE_HALF, EAVE + 0.01), (0.0, ridge + 0.02), 0.03)
    box("roof", -0.33, 0.33, -ROOF_HALF_LEN, ROOF_HALF_LEN, ridge, TOP)


def join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = name
    return ob


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    underframe()
    side(1)
    side(-1)
    end(1)
    end(-1)
    roof()
    mats = {}
    for name, obs in parts.items():
        m = bpy.data.materials.new(name)
        mats[name] = m
        for ob in obs:
            ob.data.materials.clear()
            ob.data.materials.append(m)
    car = join([ob for obs in parts.values() for ob in obs], "stockcar")
    bpy.ops.object.select_all(action="DESELECT")
    car.select_set(True)
    bpy.context.view_layer.objects.active = car
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    lo = Vector([min(v.co[i] for v in car.data.vertices) for i in range(3)])
    hi = Vector([max(v.co[i] for v in car.data.vertices) for i in range(3)])
    print("CAR length", round(hi.y - lo.y, 3), "width", round(hi.x - lo.x, 3), "height", round(hi.z, 3),
          "tris", sum(len(p.vertices) - 2 for p in car.data.polygons))
    name = "stockcar" if VARIANT == "single" else "stockcar-double"
    bpy.ops.wm.obj_export(filepath=os.path.join(OUT, name + ".obj"), export_selected_objects=True,
                          export_materials=True, export_uv=False, export_normals=True,
                          forward_axis="Y", up_axis="Z", export_triangulated_mesh=True, apply_transform=False)
    return car


def preview(car):
    colours = {"paint_body": (0.03, 0.03, 0.03), "roof": (0.02, 0.02, 0.02), "frame": (0.015, 0.015, 0.015)}
    for m in car.data.materials:
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*colours[m.name], 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.78, 0.84, 0.92, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.4
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(60))
    sun.data.energy = 4
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x, s.render.resolution_y = 1800, 900
    for name, loc, target in (("side", (20, 0, 2.2), (0, 0, 2.2)), ("q", (11, 13, 5), (0, 1, 2.0)),
                              ("bend", (4, 12, 3), (0, 6, 2.3))):
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        cam.data.lens = 40
        bpy.context.collection.objects.link(cam)
        cam.location = loc
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        s.camera = cam
        s.render.filepath = os.path.join(OUT, VARIANT + "-" + name + ".png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    preview(build())
