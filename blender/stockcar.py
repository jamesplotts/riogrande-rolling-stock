"""Builds detailed, prototypical D&RGW stock cars from their folio diagrams
(D&RGW Freight Car and Caboose Folio) for Railroader:

    blender -b -P stockcar.py -- <out_dir> [single|double] [--tex-dir <dir>] [--no-preview]

single: D&RGW 39000-39099 single-deck 40 ft stock cars (built 1937, diagram F-65):
    39'-5" over end sills, 41'-0" over roof, 9'-6" over eaves, 8'-9 3/8" over side sills,
    top of floor 3'-8 3/4", eaves 12'-11", 13'-4" overall, door opening 5'-0" x 8'-1",
    slatted sides with outside Pratt/Howe truss framing, V-braced slatted wood ends,
    sliding Z-braced slatted doors with top roller hangers & hardware, Murphy raised-panel
    steel roof with 3-plank running board & lateral walkways, full AAR safety appliances,
    geared vertical-wheel hand brake, retainer valve, uncoupling levers, poling pockets,
    and planked timber interior floor.

double: D&RGW 36000-36099 double-deck stock cars (built 1939-40, diagram F-60):
    37'-0 5/8" over end sills, 39'-0 1/4" over roof, 9'-8 1/4" over eaves, 9'-0 1/2" over
    side sills, top of floor 3'-5 5/8", upper deck 8'-4 3/8", eaves 12'-5 5/16", 13'-5"
    overall, upper & lower 5'-0" sliding doors with independent tracks & roller hangers,
    Murphy two-piece Dreadnought corrugated steel ends, planked permanent upper deck, and
    matching full underframe, roof, and safety appliance detailing.

Coordinate system: metres, +Y forward (B-end with hand brake), +Z up, rail top z = 0,
car centred on origin. Exports triangulated Wavefront OBJ with UVs, split/smooth normals,
and 4 materials (paint_body, roof, frame, wood_floor), plus multi-angle preview renders.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[0]
VARIANT = "single"
TEX_DIR = None
DO_PREVIEW = True

i = 1
while i < len(ARGS):
    if ARGS[i] in ("single", "double"):
        VARIANT = ARGS[i]
    elif ARGS[i] == "--tex-dir" and i + 1 < len(ARGS):
        TEX_DIR = ARGS[i + 1]
        i += 1
    elif ARGS[i] == "--no-preview":
        DO_PREVIEW = False
    i += 1

os.makedirs(OUT, exist_ok=True)

FT, IN = 0.3048, 0.0254
SLAT, PITCH = 0.115, 0.155
POST_W = 0.13

CARS = {
    "single": dict(
        end_sill=39 * FT + 5 * IN, roof_len=41 * FT, eaves=9.5 * FT, sills=8 * FT + 9.375 * IN,
        floor=3 * FT + 8.75 * IN, eave=12 * FT + 11 * IN, top=13 * FT + 4 * IN, plate=3.50,
        deck=None, doors=[(3 * FT + 8.75 * IN, 3 * FT + 8.75 * IN + 8 * FT + 1 * IN)],
        trucks=(29 * FT + 4.75 * IN) / 2, out=0.0,
        posts=[0.79, 2.65, 4.48, 5.93], braces=[(2.65, 0.79), (4.48, 2.65), (4.48, 5.93)],
        boards=[(-4.56, -1.38, 1.91, 2.25), (-3.73, -2.25, 1.54, 1.71), (2.58, 5.23, 2.68, 3.05)],
        grabs=(-5.75, -5.15, (1.42, 1.85)), ladder=(5.38, 5.80), brake=(None, 2.60),
        steel_ends=False, crossbearers=(1.85,), crossties=(0.78, 3.15), roof_bays=12,
    ),
    "double": dict(
        end_sill=37 * FT + 0.625 * IN, roof_len=39 * FT + 0.25 * IN, eaves=9 * FT + 8.25 * IN,
        sills=9 * FT + 0.5 * IN, floor=3 * FT + 5.625 * IN, eave=12 * FT + 5.3125 * IN,
        top=13 * FT + 5 * IN, plate=3.62, deck=8 * FT + 4.375 * IN,
        doors=[(3 * FT + 5.625 * IN, 3 * FT + 5.625 * IN + 3 * FT + 10 * IN),
               (8 * FT + 4.375 * IN, 8 * FT + 4.375 * IN + 3 * FT + 5.75 * IN)],
        trucks=(27 * FT + 3 * IN) / 2, out=0.04,
        posts=[0.80, 2.52, 4.22, 5.60], braces=[(2.52, 0.80), (4.22, 2.52), (4.22, 5.60)],
        boards=[(-4.41, -1.30, 1.97, 2.29), (-3.61, -2.10, 1.59, 1.81), (2.46, 4.89, 2.69, 3.02)],
        grabs=(-5.38, -4.78, (1.42, 1.82)), ladder=(4.98, 5.42), brake=(None, 2.80),
        steel_ends=True, crossbearers=(1.75,), crossties=(0.75, 2.95), roof_bays=12,
    ),
}

C = CARS[VARIANT]
HALF = C["end_sill"] / 2
ROOF_HALF_LEN = C["roof_len"] / 2
EAVE_HALF = C["eaves"] / 2
SILL_HALF = C["sills"] / 2
FLOOR, EAVE, TOP, PLATE = C["floor"], C["eave"], C["top"], C["plate"]
DOOR_HALF = 2.5 * FT
O = C["out"]
COUPLER = HALF + 0.09
SLAT_PLANE = (1.27 + O, 1.32 + O)
POST_PLANE = (1.30 + O, 1.40 + O)
BOARD_PLANE = (1.40 + O, 1.43 + O)
DOOR_PLANE = (1.40 + O, 1.45 + O)
POSTS, BRACES, BOARDS = C["posts"], C["braces"], C["boards"]
RIDGE = TOP - 0.115  # leaves clean elevation for saddle cleats + 3-plank running board up to TOP

RNG = random.Random(39000 if VARIANT == "single" else 36000)

# Per-material BMesh accumulators
MAT_NAMES = ("paint_body", "roof", "frame", "wood_floor")
BMS = {}
UVS = {}


def init_bmeshes():
    for name in MAT_NAMES:
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        BMS[name] = bm
        UVS[name] = uv


def apply_box_uvs(bm, uv_layer, faces, grain_axis="Y", scale=0.65, offset=(0.0, 0.0)):
    """World-space tri-planar UV mapping with U aligned along `grain_axis` ('X', 'Y', or 'Z')."""
    ou, ov = offset
    for f in faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if grain_axis == "Y":
                if ax >= ay and ax >= az:
                    u, v = co.y, co.z
                elif az >= ax and az >= ay:
                    u, v = co.y, co.x
                else:
                    u, v = co.x, co.z
            elif grain_axis == "X":
                if ay >= ax and ay >= az:
                    u, v = co.x, co.z
                elif az >= ax and az >= ay:
                    u, v = co.x, co.y
                else:
                    u, v = co.y, co.z
            else:  # "Z" (vertical posts / stiles)
                if ax >= ay and ax >= az:
                    u, v = co.z, co.y
                elif ay >= ax and ay >= az:
                    u, v = co.z, co.x
                else:
                    u, v = co.x, co.y
            loop[uv_layer].uv = (u * scale + ou, v * scale + ov)


def add_box(mat, x0, x1, y0, y1, z0, z1, bevel=0.0, grain="Y", uv_scale=0.65, uv_off=None, smooth=False):
    """Axis-aligned box with optional chamfered edges and grain-aligned UVs."""
    x0, x1 = (x0, x1) if x0 <= x1 else (x1, x0)
    y0, y1 = (y0, y1) if y0 <= y1 else (y1, y0)
    z0, z1 = (z0, z1) if z0 <= z1 else (z1, z0)
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    if dx < 1e-5 or dy < 1e-5 or dz < 1e-5:
        return
    bm = BMS[mat]
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    M = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((dx, dy, dz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    verts = ret["verts"]
    vset = set(verts)
    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    if bevel > 0.0:
        b = min(bevel, dx * 0.28, dy * 0.28, dz * 0.28)
        if b > 0.0005:
            edges = list({e for f in faces for e in f.edges})
            bev = bmesh.ops.bevel(
                bm, geom=edges, offset=b, offset_type="OFFSET", segments=1,
                profile=0.5, affect="EDGES", clamp_overlap=True,
            )
            faces = list({f for v in bev["verts"] if v.is_valid for f in v.link_faces if f.is_valid})
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.smooth = smooth
    if uv_off is None:
        uv_off = (0.0, 0.0)
    apply_box_uvs(bm, UVS[mat], faces, grain_axis=grain, scale=uv_scale, offset=uv_off)


def add_prism_yz(mat, x0, x1, a, b, width, bevel=0.004, trim_z=None, uv_scale=0.65):
    """Beveled diagonal timber/steel beam in the YZ side plane from a=(y,z) to b=(y,z).
    If trim_z=(z_min, z_max) is given, clips ends cleanly horizontally at z_min/z_max so
    diagonal braces sit flush into the side sill and side plate without protruding corners."""
    x0, x1 = (x0, x1) if x0 <= x1 else (x1, x0)
    bm = BMS[mat]
    a = Vector(a)
    b = Vector(b)
    d = b - a
    length = d.length
    if length < 1e-5:
        return
    u_dir = d / length
    n_dir = Vector((-u_dir.y, u_dir.x)) * (width / 2.0)

    if trim_z is not None and abs(u_dir.y) > 1e-4:
        zlo, zhi = trim_z
        # Compute intersection of both parallel side lines with z = zlo and z = zhi
        def hit_z(p, z_target):
            t = (z_target - p.y) / u_dir.y
            return Vector((p.x + u_dir.x * t, z_target))
        p_lo_l = hit_z(a + n_dir, zlo)
        p_lo_r = hit_z(a - n_dir, zlo)
        p_hi_l = hit_z(a + n_dir, zhi)
        p_hi_r = hit_z(a - n_dir, zhi)
        # Ensure consistent CCW order in YZ
        corners = [p_lo_l, p_hi_l, p_hi_r, p_lo_r]
        # Check 2D signed area
        area = sum(corners[k].x * corners[(k + 1) % 4].y - corners[(k + 1) % 4].x * corners[k].y for k in range(4))
        if area < 0:
            corners.reverse()
    else:
        corners = [a + n_dir, b + n_dir, b - n_dir, a - n_dir]
        area = sum(corners[k].x * corners[(k + 1) % 4].y - corners[(k + 1) % 4].x * corners[k].y for k in range(4))
        if area < 0:
            corners.reverse()

    v0 = [bm.verts.new((x0, c.x, c.y)) for c in corners]
    v1 = [bm.verts.new((x1, c.x, c.y)) for c in corners]
    f_list = [
        bm.faces.new((v0[0], v0[3], v0[2], v0[1])),
        bm.faces.new((v1[0], v1[1], v1[2], v1[3])),
    ]
    for k in range(4):
        kn = (k + 1) % 4
        f_list.append(bm.faces.new((v0[k], v0[kn], v1[kn], v1[k])))

    if bevel > 0.0:
        b_amt = min(bevel, (x1 - x0) * 0.25, width * 0.25)
        if b_amt > 0.0005:
            edges = list({e for f in f_list for e in f.edges})
            bev = bmesh.ops.bevel(bm, geom=edges, offset=b_amt, offset_type="OFFSET", segments=1,
                                  profile=0.5, affect="EDGES", clamp_overlap=True)
            f_list = list({f for v in bev["verts"] if v.is_valid for f in v.link_faces if f.is_valid})

    bmesh.ops.recalc_face_normals(bm, faces=f_list)
    uv_layer = UVS[mat]
    u_off = RNG.random()
    v_off = RNG.random()
    for f in f_list:
        f.smooth = False
        for loop in f.loops:
            co = loop.vert.co
            rel = Vector((co.y - a.x, co.z - a.y))
            u = rel.dot(u_dir) * uv_scale + u_off
            v = (rel.dot(Vector((-u_dir.y, u_dir.x))) + (co.x - x0)) * uv_scale + v_off
            loop[uv_layer].uv = (u, v)


def add_prism_xz(mat, y0, y1, a, b, width, bevel=0.004, trim_z=None, uv_scale=0.65):
    """Beveled diagonal beam in the XZ end plane from a=(x,z) to b=(x,z)."""
    y0, y1 = (y0, y1) if y0 <= y1 else (y1, y0)
    bm = BMS[mat]
    a = Vector(a)
    b = Vector(b)
    d = b - a
    length = d.length
    if length < 1e-5:
        return
    u_dir = d / length
    n_dir = Vector((-u_dir.y, u_dir.x)) * (width / 2.0)

    if trim_z is not None and abs(u_dir.y) > 1e-4:
        zlo, zhi = trim_z
        def hit_z(p, z_target):
            t = (z_target - p.y) / u_dir.y
            return Vector((p.x + u_dir.x * t, z_target))
        corners = [hit_z(a + n_dir, zlo), hit_z(a + n_dir, zhi), hit_z(a - n_dir, zhi), hit_z(a - n_dir, zlo)]
    else:
        corners = [a + n_dir, b + n_dir, b - n_dir, a - n_dir]

    area = sum(corners[k].x * corners[(k + 1) % 4].y - corners[(k + 1) % 4].x * corners[k].y for k in range(4))
    if area < 0:
        corners.reverse()

    v0 = [bm.verts.new((c.x, y0, c.y)) for c in corners]
    v1 = [bm.verts.new((c.x, y1, c.y)) for c in corners]
    f_list = [
        bm.faces.new((v0[0], v0[1], v0[2], v0[3])),
        bm.faces.new((v1[0], v1[3], v1[2], v1[1])),
    ]
    for k in range(4):
        kn = (k + 1) % 4
        f_list.append(bm.faces.new((v0[k], v1[k], v1[kn], v0[kn])))

    if bevel > 0.0:
        b_amt = min(bevel, (y1 - y0) * 0.25, width * 0.25)
        if b_amt > 0.0005:
            edges = list({e for f in f_list for e in f.edges})
            bev = bmesh.ops.bevel(bm, geom=edges, offset=b_amt, offset_type="OFFSET", segments=1,
                                  profile=0.5, affect="EDGES", clamp_overlap=True)
            f_list = list({f for v in bev["verts"] if v.is_valid for f in v.link_faces if f.is_valid})

    bmesh.ops.recalc_face_normals(bm, faces=f_list)
    uv_layer = UVS[mat]
    u_off = RNG.random()
    v_off = RNG.random()
    for f in f_list:
        f.smooth = False
        for loop in f.loops:
            co = loop.vert.co
            rel = Vector((co.x - a.x, co.z - a.y))
            u = rel.dot(u_dir) * uv_scale + u_off
            v = (rel.dot(Vector((-u_dir.y, u_dir.x))) + (co.y - y0)) * uv_scale + v_off
            loop[uv_layer].uv = (u, v)


def add_cylinder(mat, p0, p1, r0, r1=None, segs=12, cap=True, smooth=True, uv_scale=1.5):
    """Cylinder or frustum between 3D points p0 and p1."""
    if r1 is None:
        r1 = r0
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = p1 - p0
    length = d.length
    if length < 1e-5:
        return
    bm = BMS[mat]
    axis = d / length
    up = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    t1 = axis.cross(up).normalized()
    t2 = axis.cross(t1).normalized()

    ring0, ring1 = [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        ca, sa = math.cos(ang), math.sin(ang)
        n = t1 * ca + t2 * sa
        ring0.append(bm.verts.new(p0 + n * r0))
        ring1.append(bm.verts.new(p1 + n * r1))

    side_faces = []
    cap_faces = []
    for k in range(segs):
        kn = (k + 1) % segs
        side_faces.append(bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k])))
    if cap:
        cap_faces.append(bm.faces.new(tuple(reversed(ring0))))
        cap_faces.append(bm.faces.new(tuple(ring1)))

    all_faces = side_faces + cap_faces
    bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    uv_layer = UVS[mat]
    for f in side_faces:
        f.smooth = smooth
        for loop in f.loops:
            rel = loop.vert.co - p0
            u = rel.dot(axis) * uv_scale
            ang = math.atan2(rel.dot(t2), rel.dot(t1)) / (2.0 * math.pi)
            loop[uv_layer].uv = (u, ang * max(r0, r1) * 6.0 * uv_scale)
    for f in cap_faces:
        f.smooth = False
        for loop in f.loops:
            rel = loop.vert.co - p0
            loop[uv_layer].uv = (rel.dot(t1) * uv_scale, rel.dot(t2) * uv_scale)


def add_tube_path(mat, pts, radius, segs=10, cap=True, smooth=True):
    """Smooth continuous bent iron rod / pipe following 3D polyline `pts`,
    with rounded elbow fillets at corners."""
    pts = [Vector(p) for p in pts]
    if len(pts) < 2:
        return
    # Subdivide sharp corners slightly into 3-point miter arcs for realistic bent iron
    expanded = [pts[0]]
    for idx in range(1, len(pts) - 1):
        prev_v = pts[idx - 1]
        cur_v = pts[idx]
        next_v = pts[idx + 1]
        d1 = prev_v - cur_v
        d2 = next_v - cur_v
        fillet = min(radius * 2.2, d1.length * 0.35, d2.length * 0.35)
        if fillet > 1e-4:
            p_in = cur_v + d1.normalized() * fillet
            p_out = cur_v + d2.normalized() * fillet
            p_mid = (p_in + p_out) * 0.25 + cur_v * 0.5
            expanded.extend([p_in, p_mid, p_out])
        else:
            expanded.append(cur_v)
    expanded.append(pts[-1])

    bm = BMS[mat]
    rings = []
    prev_t1 = None
    for idx, p in enumerate(expanded):
        if idx == 0:
            tan = (expanded[1] - expanded[0]).normalized()
        elif idx == len(expanded) - 1:
            tan = (expanded[-1] - expanded[-2]).normalized()
        else:
            t_in = (expanded[idx] - expanded[idx - 1]).normalized()
            t_out = (expanded[idx + 1] - expanded[idx]).normalized()
            tan = (t_in + t_out)
            tan = tan.normalized() if tan.length > 1e-5 else t_out

        if prev_t1 is None:
            up = Vector((0, 0, 1)) if abs(tan.z) < 0.9 else Vector((1, 0, 0))
            t1 = tan.cross(up).normalized()
        else:
            # Parallel transport to prevent twist
            t1 = prev_t1 - tan * prev_t1.dot(tan)
            if t1.length < 1e-5:
                up = Vector((0, 0, 1)) if abs(tan.z) < 0.9 else Vector((1, 0, 0))
                t1 = tan.cross(up).normalized()
            else:
                t1.normalize()
        t2 = tan.cross(t1).normalized()
        prev_t1 = t1

        ring = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            n = t1 * math.cos(ang) + t2 * math.sin(ang)
            ring.append(bm.verts.new(p + n * radius))
        rings.append(ring)

    side_faces = []
    for idx in range(len(rings) - 1):
        r0, r1 = rings[idx], rings[idx + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            side_faces.append(bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])))

    cap_faces = []
    if cap:
        cap_faces.append(bm.faces.new(tuple(reversed(rings[0]))))
        cap_faces.append(bm.faces.new(tuple(rings[-1])))

    all_faces = side_faces + cap_faces
    bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    uv_layer = UVS[mat]
    for f in side_faces:
        f.smooth = smooth
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (co.y * 2.0, (co.x + co.z) * 2.0)
    for f in cap_faces:
        f.smooth = False
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (co.x * 2.0, co.z * 2.0)


def add_torus(mat, center, normal_axis, major_r, minor_r, maj_segs=32, min_segs=10):
    """Smooth torus centered at `center` with ring plane perpendicular to `normal_axis`."""
    bm = BMS[mat]
    center = Vector(center)
    axis = Vector(normal_axis).normalized()
    up = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    t1 = axis.cross(up).normalized()
    t2 = axis.cross(t1).normalized()

    rings = []
    for i in range(maj_segs):
        theta = 2.0 * math.pi * i / maj_segs
        rad_dir = t1 * math.cos(theta) + t2 * math.sin(theta)
        ring_c = center + rad_dir * major_r
        ring = []
        for j in range(min_segs):
            phi = 2.0 * math.pi * j / min_segs
            pt = ring_c + (rad_dir * math.cos(phi) + axis * math.sin(phi)) * minor_r
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    faces = []
    for i in range(maj_segs):
        inext = (i + 1) % maj_segs
        for j in range(min_segs):
            jnext = (j + 1) % min_segs
            faces.append(bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext])))

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    uv_layer = UVS[mat]
    for f in faces:
        f.smooth = True
        for loop in f.loops:
            co = loop.vert.co - center
            loop[uv_layer].uv = (co.x * 3.0, co.z * 3.0)


def add_rivet(mat, pos, normal, radius=0.011, height=0.008, segs=6):
    """Low-poly domed rivet / carriage bolt head protruding along `normal`."""
    p = Vector(pos)
    n = Vector(normal).normalized()
    # Two-tier tapered dome (base frustum + cap) for crisp silhouette at low polycount
    p_mid = p + n * (height * 0.55)
    p_top = p + n * height
    up = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    t1 = n.cross(up).normalized()
    t2 = n.cross(t1).normalized()
    bm = BMS[mat]

    r0 = [bm.verts.new(p + (t1 * math.cos(2 * math.pi * k / segs) + t2 * math.sin(2 * math.pi * k / segs)) * radius)
          for k in range(segs)]
    r1 = [bm.verts.new(p_mid + (t1 * math.cos(2 * math.pi * k / segs) + t2 * math.sin(2 * math.pi * k / segs)) * (radius * 0.72))
          for k in range(segs)]
    v_tip = bm.verts.new(p_top)

    faces = []
    for k in range(segs):
        kn = (k + 1) % segs
        faces.append(bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])))
        faces.append(bm.faces.new((r1[k], r1[kn], v_tip)))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    uv_layer = UVS[mat]
    for f in faces:
        f.smooth = True
        for loop in f.loops:
            loop[uv_layer].uv = (0.5, 0.5)


def add_bolt_washer(mat, pos, normal, washer_r=0.022, nut_r=0.013, depth=0.018):
    """Round cast washer + 6-sided hex nut + protruding bolt tip along `normal`."""
    p = Vector(pos)
    n = Vector(normal).normalized()
    add_cylinder(mat, p, p + n * 0.006, washer_r, washer_r * 0.92, segs=8, cap=True, smooth=True)
    add_cylinder(mat, p + n * 0.005, p + n * depth, nut_r, nut_r, segs=6, cap=True, smooth=False)
    add_cylinder(mat, p + n * depth, p + n * (depth + 0.006), nut_r * 0.52, nut_r * 0.45, segs=6, cap=True, smooth=True)


def add_grab_iron(mat, p0, p1, normal, standoff=0.055, radius=0.011):
    """Authentic bent round-bar railroad grab iron with flattened riveted mounting feet."""
    p0, p1, n = Vector(p0), Vector(p1), Vector(normal).normalized()
    d = (p1 - p0).normalized()
    # Mounting feet pads + rivets
    for pt, sign in ((p0, -1), (p1, 1)):
        foot_c = pt + d * (sign * 0.015)
        # Flattened iron mounting pad
        perp = n.cross(d).normalized()
        # Small box aligned to surface
        bm = BMS[mat]
        half_l, half_w, thick = 0.024, 0.016, 0.008
        corners_b = [
            foot_c - d * half_l - perp * half_w,
            foot_c + d * half_l - perp * half_w,
            foot_c + d * half_l + perp * half_w,
            foot_c - d * half_l + perp * half_w,
        ]
        vb = [bm.verts.new(c) for c in corners_b]
        vt = [bm.verts.new(c + n * thick) for c in corners_b]
        fl = [bm.faces.new(tuple(reversed(vb))), bm.faces.new(tuple(vt))]
        for k in range(4):
            kn = (k + 1) % 4
            fl.append(bm.faces.new((vb[k], vb[kn], vt[kn], vt[k])))
        bmesh.ops.recalc_face_normals(bm, faces=fl)
        uv_layer = UVS[mat]
        for f in fl:
            f.smooth = False
            for loop in f.loops:
                loop[uv_layer].uv = (0.25, 0.25)
        add_rivet(mat, foot_c + d * (sign * 0.010) + n * thick, n, radius=0.008, height=0.006)
    # Bent 3/4" round iron bar
    add_tube_path(mat, [p0 + n * 0.004, p0 + n * standoff, p1 + n * standoff, p1 + n * 0.004],
                  radius=radius, segs=8, cap=True, smooth=True)


def add_poling_pocket(mat, x, y, z, end_sign):
    """Cup-shaped cast-steel poling pocket bolted to the corner of the end sill."""
    n = Vector((0.0, float(end_sign), 0.0))
    # Flanged cast mounting plate
    add_box(mat, x - 0.075, x + 0.075, y, y + end_sign * 0.018, z - 0.075, z + 0.075, bevel=0.004, grain="X")
    # Tapered cast cup
    p0 = Vector((x, y + end_sign * 0.014, z))
    p1 = Vector((x, y + end_sign * 0.070, z))
    add_cylinder(mat, p0, p1, 0.056, 0.044, segs=12, cap=True, smooth=True)
    # Subtle concave lip ring (torus at outer rim)
    add_torus(mat, p1, n, 0.036, 0.011, maj_segs=14, min_segs=6)
    # 4 corner mounting rivets
    for dx in (-0.054, 0.054):
        for dz in (-0.054, 0.054):
            add_rivet(mat, (x + dx, y + end_sign * 0.018, z + dz), n, radius=0.009, height=0.007)


def slat_levels(z0, z1):
    z = z0 + 0.02
    while z + SLAT <= z1:
        yield z, z + SLAT
        z += PITCH


def roof_z_at_x(x):
    """Height of the pitched steel roof surface at horizontal coordinate x."""
    return RIDGE - (RIDGE - (EAVE - 0.01)) * (abs(x) / EAVE_HALF)


# ==============================================================================
# 1. STRUCTURAL STEEL UNDERFRAME & PLANKED TIMBER FLOOR / UPPER DECK
# ==============================================================================
def underframe():
    fl_bot = FLOOR - 0.068  # bottom of wood floor planks

    # --- Channel Side Sills (true C-channel: top flange, bottom flange, recessed web + rivets) ---
    for s in (1, -1):
        xo = s * SILL_HALF
        xi = s * (SILL_HALF - 0.105)
        # Top & bottom horizontal flanges
        add_box("frame", xo, xi, -HALF + 0.04, HALF - 0.04, FLOOR - 0.032, FLOOR, bevel=0.003, grain="Y")
        add_box("frame", xo, xi, -HALF + 0.04, HALF - 0.04, 0.86, 0.892, bevel=0.003, grain="Y")
        # Vertical web (slightly recessed inside outer flange lip)
        xw0 = s * (SILL_HALF - 0.008)
        xw1 = s * (SILL_HALF - 0.038)
        add_box("frame", xw0, xw1, -HALF + 0.04, HALF - 0.04, 0.89, FLOOR - 0.03, bevel=0.0, grain="Y")
        # Rivet line along side sill outer face
        y_riv = -HALF + 0.35
        while y_riv <= HALF - 0.35:
            add_rivet("frame", (xo, y_riv, 0.94), (s, 0, 0), radius=0.009, height=0.007)
            y_riv += 0.42

    # --- Channel End Sills + Poling Pockets + Draft Gear & Sculpted Striker ---
    for s in (1, -1):
        yo = s * HALF
        yi = s * (HALF - 0.11)
        # End sill C-channel (top flange, bottom flange, web)
        add_box("frame", -SILL_HALF - 0.015, SILL_HALF + 0.015, yo, yi, FLOOR - 0.032, FLOOR, bevel=0.003, grain="X")
        add_box("frame", -SILL_HALF - 0.015, SILL_HALF + 0.015, yo, yi, 0.85, 0.885, bevel=0.003, grain="X")
        add_box("frame", -SILL_HALF - 0.01, SILL_HALF + 0.01, s * (HALF - 0.006), s * (HALF - 0.038), 0.88, FLOOR - 0.03, grain="X")
        # Rivet row across end sill
        for xr in (-1.05, -0.82, -0.58, 0.58, 0.82, 1.05):
            add_rivet("frame", (xr, yo, 0.96), (0, s, 0), radius=0.010, height=0.007)
        # Corner poling pockets (both left and right corners of each end sill)
        for sx in (-1, 1):
            add_poling_pocket("frame", sx * (SILL_HALF - 0.12), yo, 0.945, s)
        # Coupler draft gear pocket (housing + cheek ribs + carrier iron)
        add_box("frame", -0.19, 0.19, s * (HALF - 0.44), s * (COUPLER + 0.11), 0.75, 1.08, bevel=0.005, grain="Y")
        # Recessed inner pocket mouth + top/bottom cheek flanges
        add_box("frame", -0.22, 0.22, s * (HALF - 0.02), s * (COUPLER + 0.12), 1.05, 1.11, bevel=0.004, grain="X")
        add_box("frame", -0.22, 0.22, s * (HALF - 0.02), s * (COUPLER + 0.12), 0.72, 0.765, bevel=0.004, grain="X")
        # Flanged cast-steel striker casting bolted to end sill
        add_box("frame", -0.35, 0.35, yo, s * (HALF + 0.055), 0.73, 1.13, bevel=0.006, grain="X")
        # Striker face flange + bolts
        add_box("frame", -0.39, 0.39, yo, s * (HALF + 0.022), 0.76, 1.15, bevel=0.004, grain="X")
        for dx in (-0.31, 0.31):
            for dz in (0.82, 0.95, 1.08):
                add_bolt_washer("frame", (dx, s * (HALF + 0.022), dz), (0, s, 0), washer_r=0.018, nut_r=0.011, depth=0.015)

    # --- Built-Up Z-Bar Steel Center Sill (with top/bottom flanges, keeping clear above z=0.745 for brake rods) ---
    add_box("frame", -0.24, 0.24, -HALF + 0.06, HALF - 0.06, fl_bot - 0.04, fl_bot, bevel=0.003, grain="Y")
    add_box("frame", -0.22, 0.22, -HALF + 0.06, HALF - 0.06, 0.748, 0.782, bevel=0.003, grain="Y")
    for sx in (-1, 1):
        add_box("frame", sx * 0.155, sx * 0.195, -HALF + 0.06, HALF - 0.06, 0.78, fl_bot - 0.035, grain="Y")

    # --- Tapered Box-Girder Body Bolsters (at truck centres) ---
    for s in (1, -1):
        ty = s * C["trucks"]
        # Center section over truck center plate (z=0.96..fl_bot so truck bolster mates cleanly)
        add_box("frame", -0.55, 0.55, ty - 0.19, ty + 0.19, 0.955, fl_bot, bevel=0.004, grain="X")
        # Tapered outer wings out to side sills
        for sx in (-1, 1):
            add_prism_xz("frame", ty - 0.15, ty + 0.15, (sx * 0.50, 0.99), (sx * (SILL_HALF - 0.05), 1.02), 0.09, bevel=0.003)
            # Top & bottom bolster cover plates
            add_box("frame", sx * 0.50, sx * (SILL_HALF - 0.04), ty - 0.175, ty + 0.175, fl_bot - 0.03, fl_bot, bevel=0.003, grain="X")
            # Vertical bolster web gussets
            for gy in (ty - 0.145, ty + 0.145):
                add_box("frame", sx * 0.52, sx * (SILL_HALF - 0.06), gy - 0.012, gy + 0.012, 0.96, fl_bot - 0.025, grain="X")
            # Truck side bearing wear block
            add_box("frame", sx * 0.56, sx * 0.71, ty - 0.10, ty + 0.10, 0.90, 0.96, bevel=0.004, grain="X")
        # Cast center plate underneath bolster
        add_cylinder("frame", (0, ty, 0.955), (0, ty, 0.91), 0.19, 0.175, segs=16, cap=True, smooth=True)

        # Diagonal end angle braces (bolster center to end sill corners)
        for sx in (-1, 1):
            p_a = Vector((sx * 0.22, ty + s * 0.16, fl_bot - 0.03))
            p_b = Vector((sx * (SILL_HALF - 0.12), s * (HALF - 0.10), fl_bot - 0.03))
            d = p_b - p_a
            # Build flat steel strap brace
            add_cylinder("frame", p_a, p_b, 0.028, 0.028, segs=4, cap=True, smooth=False)

    # --- Tapered I-Beam Crossbearers (clear of animated brake levers) ---
    for cb_y in C["crossbearers"]:
        for s in (1, -1):
            cy = s * cb_y
            for sx in (-1, 1):
                # Web
                add_box("frame", sx * 0.21, sx * (SILL_HALF - 0.05), cy - 0.016, cy + 0.016, 0.87, fl_bot - 0.025, grain="X")
                # Tapered lower flange
                add_prism_xz("frame", cy - 0.075, cy + 0.075, (sx * 0.21, 0.80), (sx * (SILL_HALF - 0.05), 0.92), 0.028, bevel=0.003)
                # Top flange
                add_box("frame", sx * 0.21, sx * (SILL_HALF - 0.05), cy - 0.075, cy + 0.075, fl_bot - 0.028, fl_bot, bevel=0.003, grain="X")
                # Bottom tie plate under center sill
                add_box("frame", -0.28, 0.28, cy - 0.085, cy + 0.085, 0.735, 0.755, bevel=0.003, grain="X")

    # --- Channel Crossties ---
    for ct_y in C["crossties"]:
        for s in (1, -1):
            cy = s * ct_y
            z_low = 0.94 if ct_y < 1.2 else 0.89  # extra clearance over brake cylinder near center
            for sx in (-1, 1):
                add_box("frame", sx * 0.21, sx * (SILL_HALF - 0.05), cy - 0.045, cy + 0.045, fl_bot - 0.024, fl_bot, bevel=0.002, grain="X")
                add_box("frame", sx * 0.21, sx * (SILL_HALF - 0.05), cy - 0.045, cy + 0.045, z_low, z_low + 0.024, bevel=0.002, grain="X")
                add_box("frame", sx * 0.21, sx * (SILL_HALF - 0.05), cy - 0.012, cy + 0.012, z_low + 0.02, fl_bot - 0.02, grain="X")

    # --- Longitudinal Floor Stringers ---
    for sx in (-1, 1):
        for fx in (0.58, 0.96):
            add_box("frame", sx * (fx - 0.035), sx * (fx + 0.035), -HALF + 0.12, HALF - 0.12, fl_bot - 0.065, fl_bot, bevel=0.002, grain="Y")

    # --- Defect Card Holder (beneath side sill near A-end, +X side) ---
    add_box("frame", SILL_HALF - 0.08, SILL_HALF - 0.01, -HALF + 0.85, -HALF + 1.08, 0.72, 0.86, bevel=0.004, grain="Y")

    # --- Individual Beveled Transverse Timber Floor Planks (unpainted weathered wood_floor!) ---
    plank_pitch = 0.195
    plank_w = 0.189
    y_p = -HALF + 0.10
    while y_p + plank_w <= HALF - 0.08:
        dz = RNG.uniform(-0.0025, 0.0025)
        add_box(
            "wood_floor",
            -SLAT_PLANE[0] + 0.005, SLAT_PLANE[0] - 0.005,
            y_p, y_p + plank_w,
            fl_bot, FLOOR + dz,
            bevel=0.004, grain="X", uv_scale=0.55,
            uv_off=(RNG.random(), RNG.random()),
        )
        y_p += plank_pitch

    # --- Steel Door Threshold Wear Plates ---
    for s in (1, -1):
        add_box("frame", s * (SLAT_PLANE[0] - 0.12), s * (POST_PLANE[1] - 0.01),
                -DOOR_HALF - 0.04, DOOR_HALF + 0.04, FLOOR - 0.004, FLOOR + 0.010, bevel=0.003, grain="Y")

    # --- Permanent Upper Deck (Double-Deck 36000) ---
    if C["deck"]:
        dk = C["deck"]
        dk_bot = dk - 0.055
        # Deck cross-joists & longitudinal steel support angles
        for p in POSTS:
            for sign in (1, -1):
                py = sign * p
                add_box("frame", -SLAT_PLANE[0] + 0.01, SLAT_PLANE[0] - 0.01, py - 0.04, py + 0.04, dk_bot - 0.065, dk_bot, bevel=0.003, grain="X")
        for sx in (-1, 1):
            for fx in (0.45, 0.92, SLAT_PLANE[0] - 0.04):
                add_box("frame", sx * (fx - 0.03), sx * (fx + 0.03), -HALF + 0.12, HALF - 0.12, dk_bot - 0.05, dk_bot, bevel=0.002, grain="Y")
        # Individual beveled upper-deck timber planks (visible through side slats!)
        y_p = -HALF + 0.10
        while y_p + plank_w <= HALF - 0.08:
            dz = RNG.uniform(-0.002, 0.002)
            add_box(
                "wood_floor",
                -SLAT_PLANE[0] + 0.005, SLAT_PLANE[0] - 0.005,
                y_p, y_p + plank_w,
                dk_bot, dk + dz,
                bevel=0.004, grain="X", uv_scale=0.55,
                uv_off=(RNG.random(), RNG.random()),
            )
            y_p += plank_pitch
        # Upper-deck door threshold wear plates
        for s in (1, -1):
            add_box("frame", s * (SLAT_PLANE[0] - 0.10), s * (POST_PLANE[1] - 0.01),
                    -DOOR_HALF - 0.04, DOOR_HALF + 0.04, dk - 0.004, dk + 0.010, bevel=0.003, grain="Y")


# ==============================================================================
# 2. SLATTED SIDES, OUTSIDE TRUSS FRAMING, DOORS & SIDE SAFETY APPLIANCES
# ==============================================================================
def add_door(s, d0, d1, is_upper=False):
    """Detailed sliding slatted wood stock car door with diagonal Z-brace, steel corner
    straps with rivets, top steel track on standoff brackets, 2 forged roller hangers with
    grooved wheels, bottom guide rail & shoes, stops, hasp/latch, pull handle, and tack board."""
    def x(a, b):
        return sorted((s * a, s * b))

    # Door travels toward +Y on +X side (s=+1), toward -Y on -X side (s=-1) -> travel_dir = s
    td = s
    d_in, d_out = DOOR_PLANE
    frame_in, frame_out = d_in, d_out
    slat_in, slat_out = d_in + 0.008, d_out - 0.012
    h = d1 - d0
    stile_w = 0.105
    rail_h = 0.105

    # Outer door frame (left & right stiles, top & bottom rails)
    add_box("paint_body", *x(frame_in, frame_out), -DOOR_HALF - 0.055, -DOOR_HALF + stile_w - 0.055, d0, d1,
            bevel=0.005, grain="Z", uv_off=(RNG.random(), RNG.random()))
    add_box("paint_body", *x(frame_in, frame_out), DOOR_HALF - stile_w + 0.055, DOOR_HALF + 0.055, d0, d1,
            bevel=0.005, grain="Z", uv_off=(RNG.random(), RNG.random()))
    add_box("paint_body", *x(frame_in, frame_out), -DOOR_HALF + 0.045, DOOR_HALF - 0.045, d1 - rail_h, d1,
            bevel=0.005, grain="Y", uv_off=(RNG.random(), RNG.random()))
    add_box("paint_body", *x(frame_in, frame_out), -DOOR_HALF + 0.045, DOOR_HALF - 0.045, d0, d0 + rail_h,
            bevel=0.005, grain="Y", uv_off=(RNG.random(), RNG.random()))

    # Horizontal slatted panels inside door
    for z0, z1 in slat_levels(d0 + rail_h - 0.01, d1 - rail_h + 0.01):
        jitter = RNG.uniform(-0.0015, 0.0015)
        add_box("paint_body", *x(slat_in, slat_out + jitter), -DOOR_HALF + 0.04, DOOR_HALF - 0.04, z0, z1,
                bevel=0.004, grain="Y", uv_off=(RNG.random(), RNG.random()))

    # Middle belt rail & diagonal Z-bracing (single-deck gets 2-bay Z-brace; double-deck gets single diagonal)
    inner_l = -DOOR_HALF + 0.05
    inner_r = DOOR_HALF - 0.05
    if h > 1.8:
        zm = 0.5 * (d0 + d1)
        add_box("paint_body", *x(frame_in + 0.005, frame_out), inner_l, inner_r, zm - 0.048, zm + 0.048,
                bevel=0.004, grain="Y", uv_off=(RNG.random(), RNG.random()))
        # Lower & upper diagonal braces inside the door frame
        add_prism_yz("paint_body", *x(frame_in + 0.01, frame_out - 0.004),
                     (-td * 0.62, d0 + rail_h), (td * 0.62, zm - 0.045), 0.085,
                     bevel=0.004, trim_z=(d0 + rail_h, zm - 0.045))
        add_prism_yz("paint_body", *x(frame_in + 0.01, frame_out - 0.004),
                     (td * 0.62, zm + 0.045), (-td * 0.62, d1 - rail_h), 0.085,
                     bevel=0.004, trim_z=(zm + 0.045, d1 - rail_h))
        # Center vertical mullion bar (subtle interior stiffener visible behind slats)
        add_box("paint_body", *x(frame_in - 0.008, frame_in + 0.012), -0.04, 0.04, d0 + rail_h, d1 - rail_h, bevel=0.003, grain="Z")
    else:
        add_prism_yz("paint_body", *x(frame_in + 0.01, frame_out - 0.004),
                     (-td * 0.62, d0 + rail_h), (td * 0.62, d1 - rail_h), 0.075,
                     bevel=0.004, trim_z=(d0 + rail_h, d1 - rail_h))

    # Steel corner reinforcement straps / gussets with rivets at all 4 door corners (non-overlapping L-legs)
    for sy in (-1, 1):
        for sz, zc in ((-1, d0 + 0.05), (1, d1 - 0.05)):
            yc = sy * (DOOR_HALF + 0.005)
            # Horizontal leg (full corner width)
            add_box("frame", *x(frame_out - 0.002, frame_out + 0.008), yc - sy * 0.18, yc + sy * 0.045, zc - 0.032, zc + 0.032, bevel=0.002, grain="Y")
            # Vertical leg (starts cleanly at inner edge of horizontal leg -> zero coplanar overlap)
            v_z0, v_z1 = sorted((zc - sz * 0.16, zc - sz * 0.032))
            add_box("frame", *x(frame_out - 0.002, frame_out + 0.008), yc - 0.035, yc + 0.035, v_z0, v_z1, bevel=0.002, grain="Z")
            for ry in (yc - sy * 0.13, yc - sy * 0.06, yc):
                add_rivet("frame", (s * (frame_out + 0.008), ry, zc), (s, 0, 0), radius=0.008, height=0.006)
            add_rivet("frame", (s * (frame_out + 0.008), yc, zc - sz * 0.10), (s, 0, 0), radius=0.008, height=0.006)

    # --- Top Door Track on Standoff Brackets ---
    # Extends slightly past front edge (-td) and far past back edge (+td) for full slide travel
    t_front = -td * (DOOR_HALF + 0.16)
    t_back = td * (DOOR_HALF + 1.62)
    ty0, ty1 = sorted((t_front, t_back))
    trk_z0, trk_z1 = d1 + 0.035, d1 + 0.088
    trk_x0, trk_x1 = d_out - 0.005, d_out + 0.018
    # Main steel flat-bar track + top weather hood lip
    add_box("frame", *x(trk_x0, trk_x1), ty0, ty1, trk_z0, trk_z1, bevel=0.003, grain="Y")
    add_box("frame", *x(POST_PLANE[1] - 0.01, trk_x1 + 0.018), ty0, ty1, trk_z1, trk_z1 + 0.022, bevel=0.003, grain="Y")
    # Track standoff mounting brackets & bolts every ~0.48 m
    n_brk = 7
    for k in range(n_brk):
        by = ty0 + 0.10 + (ty1 - ty0 - 0.20) * (k / (n_brk - 1))
        add_box("frame", *x(POST_PLANE[1] - 0.015, trk_x0 + 0.005), by - 0.022, by + 0.022, trk_z0 - 0.005, trk_z1 + 0.005, bevel=0.002, grain="Z")
        add_bolt_washer("frame", (s * trk_x1, by, 0.5 * (trk_z0 + trk_z1)), (s, 0, 0), washer_r=0.013, nut_r=0.008, depth=0.010)

    # --- 2 Forged Steel Door Hanger Straps + Hooded Roller Wheels ---
    for hy in (-DOOR_HALF + 0.20, DOOR_HALF - 0.20):
        # Vertical iron hanger strap bolted onto door top rail & upper slats
        add_box("frame", *x(frame_out, frame_out + 0.014), hy - 0.034, hy + 0.034, d1 - 0.30, trk_z1 + 0.045, bevel=0.003, grain="Z")
        for bz in (d1 - 0.24, d1 - 0.14, d1 - 0.05):
            add_bolt_washer("frame", (s * (frame_out + 0.014), hy, bz), (s, 0, 0), washer_r=0.014, nut_r=0.009, depth=0.011)
        # Grooved circular roller wheel riding ON TOP of track
        wheel_z = trk_z1 + 0.026
        add_cylinder("frame", (s * (trk_x0 - 0.008), hy, wheel_z), (s * (trk_x1 + 0.005), hy, wheel_z),
                     0.042, 0.042, segs=14, cap=True, smooth=True)
        # Roller axle pin & outer bracket strap
        add_cylinder("frame", (s * (trk_x0 - 0.014), hy, wheel_z), (s * (trk_x1 + 0.024), hy, wheel_z),
                     0.014, 0.014, segs=8, cap=True, smooth=True)
        # Hooded roller cover housing over top of wheel
        add_box("frame", *x(trk_x0 - 0.012, frame_out + 0.022), hy - 0.058, hy + 0.058, wheel_z + 0.018, wheel_z + 0.048, bevel=0.006, grain="Y")

    # --- Bottom Door Guide Rail & 2 Cast Guide Shoes ---
    bg_z0, bg_z1 = d0 - 0.038, d0 - 0.006
    add_box("frame", *x(POST_PLANE[1] - 0.01, frame_out + 0.018), ty0, ty1, bg_z0, bg_z0 + 0.016, bevel=0.002, grain="Y")
    add_box("frame", *x(frame_out + 0.004, frame_out + 0.020), ty0, ty1, bg_z0, bg_z1 + 0.024, bevel=0.002, grain="Y")
    for gy in (-DOOR_HALF + 0.18, DOOR_HALF - 0.18):
        add_box("frame", *x(frame_out - 0.005, frame_out + 0.026), gy - 0.045, gy + 0.045, bg_z0 - 0.010, d0 + 0.065, bevel=0.004, grain="Z")
        add_rivet("frame", (s * (frame_out + 0.026), gy, d0 + 0.030), (s, 0, 0), radius=0.009, height=0.006)

    # --- Front Door Stop, Back Open-Door Stop, Hasp/Latch & Pull Handle ---
    front_y = -td * (DOOR_HALF + 0.078)
    back_y = td * (DOOR_HALF + 1.58)
    # Front cast-iron door stop on front door post
    add_box("frame", *x(POST_PLANE[1] - 0.01, frame_out + 0.016), front_y - 0.022, front_y + 0.022, d0 + 0.12, d1 - 0.12, bevel=0.004, grain="Z")
    # Back open-door stop bumper at end of track
    add_box("frame", *x(POST_PLANE[1] - 0.01, frame_out + 0.024), back_y - 0.028, back_y + 0.028, trk_z0 - 0.12, trk_z1 + 0.01, bevel=0.004, grain="Z")

    # Door Hasp, Staple & Locking Pin at latch height
    latch_z = d0 + min(0.85, h * 0.45)
    hasp_y0 = -td * (DOOR_HALF - 0.06)
    hasp_y1 = -td * (DOOR_HALF + 0.10)
    add_box("frame", *x(frame_out, frame_out + 0.014), *sorted((hasp_y0, hasp_y1)), latch_z - 0.022, latch_z + 0.022, bevel=0.003, grain="Y")
    # Keeper staple + vertical drop locking pin
    add_box("frame", *x(frame_out + 0.005, frame_out + 0.038), front_y - 0.018, front_y + 0.018, latch_z - 0.035, latch_z + 0.035, bevel=0.003, grain="Z")
    add_cylinder("frame", (s * (frame_out + 0.026), front_y, latch_z - 0.09), (s * (frame_out + 0.026), front_y, latch_z + 0.08),
                 0.008, 0.008, segs=8, cap=True, smooth=True)

    # Forged U-shaped Iron Door Pull Handle (vertical handle near leading edge)
    handle_y = -td * (DOOR_HALF - 0.09)
    hz0 = d0 + min(0.45, h * 0.25)
    hz1 = hz0 + min(0.38, h * 0.35)
    add_grab_iron("frame", (s * frame_out, handle_y, hz0), (s * frame_out, handle_y, hz1), (s, 0, 0), standoff=0.048, radius=0.011)

    # Small wooden route / tack card board on lower half of door
    if not is_upper:
        tb_y = td * 0.22
        tb_z = d0 + 0.36
        add_box("paint_body", *x(slat_out, frame_out + 0.006), tb_y - 0.17, tb_y + 0.17, tb_z - 0.12, tb_z + 0.12, bevel=0.003, grain="Y")

    # Interior Livestock Bull-Bar (heavy timber/iron bar spanning doorway inside so cattle don't jam the sliding door)
    bar_z = d0 + h * 0.48
    add_box("wood_floor", *x(SLAT_PLANE[0] - 0.055, SLAT_PLANE[0] - 0.005), -DOOR_HALF - 0.06, DOOR_HALF + 0.06, bar_z - 0.048, bar_z + 0.048,
            bevel=0.004, grain="Y", uv_off=(RNG.random(), RNG.random()))


def side(s):
    """One side: s = +1 the +X side, s = -1 the -X side."""
    def x(plane):
        a, b = plane
        return sorted((s * a, s * b))

    doors = C["doors"]

    # --- Horizontal Beveled Wood Slats (with subtle organic thickness & UV variation) ---
    for z0, z1 in slat_levels(FLOOR, PLATE):
        open_here = any(d0 <= z0 and z1 <= d1 for d0, d1 in doors)
        j = RNG.uniform(-0.0018, 0.0018)
        sp = (SLAT_PLANE[0], SLAT_PLANE[1] + j)
        uv_o = (RNG.random(), RNG.random())
        if open_here:
            add_box("paint_body", *x(sp), -HALF + 0.08, -DOOR_HALF, z0, z1, bevel=0.004, grain="Y", uv_off=uv_o)
            add_box("paint_body", *x(sp), DOOR_HALF, HALF - 0.08, z0, z1, bevel=0.004, grain="Y", uv_off=(uv_o[0] + 0.37, uv_o[1]))
        else:
            add_box("paint_body", *x(sp), -HALF + 0.08, HALF - 0.08, z0, z1, bevel=0.004, grain="Y", uv_off=uv_o)

    # --- Upper Deck Belt Rail on Double-Deck ---
    if C["deck"]:
        dk = C["deck"]
        add_box("paint_body", *x((SLAT_PLANE[0], POST_PLANE[1] - 0.01)), -HALF + 0.08, -DOOR_HALF, dk - 0.08, dk + 0.03, bevel=0.004, grain="Y")
        add_box("paint_body", *x((SLAT_PLANE[0], POST_PLANE[1] - 0.01)), DOOR_HALF, HALF - 0.08, dk - 0.08, dk + 0.03, bevel=0.004, grain="Y")

    # --- Side Plate, Fascia Board & Eave Drip Molding ---
    add_box("paint_body", *x((SLAT_PLANE[0], POST_PLANE[1])), -HALF, HALF, PLATE, PLATE + 0.115, bevel=0.004, grain="Y")
    add_box("paint_body", *x((POST_PLANE[0] - 0.01, POST_PLANE[1] - 0.012)), -HALF, HALF, PLATE + 0.11, EAVE - 0.02, bevel=0.004, grain="Y")
    # Z-bar steel eave angle under roof edge
    add_box("frame", *x((POST_PLANE[1] - 0.015, POST_PLANE[1] + 0.025)), -HALF - 0.01, HALF + 0.01, EAVE - 0.065, EAVE - 0.02, bevel=0.002, grain="Y")

    # --- Outside Vertical Posts, Cast-Iron Post Pockets, Tie Rods & Slat Bolts ---
    for p in POSTS:
        for sign in (1, -1):
            is_door = p < 1.0
            is_corner = p > POSTS[-1] - 0.2
            w = 0.11 if is_door else (0.145 if is_corner else POST_W)
            y = sign * p
            add_box("paint_body", *x(POST_PLANE), y - w / 2, y + w / 2, FLOOR - 0.01, PLATE + 0.04,
                    bevel=0.005, grain="Z", uv_off=(RNG.random(), RNG.random()))

            # Cast-iron post pocket / shoe at foot of post sitting on side sill
            add_box("frame", *x((POST_PLANE[0] - 0.01, POST_PLANE[1] + 0.014)),
                    y - w / 2 - 0.018, y + w / 2 + 0.018, FLOOR - 0.12, FLOOR + 0.075, bevel=0.004, grain="Z")
            # Pocket bolt on side sill
            add_bolt_washer("frame", (s * (POST_PLANE[1] + 0.014), y, FLOOR - 0.045), (s, 0, 0), washer_r=0.016, nut_r=0.010, depth=0.012)

            # Upper iron pocket / cap plate at side plate
            add_box("frame", *x((POST_PLANE[0], POST_PLANE[1] + 0.010)),
                    y - w / 2 - 0.012, y + w / 2 + 0.012, PLATE - 0.04, PLATE + 0.055, bevel=0.003, grain="Z")

            # Vertical steel truss tie rod beside intermediate & door posts (with washers & hex nuts!)
            if not is_corner:
                rod_y = y + sign * (w / 2 + 0.022)
                rod_x = s * (POST_PLANE[0] + 0.048)
                add_cylinder("frame", (rod_x, rod_y, 0.82), (rod_x, rod_y, PLATE + 0.12), 0.011, 0.011, segs=8, cap=True, smooth=True)
                # Bottom washer & nut beneath side sill
                add_bolt_washer("frame", (rod_x, rod_y, 0.86), (0, 0, -1), washer_r=0.026, nut_r=0.016, depth=0.024)
                # Top washer & nut on side plate
                add_bolt_washer("frame", (rod_x, rod_y, PLATE + 0.115), (0, 0, 1), washer_r=0.024, nut_r=0.015, depth=0.018)

            # Carriage bolt heads fastening slats along post outer face (skipping behind lettering boards)
            for z0, z1 in slat_levels(FLOOR + 0.15, PLATE - 0.10):
                zm = 0.5 * (z0 + z1)
                add_rivet("frame", (s * POST_PLANE[1], y, zm), (s, 0, 0), radius=0.0085, height=0.006)

    # --- Corner Steel Reinforcement Bands / Gussets wrapping all 4 corners ---
    for sign in (1, -1):
        yc = sign * HALF
        for zb in (FLOOR - 0.03, 0.5 * (FLOOR + PLATE), PLATE + 0.04):
            add_box("frame", *x((POST_PLANE[0], POST_PLANE[1] + 0.012)),
                    *sorted((yc, yc - sign * 0.24)), zb - 0.042, zb + 0.042, bevel=0.003, grain="Y")
            for ry in (yc - sign * 0.07, yc - sign * 0.17):
                add_rivet("frame", (s * (POST_PLANE[1] + 0.012), ry, zb), (s, 0, 0), radius=0.009, height=0.006)

    # --- Mitered Diagonal Truss Braces + Cast Brace Pockets (recessed 4mm from post face -> zero coplanar artifacts) ---
    brace_plane = (POST_PLANE[0] + 0.002, POST_PLANE[1] - 0.004)
    for top, bottom in BRACES:
        for sign in (1, -1):
            add_prism_yz("paint_body", *x(brace_plane),
                         (sign * top, PLATE), (sign * bottom, FLOOR),
                         POST_W, bevel=0.005, trim_z=(FLOOR + 0.01, PLATE - 0.01))
            # Cast-iron brace pocket at bottom where brace meets side sill
            by = sign * bottom
            add_box("frame", *x((POST_PLANE[0], POST_PLANE[1] + 0.011)),
                    by - 0.085, by + 0.085, FLOOR - 0.04, FLOOR + 0.055, bevel=0.004, grain="Y")

    # --- Beveled Lettering Boards (EXACT outer face at BOARD_PLANE[1] for Definitions.json decals!) ---
    for y0, y1, z0, z1 in BOARDS:
        if s < 0:
            y0, y1 = -y1, -y0
        add_box("paint_body", *x(BOARD_PLANE), y0, y1, z0, z1, bevel=0.004, grain="Y",
                uv_off=(RNG.random(), RNG.random()))
        # Subtle mounting bolt heads near board corners (keeping clear of center lettering text)
        for by in (y0 + 0.06, y1 - 0.06):
            for bz in (z0 + 0.035, z1 - 0.035):
                add_rivet("frame", (s * BOARD_PLANE[1], by, bz), (s, 0, 0), radius=0.0065, height=0.0045)

    # --- Sliding Doors & Complete Hardware ---
    for idx, (d0, d1) in enumerate(doors):
        add_door(s, d0, d1, is_upper=(idx > 0))

    # --- Side Safety Appliances (180-deg rotationally symmetric AAR standard!) ---
    # On +X (s=+1): ladder at +Y (right), grabs at -Y (left).
    # On -X (s=-1): ladder at -Y (right when facing -X), grabs at +Y (left when facing -X).
    g0, g1, gz = C["grabs"]
    l0, l1 = C["ladder"]
    if s < 0:
        g0, g1 = -g1, -g0
        l0, l1 = -l1, -l0

    # Side Grab Irons (left end of each side, 2 horizontal round-bar grabs)
    for z in gz:
        add_grab_iron("frame", (s * POST_PLANE[1], g0, z), (s * POST_PLANE[1], g1, z), (s, 0, 0), standoff=0.058, radius=0.011)

    # Side Ladder (right end of each side: steel flat-bar stiles, standoff brackets, 8 round rungs!)
    lad_x0 = POST_PLANE[1] + 0.045
    lad_x1 = POST_PLANE[1] + 0.072
    lad_z0, lad_z1 = 0.94, EAVE - 0.06
    for yy in (l0, l1):
        # Vertical steel stile
        add_box("frame", *x((lad_x0, lad_x1)), yy - 0.018, yy + 0.018, lad_z0, lad_z1, bevel=0.003, grain="Z")
        # 4 Standoff mounting brackets bolting stile to car side
        for bz in (lad_z0 + 0.14, 1.85, 2.75, lad_z1 - 0.12):
            add_box("frame", *x((POST_PLANE[1] - 0.01, lad_x0 + 0.005)), yy - 0.016, yy + 0.016, bz - 0.022, bz + 0.022, bevel=0.002, grain="X")
            add_rivet("frame", (s * lad_x1, yy, bz), (s, 0, 0), radius=0.008, height=0.005)
    # 8 Round-bar ladder rungs
    n_rungs = 8
    for k in range(n_rungs):
        rz = 1.06 + (lad_z1 - 1.18) * (k / (n_rungs - 1))
        add_cylinder("frame", (s * (lad_x0 + 0.014), l0, rz), (s * (lad_x0 + 0.014), l1, rz),
                     0.011, 0.011, segs=8, cap=True, smooth=True)

    # --- 2 Forged Wrought-Iron Stirrup Sill Steps per Side (one under each corner!) ---
    for st_y0, st_y1 in ((g0 + 0.10, g1 - 0.10), (l0 + 0.04, l1 - 0.04)):
        sy0, sy1 = sorted((st_y0, st_y1))
        step_x = s * (SILL_HALF - 0.015)
        step_bot = 0.56
        # U-shaped bent flat-bar stirrup step hanging from side sill
        add_box("frame", step_x - 0.012, step_x + 0.012, sy0 - 0.018, sy0 + 0.018, step_bot, 0.94, bevel=0.003, grain="Z")
        add_box("frame", step_x - 0.012, step_x + 0.012, sy1 - 0.018, sy1 + 0.018, step_bot, 0.94, bevel=0.003, grain="Z")
        add_box("frame", step_x - 0.022, step_x + 0.022, sy0 - 0.018, sy1 + 0.018, step_bot, step_bot + 0.022, bevel=0.003, grain="Y")
        # Mounting bolts at side sill
        for sy_b in (sy0, sy1):
            add_bolt_washer("frame", (s * SILL_HALF, sy_b, 0.90), (s, 0, 0), washer_r=0.014, nut_r=0.009, depth=0.010)


# ==============================================================================
# 3. ENDS (SLATTED WOOD V-BRACED vs MURPHY DREADNOUGHT STEEL), HAND BRAKE & CUT LEVERS
# ==============================================================================
def gable(s):
    """Solid triangular gable closing each end tightly under the pitched steel roof."""
    bm = BMS["paint_body"]
    foot = EAVE - 0.05
    out_y, in_y = s * HALF, s * (HALF - 0.065)
    rise = RIDGE - (EAVE - 0.01)
    xf = EAVE_HALF * (1.0 - max(0.0, foot - (EAVE - 0.01)) / max(rise, 0.01))
    xf = min(xf, POST_PLANE[1])
    pts = [(-xf, foot), (0.0, foot), (xf, foot), (0.0, RIDGE - 0.005)]
    vo = [bm.verts.new((px, out_y, pz)) for px, pz in pts]
    vi = [bm.verts.new((px, in_y, pz)) for px, pz in pts]
    fs = [
        (vo[0], vo[1], vo[3]), (vo[1], vo[2], vo[3]),
        (vi[0], vi[3], vi[1]), (vi[1], vi[3], vi[2]),
        (vo[0], vo[3], vi[3], vi[0]), (vo[3], vo[2], vi[2], vi[3]),
        (vo[0], vi[0], vi[1], vo[1]), (vo[1], vi[1], vi[2], vo[2]),
    ]
    faces = [bm.faces.new(tuple(reversed(f)) if s < 0 else f) for f in fs]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.smooth = False
    apply_box_uvs(bm, UVS["paint_body"], faces, grain_axis="X", scale=0.65)


def add_dreadnought_corrugation(s, z_center, rib_h, rib_depth, x_span):
    """Smoothly sculpted tapered Murphy Dreadnought horizontal pressed-steel corrugation."""
    bm = BMS["paint_body"]
    y_base = s * (HALF - 0.016)
    n_x = 18
    # 5-point vertical cross-section profile (rounded trapezoidal pressed steel rib)
    prof_z = (-0.50, -0.32, 0.0, 0.32, 0.50)
    prof_d = (0.00, 0.85, 1.00, 0.85, 0.00)

    rings = []
    for ix in range(n_x + 1):
        t = ix / n_x  # 0 .. 1 from -x_span to +x_span
        px = -x_span + 2.0 * x_span * t
        # Smooth teardrop taper at the outer 12% of each end
        edge_dist = min(t, 1.0 - t) / 0.14
        taper = 1.0 if edge_dist >= 1.0 else math.sin(edge_dist * math.pi * 0.5) ** 1.4
        row = []
        for pz_u, pd_u in zip(prof_z, prof_d):
            pz = z_center + pz_u * rib_h * (0.35 + 0.65 * taper)
            py = y_base + s * (pd_u * rib_depth * taper)
            row.append(bm.verts.new((px, py, pz)))
        rings.append(row)

    faces = []
    for ix in range(n_x):
        r0, r1 = rings[ix], rings[ix + 1]
        for k in range(len(prof_z) - 1):
            quad = (r0[k], r1[k], r1[k + 1], r0[k + 1])
            if s < 0:
                quad = tuple(reversed(quad))
            faces.append(bm.faces.new(quad))

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    uv_layer = UVS["paint_body"]
    for f in faces:
        f.smooth = True
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (co.x * 0.7, co.z * 0.7)


def add_hand_brake(s):
    """Museum-grade Ajax/Equipco vertical-wheel geared hand brake, brake chain, bell crank,
    3-plank slatted brake step platform with gusseted brackets, and air brake retainer valve."""
    r = 0.275
    cx = -0.62
    cz = EAVE - r - 0.16
    hy = HALF + 0.045  # base plane on B-end face

    # --- Sculpted Cast-Iron Geared Hand Brake Housing (Ajax-style) ---
    # Back mounting flange plate bolted to end
    add_box("frame", cx - 0.145, cx + 0.145, hy - 0.02, hy + 0.024, cz - 0.22, cz + 0.16, bevel=0.005, grain="Z")
    for dx in (-0.115, 0.115):
        for dz in (-0.17, 0.11):
            add_bolt_washer("frame", (cx + dx, hy + 0.024, cz + dz), (0, 1, 0), washer_r=0.016, nut_r=0.010, depth=0.014)
    # Main tapered gear housing body
    add_box("frame", cx - 0.105, cx + 0.105, hy + 0.02, hy + 0.125, cz - 0.17, cz + 0.09, bevel=0.018, grain="Z")
    # Rounded top gear dome
    add_cylinder("frame", (cx, hy + 0.02, cz + 0.05), (cx, hy + 0.135, cz + 0.05), 0.105, 0.092, segs=16, cap=True, smooth=True)
    # Side ratchet release lever
    add_tube_path("frame", [(cx + 0.10, hy + 0.08, cz + 0.02), (cx + 0.19, hy + 0.11, cz + 0.10)], radius=0.011, segs=8)
    add_cylinder("frame", (cx + 0.19, hy + 0.11, cz + 0.10), (cx + 0.21, hy + 0.12, cz + 0.12), 0.018, 0.016, segs=8, smooth=True)

    # --- Contoured 6-Spoke Hand Brake Wheel (dished slightly outward, smooth 32-seg rim) ---
    wy = hy + 0.215
    hub_y = hy + 0.165
    # Shaft from gearbox to wheel hub + protruding threaded end & hex nut
    add_cylinder("frame", (cx, hy + 0.10, cz), (cx, wy + 0.035, cz), 0.026, 0.024, segs=12, smooth=True)
    add_cylinder("frame", (cx, hub_y - 0.015, cz), (cx, hub_y + 0.055, cz), 0.055, 0.048, segs=14, smooth=True)
    add_bolt_washer("frame", (cx, wy + 0.015, cz), (0, 1, 0), washer_r=0.034, nut_r=0.022, depth=0.024)
    # Smooth outer rim torus
    add_torus("frame", (cx, wy, cz), (0, 1, 0), r, 0.020, maj_segs=32, min_segs=10)
    # 6 Tapered slightly-dished spokes from hub to rim
    for k in range(6):
        ang = math.pi / 6.0 + k * math.pi / 3.0
        p_hub = (cx + 0.042 * math.cos(ang), hub_y + 0.025, cz + 0.042 * math.sin(ang))
        p_rim = (cx + (r - 0.01) * math.cos(ang), wy, cz + (r - 0.01) * math.sin(ang))
        add_cylinder("frame", p_hub, p_rim, 0.016, 0.011, segs=8, cap=True, smooth=True)

    # --- Brake Chain, Vertical Rod & End-Sill Bell Crank ---
    step_z = C["brake"][1]
    # Vertical brake rod / chain descending from gearbox down to bell crank on end sill
    add_cylinder("frame", (cx, hy + 0.065, 0.94), (cx, hy + 0.065, cz - 0.17), 0.014, 0.014, segs=8, smooth=True)
    # Sculpted chain links along the upper visible drop below gearbox
    lz = cz - 0.22
    toggle = 0
    while lz > step_z + 0.08:
        axis_n = (1, 0, 0) if toggle % 2 == 0 else (0, 1, 0)
        add_torus("frame", (cx, hy + 0.065, lz), axis_n, 0.018, 0.0055, maj_segs=10, min_segs=5)
        lz -= 0.032
        toggle += 1
    # Rod guide bracket midway down
    add_box("frame", cx - 0.055, cx + 0.055, HALF, hy + 0.09, 1.72, 1.76, bevel=0.003, grain="X")
    # Cast-iron Bell Crank housing on end sill (converts vertical chain pull to horizontal underframe rod)
    add_box("frame", cx - 0.085, cx + 0.085, HALF, hy + 0.105, 0.86, 1.04, bevel=0.006, grain="X")
    add_cylinder("frame", (cx - 0.09, hy + 0.06, 0.95), (cx + 0.09, hy + 0.06, 0.95), 0.022, 0.022, segs=10, smooth=True)

    # --- 3-Plank Slatted Brake Step Platform with Steel Angle Frame & Gusseted Brackets ---
    bx0, bx1 = -0.98, -0.26
    by0, by1 = HALF + 0.105, HALF + 0.365
    # Perimeter steel angle frame (non-overlapping corners)
    add_box("frame", bx0 - 0.015, bx1 + 0.015, by0, by0 + 0.020, step_z - 0.022, step_z + 0.022, bevel=0.002, grain="X")
    add_box("frame", bx0 - 0.015, bx1 + 0.015, by1 - 0.020, by1, step_z - 0.022, step_z + 0.022, bevel=0.002, grain="X")
    add_box("frame", bx0 - 0.015, bx0 + 0.010, by0 + 0.020, by1 - 0.020, step_z - 0.022, step_z + 0.022, bevel=0.002, grain="Y")
    add_box("frame", bx1 - 0.010, bx1 + 0.015, by0 + 0.020, by1 - 0.020, step_z - 0.022, step_z + 0.022, bevel=0.002, grain="Y")
    # 3 Individual beveled wooden platform planks with air gaps (clear of vertical brake chain behind step!)
    for k in range(3):
        py0 = by0 + 0.022 + k * 0.076
        py1 = py0 + 0.064
        add_box("paint_body", bx0 + 0.008, bx1 - 0.008, py0, py1, step_z, step_z + 0.026, bevel=0.003, grain="X")
    # 2 Gusseted triangular steel support brackets underneath brake step
    for sx_b in (bx0 + 0.06, bx1 - 0.06):
        add_box("frame", sx_b - 0.015, sx_b + 0.015, HALF, by1 - 0.01, step_z - 0.044, step_z - 0.002, bevel=0.002, grain="Y")
        add_box("frame", sx_b - 0.015, sx_b + 0.015, HALF, HALF + 0.040, step_z - 0.26, step_z - 0.044, bevel=0.002, grain="Z")
        add_prism_yz("frame", sx_b - 0.012, sx_b + 0.012, (HALF + 0.03, step_z - 0.24), (by1 - 0.03, step_z - 0.035), 0.030, bevel=0.002)
        add_rivet("frame", (sx_b, HALF + 0.040, step_z - 0.14), (0, 1, 0), radius=0.007, height=0.005)

    # --- Air Brake Retainer Valve & Vertical Steel Pipe (right beside hand brake) ---
    rx = -0.22
    rz = cz - 0.05
    # Retainer valve cast body & weighted handle
    add_cylinder("frame", (rx, hy + 0.045, rz - 0.065), (rx, hy + 0.045, rz + 0.055), 0.028, 0.026, segs=10, smooth=True)
    add_box("frame", rx - 0.032, rx + 0.032, HALF, hy + 0.045, rz - 0.03, rz + 0.03, bevel=0.003, grain="X")
    add_cylinder("frame", (rx, hy + 0.068, rz + 0.01), (rx + 0.055, hy + 0.075, rz - 0.025), 0.008, 0.007, segs=6, smooth=True)
    # Vertical retainer pipe down to end sill with 3 pipe clamps
    add_tube_path("frame", [
        (rx, hy + 0.042, rz - 0.06),
        (rx, hy + 0.042, 0.90),
        (rx, HALF - 0.14, 0.84),
    ], radius=0.010, segs=8)
    for cz_c in (1.45, 2.25, 3.00):
        add_box("frame", rx - 0.026, rx + 0.026, HALF, hy + 0.055, cz_c - 0.014, cz_c + 0.014, bevel=0.002, grain="X")


def add_uncoupling_lever(s):
    """Authentic bent round-bar AAR uncoupling lever (cut lever) with operating crank handle
    and mounting brackets on the end sill."""
    # Operating handle is always on the LEFT when facing the end -> x = -s * 1.18
    lx_out = -s * (SILL_HALF - 0.12)
    lx_in = -s * 0.22
    ly = s * (HALF + 0.068)
    lz = 0.92
    # Main bent lever rod: hanging grip handle -> horizontal shaft -> coupler pin crank
    add_tube_path("frame", [
        (lx_out - s * 0.03, ly + s * 0.02, lz - 0.28),
        (lx_out, ly + s * 0.02, lz - 0.08),
        (lx_out, ly, lz),
        (lx_in, ly, lz),
        (lx_in + s * 0.08, ly + s * 0.09, lz - 0.04),
        (0.0, ly + s * 0.12, lz - 0.06),
    ], radius=0.011, segs=8)
    # 2 Mounting brackets bolted to end sill
    for bx in (lx_out + s * 0.10, lx_in - s * 0.14):
        add_box("frame", bx - 0.018, bx + 0.018, s * HALF, ly + s * 0.025, lz - 0.032, lz + 0.032, bevel=0.002, grain="Y")
        add_rivet("frame", (bx, s * (HALF + 0.008), lz + 0.02), (0, s, 0), radius=0.008, height=0.005)


def end(s):
    """One end: s = +1 the B-end (+Y), s = -1 the A-end (-Y)."""
    def y(a, b):
        return sorted((s * a, s * b))

    corner = SLAT_PLANE[1] + 0.015

    if C["steel_ends"]:
        # --- Murphy Two-Piece Dreadnought Pressed-Steel Corrugated End (36000 Double-Deck) ---
        # Backing steel end plate
        add_box("paint_body", -POST_PLANE[1], POST_PLANE[1], *y(HALF - 0.055, HALF - 0.015), FLOOR - 0.04, EAVE - 0.02, bevel=0.003, grain="X")
        # Heavy flanged horizontal riveted lap seam joining upper & lower pressed-steel sheets
        seam_z = FLOOR + (PLATE - FLOOR) * 0.48
        add_box("paint_body", -POST_PLANE[1] + 0.06, POST_PLANE[1] - 0.06, *y(HALF - 0.018, HALF + 0.012), seam_z - 0.035, seam_z + 0.035, bevel=0.004, grain="X")
        xr = -POST_PLANE[1] + 0.16
        while xr <= POST_PLANE[1] - 0.16:
            add_rivet("paint_body", (xr, s * (HALF + 0.012), seam_z), (0, s, 0), radius=0.009, height=0.007)
            xr += 0.13
        # 6 lower major Dreadnought corrugations + 6 upper corrugations
        lower_zs = [FLOOR + 0.16 + k * 0.185 for k in range(6)]
        upper_zs = [seam_z + 0.16 + k * 0.185 for k in range(6)]
        for zc in lower_zs:
            if zc < seam_z - 0.07:
                add_dreadnought_corrugation(s, zc, rib_h=0.115, rib_depth=0.062, x_span=POST_PLANE[1] - 0.11)
        for zc in upper_zs:
            if zc < PLATE - 0.03:
                add_dreadnought_corrugation(s, zc, rib_h=0.105, rib_depth=0.052, x_span=POST_PLANE[1] - 0.11)
        # Top steel end fascia angle
        add_box("paint_body", -POST_PLANE[1], POST_PLANE[1], *y(HALF - 0.04, HALF + 0.022), PLATE + 0.02, EAVE - 0.02, bevel=0.004, grain="X")
        # Heavy steel corner angle posts with vertical rivet rows
        for xx in (-corner, corner):
            add_box("paint_body", xx - 0.075, xx + 0.075, *y(HALF - 0.02, HALF + 0.045), FLOOR - 0.02, EAVE - 0.03, bevel=0.004, grain="Z")
            zr = FLOOR + 0.10
            while zr < EAVE - 0.08:
                add_rivet("paint_body", (xx, s * (HALF + 0.045), zr), (0, s, 0), radius=0.0085, height=0.006)
                zr += 0.16
    else:
        # --- V-Braced Slatted Wood End (39000 Single-Deck) ---
        for z0, z1 in slat_levels(FLOOR, PLATE):
            j = RNG.uniform(-0.0018, 0.0018)
            add_box("paint_body", -SLAT_PLANE[0], SLAT_PLANE[0], *y(HALF - 0.06, HALF - 0.015 + j), z0, z1,
                    bevel=0.004, grain="X", uv_off=(RNG.random(), RNG.random()))
        # Top end plate & upper fascia
        add_box("paint_body", -POST_PLANE[1], POST_PLANE[1], *y(HALF - 0.075, HALF + 0.015), PLATE, EAVE - 0.02, bevel=0.004, grain="X")
        # Corner posts & twin heavy center end posts + cast post pockets + slat bolts
        for xx in (-corner, corner, -0.40, 0.40):
            pw = 0.145 if abs(xx) > 1.0 else 0.135
            add_box("paint_body", xx - pw / 2, xx + pw / 2, *y(HALF - 0.02, HALF + 0.062), FLOOR - 0.01, PLATE + 0.04,
                    bevel=0.005, grain="Z", uv_off=(RNG.random(), RNG.random()))
            # Cast-iron end post pocket on end sill
            add_box("frame", xx - pw / 2 - 0.016, xx + pw / 2 + 0.016, *y(HALF - 0.02, HALF + 0.075), FLOOR - 0.10, FLOOR + 0.075, bevel=0.004, grain="Z")
            add_bolt_washer("frame", (xx, s * (HALF + 0.075), FLOOR - 0.03), (0, s, 0), washer_r=0.015, nut_r=0.010, depth=0.012)
            for z0, z1 in slat_levels(FLOOR + 0.16, PLATE - 0.10):
                add_rivet("frame", (xx, s * (HALF + 0.062), 0.5 * (z0 + z1)), (0, s, 0), radius=0.0085, height=0.006)
        # Vertical end tie rods beside center posts
        for rx in (-0.31, 0.31):
            ry = s * (HALF + 0.028)
            add_cylinder("frame", (rx, ry, 0.82), (rx, ry, PLATE + 0.10), 0.011, 0.011, segs=8, smooth=True)
            add_bolt_washer("frame", (rx, ry, 0.85), (0, 0, -1), washer_r=0.024, nut_r=0.015, depth=0.020)
        # Mitered V-braces from upper outer corners down to center post feet (recessed 4mm -> zero coplanar artifacts)
        for sign in (1, -1):
            add_prism_xz("paint_body", *y(HALF - 0.018, HALF + 0.058),
                         (sign * 1.20, PLATE), (sign * 0.42, FLOOR),
                         POST_W, bevel=0.005, trim_z=(FLOOR + 0.01, PLATE - 0.01))
        # End steel corner straps wrapping around corners
        for sx in (-1, 1):
            for zb in (FLOOR - 0.03, 0.5 * (FLOOR + PLATE), PLATE + 0.04):
                add_box("frame", *sorted((sx * POST_PLANE[1], sx * (POST_PLANE[1] - 0.24))),
                        *y(HALF + 0.050, HALF + 0.074), zb - 0.042, zb + 0.042, bevel=0.003, grain="X")
                for rx in (sx * (POST_PLANE[1] - 0.07), sx * (POST_PLANE[1] - 0.17)):
                    add_rivet("frame", (rx, s * (HALF + 0.074), zb), (0, s, 0), radius=0.009, height=0.006)
        # Small upper end lettering board between center posts (classic D&RGW detail!)
        add_box("paint_body", -0.34, 0.34, *y(HALF + 0.055, HALF + 0.082), PLATE - 0.58, PLATE - 0.22, bevel=0.003, grain="X")

    gable(s)

    # --- End Ladder (around the corner from each side ladder: +X on B-end, -X on A-end!) ---
    lx0, lx1 = sorted((s * 0.62, s * 1.06))
    ey_base = HALF + (0.045 if C["steel_ends"] else 0.065)
    lad_y0, lad_y1 = ey_base + 0.045, ey_base + 0.072
    lad_z0, lad_z1 = 0.94, EAVE - 0.04
    for xx in (lx0, lx1):
        add_box("frame", xx - 0.018, xx + 0.018, *y(lad_y0, lad_y1), lad_z0, lad_z1, bevel=0.003, grain="Z")
        for bz in (lad_z0 + 0.14, 1.85, 2.75, lad_z1 - 0.12):
            add_box("frame", xx - 0.016, xx + 0.016, *y(ey_base - 0.015, lad_y0 + 0.005), bz - 0.022, bz + 0.022, bevel=0.002, grain="Y")
            add_rivet("frame", (xx, s * lad_y1, bz), (0, s, 0), radius=0.008, height=0.005)
    n_rungs = 8
    for k in range(n_rungs):
        rz = 1.06 + (lad_z1 - 1.16) * (k / (n_rungs - 1))
        add_cylinder("frame", (lx0, s * (lad_y0 + 0.014), rz), (lx1, s * (lad_y0 + 0.014), rz),
                     0.011, 0.011, segs=8, cap=True, smooth=True)

    # --- End Grab Irons on opposite half (near bottom sill for brakemen) ---
    gx0, gx1 = sorted((-s * 0.58, -s * 1.12))
    add_grab_iron("frame", (gx0, s * ey_base, 1.24), (gx1, s * ey_base, 1.24), (0, s, 0), standoff=0.060, radius=0.011)
    if s < 0:  # A-end gets a second upper grab iron on the non-ladder side
        add_grab_iron("frame", (gx0, s * ey_base, 1.66), (gx1, s * ey_base, 1.66), (0, s, 0), standoff=0.060, radius=0.011)

    # --- Uncoupling Lever (both ends) ---
    add_uncoupling_lever(s)

    # --- B-End Geared Hand Brake, Brake Step & Retainer Valve ---
    if s > 0:
        add_hand_brake(s)


# ==============================================================================
# 4. MURPHY RAISED-PANEL STEEL ROOF, 3-PLANK RUNNING BOARD & LATERAL WALKWAYS
# ==============================================================================
def roof():
    n_bays = C["roof_bays"]
    bay_len = (2.0 * ROOF_HALF_LEN) / n_bays
    eave_z = EAVE - 0.01

    # --- Pitched Base Steel Roof Sheets (left & right slopes) ---
    for sign in (1, -1):
        add_prism_xz("roof", -ROOF_HALF_LEN, ROOF_HALF_LEN,
                     (sign * EAVE_HALF, eave_z), (0.0, RIDGE), 0.032, bevel=0.003)

    # --- Bent Eave Flashing / Drip Edge & End Roof Overhang Trim ---
    for sign in (1, -1):
        add_box("roof", *sorted((sign * (EAVE_HALF - 0.018), sign * (EAVE_HALF + 0.014))),
                -ROOF_HALF_LEN - 0.01, ROOF_HALF_LEN + 0.01, eave_z - 0.048, eave_z + 0.012, bevel=0.003, grain="Y")
    for sy in (-1, 1):
        for sign in (1, -1):
            add_prism_xz("roof", *sorted((sy * ROOF_HALF_LEN, sy * (ROOF_HALF_LEN - 0.028))),
                         (sign * EAVE_HALF, eave_z - 0.025), (0.0, RIDGE - 0.020), 0.035, bevel=0.002)

    # --- Murphy Raised Pressed-Steel Roof Panels (12 sculpted raised panels per slope!) ---
    for i in range(n_bays):
        y0 = -ROOF_HALF_LEN + i * bay_len + 0.09
        y1 = -ROOF_HALF_LEN + (i + 1) * bay_len - 0.09
        for sign in (1, -1):
            x_in, x_out = 0.14, EAVE_HALF - 0.12
            add_prism_xz("roof", y0, y1,
                         (sign * x_out, roof_z_at_x(x_out) + 0.013),
                         (sign * x_in, roof_z_at_x(x_in) + 0.013),
                         0.014, bevel=0.004)

    # --- Standing Seam Roof Ribs + Riveted Eave Seam Caps ---
    for i in range(1, n_bays):
        yy = -ROOF_HALF_LEN + i * bay_len
        for sign in (1, -1):
            # Main standing seam cap
            add_prism_xz("roof", yy - 0.022, yy + 0.022,
                         (sign * (EAVE_HALF + 0.01), eave_z + 0.028), (0.0, RIDGE + 0.036),
                         0.034, bevel=0.005)
            # Eave clip cap at outer tip of seam
            add_box("roof", *sorted((sign * (EAVE_HALF - 0.04), sign * (EAVE_HALF + 0.022))),
                    yy - 0.034, yy + 0.034, eave_z - 0.032, eave_z + 0.036, bevel=0.004, grain="Y")

    # --- Ridge Cap Strip ---
    add_box("roof", -0.055, 0.055, -ROOF_HALF_LEN, ROOF_HALF_LEN, RIDGE + 0.008, RIDGE + 0.042, bevel=0.005, grain="Y")

    # --- Authentic 3-Plank Longitudinal Wooden Running Board on Saddle Cleats ---
    rb_half_len = ROOF_HALF_LEN + 0.12  # slight prototypical overhang past roof ends
    plank_w = 0.172
    plank_gap = 0.026
    plank_t = 0.034
    rb_z1 = TOP
    rb_z0 = TOP - plank_t
    # Transverse saddle cleats / steel Z-brackets supporting running board above ridge & seams
    for i in range(n_bays + 1):
        cy = -ROOF_HALF_LEN + 0.16 + (2.0 * ROOF_HALF_LEN - 0.32) * (i / n_bays)
        # Saddle block sitting on roof slopes up to underside of planks
        add_box("frame", -0.295, 0.295, cy - 0.024, cy + 0.024, RIDGE + 0.005, rb_z0 + 0.004, bevel=0.003, grain="X")
        # Outer saddle feet reaching down onto the sloped roof panels
        for sign in (1, -1):
            add_box("frame", *sorted((sign * 0.20, sign * 0.295)), cy - 0.024, cy + 0.024,
                    roof_z_at_x(0.28), RIDGE + 0.015, bevel=0.003, grain="Z")
    # 3 Individual beveled longitudinal running board planks (daylight passes between them!)
    for idx, px in enumerate((-plank_w - plank_gap, 0.0, plank_w + plank_gap)):
        add_box("roof", px - plank_w / 2, px + plank_w / 2, -rb_half_len, rb_half_len, rb_z0, rb_z1,
                bevel=0.004, grain="Y", uv_off=(RNG.random(), RNG.random()))
    # Forged steel end support brackets holding up the overhanging ends of the running board
    for sy in (-1, 1):
        for sx in (-0.21, 0.21):
            add_prism_yz("frame", sx - 0.016, sx + 0.016,
                         (sy * (HALF + 0.01), RIDGE - 0.12), (sy * (rb_half_len - 0.04), rb_z0 + 0.005),
                         0.028, bevel=0.003)

    # --- Latitudinal (Lateral) Roof Walkways at BOTH Ends (open steel bracket frame + 3 beveled planks!) ---
    # B-end (+Y) has ladders on +X; A-end (-Y) has ladders on -X -> lat_x_sign = sy
    for sy in (1, -1):
        x_in = sy * (plank_w * 1.5 + plank_gap + 0.015)
        x_out = sy * (EAVE_HALF - 0.18)
        lx0, lx1 = sorted((x_in, x_out))
        lat_y_c = sy * (ROOF_HALF_LEN - 0.56)
        # 2 Open steel support trusses (slim horizontal crossbar + 3 vertical legs + angled outer brace)
        for cy in (lat_y_c - 0.21, lat_y_c + 0.21):
            # Horizontal top support angle under planks
            add_box("frame", lx0, lx1, cy - 0.016, cy + 0.016, rb_z0 - 0.026, rb_z0, bevel=0.002, grain="X")
            # 3 Slim vertical steel legs down onto the roof slope
            for frac in (0.12, 0.54, 0.94):
                px_leg = x_in + (x_out - x_in) * frac
                rz_leg = roof_z_at_x(px_leg)
                add_box("frame", px_leg - 0.015, px_leg + 0.015, cy - 0.015, cy + 0.015, rz_leg - 0.005, rb_z0 - 0.024, bevel=0.002, grain="Z")
                # Small mounting foot flange on roof
                add_box("frame", px_leg - 0.032, px_leg + 0.032, cy - 0.024, cy + 0.024, rz_leg - 0.002, rz_leg + 0.012, bevel=0.002, grain="X")
            # Diagonal steel gusset strut bracing outer leg to crossbar
            px_o = x_in + (x_out - x_in) * 0.92
            px_m = x_in + (x_out - x_in) * 0.56
            add_prism_xz("frame", cy - 0.010, cy + 0.010,
                         (px_m, roof_z_at_x(px_m) + 0.01), (px_o, rb_z0 - 0.02), 0.020, bevel=0.002)
        # 3 Individual beveled transverse walkway planks
        for k in (-1, 0, 1):
            py = lat_y_c + k * 0.172
            add_box("roof", lx0, lx1, py - 0.072, py + 0.072, rb_z0, rb_z1, bevel=0.004, grain="X",
                    uv_off=(RNG.random(), RNG.random()))

        # --- Roof Grab Irons (completely clear & visible above both side ladder AND end ladder!) ---
        # Grab above side ladder (running lengthwise along outer eave beside lateral walkway)
        gx_side = sy * (EAVE_HALF - 0.085)
        gz_side = roof_z_at_x(EAVE_HALF - 0.085) + 0.014
        add_grab_iron("frame", (gx_side, sy * (ROOF_HALF_LEN - 0.30), gz_side),
                      (gx_side, sy * (ROOF_HALF_LEN - 0.80), gz_side), (0, 0, 1), standoff=0.064, radius=0.011)
        # Grab above end ladder (running crosswise along end edge in front of lateral walkway)
        gy_end = sy * (ROOF_HALF_LEN - 0.13)
        gx_e0, gx_e1 = sorted((sy * 0.58, sy * 1.12))
        gz_e0 = roof_z_at_x(0.58) + 0.014
        gz_e1 = roof_z_at_x(1.12) + 0.014
        add_grab_iron("frame", (gx_e0, gy_end, gz_e0), (gx_e1, gy_end, gz_e1), (0, 0, 1), standoff=0.064, radius=0.011)


# ==============================================================================
# 5. BUILD, EXPORT & MULTI-ANGLE STUDIO PREVIEW RENDERS
# ==============================================================================
def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    init_bmeshes()
    underframe()
    side(1)
    side(-1)
    end(1)
    end(-1)
    roof()

    obs = []
    for name in MAT_NAMES:
        bm = BMS[name]
        if len(bm.verts) == 0:
            bm.free()
            continue
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        m = bpy.data.materials.new(name)
        me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        obs.append(ob)

    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    car = bpy.context.active_object
    car.name = "stockcar"

    lo = Vector([min(v.co[i] for v in car.data.vertices) for i in range(3)])
    hi = Vector([max(v.co[i] for v in car.data.vertices) for i in range(3)])
    tris = sum(len(p.vertices) - 2 for p in car.data.polygons)
    print(f"CAR [{VARIANT}] length={hi.y - lo.y:.3f}m width={hi.x - lo.x:.3f}m height={hi.z:.3f}m "
          f"verts={len(car.data.vertices)} tris={tris}")

    out_name = "stockcar" if VARIANT == "single" else "stockcar-double"
    obj_path = os.path.join(OUT, out_name + ".obj")
    bpy.ops.wm.obj_export(
        filepath=obj_path,
        export_selected_objects=True,
        export_materials=True,
        export_uv=True,
        export_normals=True,
        forward_axis="Y",
        up_axis="Z",
        export_triangulated_mesh=True,
        apply_transform=False,
    )
    print("EXPORTED:", obj_path, os.path.getsize(obj_path), "bytes")
    return car


def setup_preview_material(m, base_col, roughness, metallic, tex_prefix):
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    base_path = os.path.join(TEX_DIR, f"{tex_prefix}_base.png") if TEX_DIR else None
    norm_path = os.path.join(TEX_DIR, f"{tex_prefix}_normal_rgb.png") if TEX_DIR else None

    if base_path and os.path.exists(base_path):
        img_node = nt.nodes.new("ShaderNodeTexImage")
        img_node.image = bpy.data.images.load(base_path)
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = (*base_col, 1.0)
        nt.links.new(img_node.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*base_col, 1.0)

    if norm_path and os.path.exists(norm_path):
        n_img = nt.nodes.new("ShaderNodeTexImage")
        n_img.image = bpy.data.images.load(norm_path)
        n_img.image.colorspace_settings.name = "Non-Color"
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.85
        nt.links.new(n_img.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def preview(car):
    # Slightly lifted studio albedo so black D&RGW details & wood grain read crisply in inspection renders
    mat_specs = {
        "paint_body": ((0.065, 0.058, 0.055), 0.78, 0.00, "wood_body"),
        "roof":       ((0.055, 0.055, 0.058), 0.68, 0.08, "roof_steel"),
        "frame":      ((0.042, 0.044, 0.048), 0.58, 0.22, "frame_iron"),
        "wood_floor": ((0.950, 0.920, 0.880), 0.86, 0.00, "wood_floor"),
    }
    for m in car.data.materials:
        spec = mat_specs.get(m.name, ((0.2, 0.2, 0.2), 0.7, 0.0, None))
        setup_preview_material(m, *spec)

    # Studio sky + warm key sun + subtle cool rim light
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.76, 0.82, 0.90, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.15

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(48), math.radians(12), math.radians(52))
    sun.data.energy = 4.2
    sun.data.angle = math.radians(1.5)

    rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "SUN"))
    bpy.context.collection.objects.link(rim)
    rim.rotation_euler = (math.radians(65), math.radians(0), math.radians(-130))
    rim.data.energy = 1.4
    rim.data.color = (0.85, 0.92, 1.0)

    # Subtle ground plane for contact shadow
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.58, 0.60, 0.62, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(gm)

    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "GPU"
    s.cycles.samples = 48
    s.cycles.use_denoising = True
    # Enable CUDA/OPTIX if available, gracefully fall back to CPU if headless GPU fails
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                if any(d.type == dev_type for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    break
            except Exception:
                continue
    except Exception:
        s.cycles.device = "CPU"

    s.render.resolution_x, s.render.resolution_y = 1800, 900
    views = (
        ("q",     (10.5, 11.5, 4.6), (0.0, 0.6, 2.2), 45),
        ("side",  (18.5,  0.0, 2.3), (0.0, 0.0, 2.3), 50),
        ("bend",  ( 3.2, 10.5, 3.0), (0.0, 5.5, 2.3), 45),
        ("door",  ( 5.2,  0.8, 2.5), (1.3, 0.3, 2.3), 50),
        ("roof",  ( 6.8,  8.5, 6.8), (0.0, 1.8, 3.8), 45),
        ("under", ( 5.5, -5.2, 0.9), (0.0, -2.5, 1.0), 40),
    )
    for name, loc, target, lens in views:
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        cam.data.lens = lens
        bpy.context.collection.objects.link(cam)
        cam.location = loc
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        s.camera = cam
        s.render.filepath = os.path.join(OUT, f"{VARIANT}-{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    car = build()
    if DO_PREVIEW:
        preview(car)
