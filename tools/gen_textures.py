"""Generates seamlessly tileable PBR textures (BaseColor + Unity DXT5nm Normal Map)
for the D&RGW stock cars into RioGrandeStock/Textures/.

Materials:
  - wood_body:  weathered painted sawn timber (near-white base for StylePainter tinting)
  - roof_steel: rolled & weathered painted steel sheets (near-white base for tinting)
  - frame_iron: cast/forged iron & structural steel (near-white base for tinting)
  - wood_floor: unpainted weathered gray-brown oak/pine interior floor & deck planks

Normal maps are packed in Unity desktop DXT5nm layout (R=255, G=ny, B=255, A=nx) so
Unity's UnpackNormalAG / UnpackNormalmapRGorAG unpacks them directly when loaded at
runtime with linear=true. Pass --rgb-out <dir> to also write standard RGB normal maps
for Blender preview renders.
"""
import argparse
import os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "..", "RioGrandeStock", "Textures")
SIZE = 1024


def periodic_noise(shape, freq_y, freq_x, rng):
    """Smooth bilinear/bicubic-interpolated periodic value noise on [0, 1)."""
    H, W = shape
    grid = rng.random((freq_y, freq_x)).astype(np.float32)
    ys = np.linspace(0, freq_y, H, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, freq_x, W, endpoint=False, dtype=np.float32)
    yi = np.floor(ys).astype(np.int32)
    xi = np.floor(xs).astype(np.int32)
    yf = ys - yi
    xf = xs - xi
    # Quintic smoothstep for C2 continuity
    sy = yf * yf * yf * (yf * (yf * 6.0 - 15.0) + 10.0)
    sx = xf * xf * xf * (xf * (xf * 6.0 - 15.0) + 10.0)
    y0 = yi % freq_y
    y1 = (yi + 1) % freq_y
    x0 = xi % freq_x
    x1 = (xi + 1) % freq_x
    c00 = grid[y0[:, None], x0[None, :]]
    c10 = grid[y0[:, None], x1[None, :]]
    c01 = grid[y1[:, None], x0[None, :]]
    c11 = grid[y1[:, None], x1[None, :]]
    a = c00 + (c10 - c00) * sx[None, :]
    b = c01 + (c11 - c01) * sx[None, :]
    return a + (b - a) * sy[:, None]


def fbm(shape, octaves, rng):
    """octaves: list of (freq_y, freq_x, weight)."""
    acc = np.zeros(shape, dtype=np.float32)
    wsum = 0.0
    for fy, fx, w in octaves:
        acc += periodic_noise(shape, fy, fx, rng) * w
        wsum += w
    return acc / max(wsum, 1e-6)


def height_to_normals(h, strength):
    """Derive OpenGL tangent-space normals (nx, ny, nz) from tileable heightmap h."""
    dh_du = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    # Row 0 is V=1 (top), so +V is row-1
    dh_dv = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) * 0.5
    nx = -dh_du * strength
    ny = -dh_dv * strength
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    return nx * inv_len, ny * inv_len, nz * inv_len


def save_normal(nx, ny, nz, path_dxt5nm, path_rgb=None):
    nx_b = np.clip(np.rint((nx * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    ny_b = np.clip(np.rint((ny * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    nz_b = np.clip(np.rint((nz * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    ones = np.full_like(nx_b, 255)
    # Unity desktop DXT5nm: R=255, G=ny, B=255, A=nx
    dxt = np.stack([ones, ny_b, ones, nx_b], axis=-1)
    Image.fromarray(dxt, mode="RGBA").save(path_dxt5nm, optimize=True)
    if path_rgb is not None:
        rgb = np.stack([nx_b, ny_b, nz_b], axis=-1)
        Image.fromarray(rgb, mode="RGB").save(path_rgb, optimize=True)


def save_base(rgb_float, path):
    arr = np.clip(np.rint(rgb_float * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(arr, mode="RGB").save(path, optimize=True)


def gen_wood_body(out_dir, rgb_dir):
    """Weathered painted sawn timber: grain runs horizontally along U."""
    rng = np.random.default_rng(39000)
    shape = (SIZE, SIZE)

    # Low-frequency warp for natural wood grain undulation
    warp = fbm(shape, [(4, 2, 1.0), (8, 4, 0.5), (16, 8, 0.25)], rng)
    v = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)[:, None]
    u = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)[None, :]

    # Periodic growth-ring bands running mostly along U
    phase = (v * 14.0 + warp * 1.45) * (2.0 * np.pi)
    rings = 0.5 + 0.5 * np.sin(phase + 0.35 * np.sin(2.0 * phase))

    # Fine elongated wood fibers along U
    fibers = fbm(shape, [
        (48, 4, 0.45),
        (96, 8, 0.35),
        (192, 16, 0.22),
        (256, 32, 0.14),
    ], rng)

    # Subtle weathered paint brush / chalk / dust blotches
    weather = fbm(shape, [(6, 6, 0.5), (14, 14, 0.35), (32, 32, 0.2)], rng)
    # Fine horizontal checks / hairline wood cracks
    crack_src = fbm(shape, [(128, 6, 0.6), (256, 12, 0.4)], rng)
    cracks = np.clip((0.26 - crack_src) / 0.26, 0.0, 1.0) ** 2.2

    # Heightmap for normal map
    height = (
        0.32 * rings
        + 0.48 * fibers
        - 0.38 * cracks
        + 0.10 * weather
    )
    nx, ny, nz = height_to_normals(height, strength=4.2)

    # Near-white base color (0.83..1.00) so StylePainter _BaseColor tinting stays true
    # while showing authentic wood grain & slight weathering on every color!
    val = 0.87 + 0.10 * fibers + 0.05 * rings - 0.09 * cracks - 0.04 * (1.0 - weather)
    # Subtle warm/cool timber micro-tint
    r = np.clip(val * 1.005, 0.72, 1.0)
    g = np.clip(val * 1.000, 0.72, 1.0)
    b = np.clip(val * 0.992, 0.72, 1.0)
    save_base(np.stack([r, g, b], axis=-1), os.path.join(out_dir, "wood_body_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "wood_body_normal.png"),
                os.path.join(rgb_dir, "wood_body_normal_rgb.png") if rgb_dir else None)


def gen_roof_steel(out_dir, rgb_dir):
    """Pressed & rolled galvanized/painted steel roof sheets with subtle rain streaking."""
    rng = np.random.default_rng(39065)
    shape = (SIZE, SIZE)

    # Subtle oil-canning undulation + rolled steel grain + rain streaks along V
    oilcan = fbm(shape, [(4, 4, 0.6), (8, 8, 0.4)], rng)
    streaks = fbm(shape, [(8, 48, 0.5), (16, 96, 0.35), (32, 192, 0.2)], rng)
    pitting = fbm(shape, [(64, 64, 0.5), (128, 128, 0.35), (256, 256, 0.25)], rng)

    height = 0.28 * oilcan + 0.22 * streaks + 0.50 * pitting
    nx, ny, nz = height_to_normals(height, strength=2.4)

    val = 0.84 + 0.10 * streaks + 0.06 * oilcan + 0.04 * (pitting - 0.5)
    # Faint soot/oxide warmth
    r = np.clip(val * 1.008, 0.74, 1.0)
    g = np.clip(val * 1.000, 0.74, 1.0)
    b = np.clip(val * 0.992, 0.74, 1.0)
    save_base(np.stack([r, g, b], axis=-1), os.path.join(out_dir, "roof_steel_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "roof_steel_normal.png"),
                os.path.join(rgb_dir, "roof_steel_normal_rgb.png") if rgb_dir else None)


def gen_frame_iron(out_dir, rgb_dir):
    """Cast/forged iron & structural steel underframe and hardware."""
    rng = np.random.default_rng(36060)
    shape = (SIZE, SIZE)

    coarse = fbm(shape, [(8, 8, 0.5), (16, 16, 0.35), (32, 32, 0.25)], rng)
    sandcast = fbm(shape, [(64, 64, 0.45), (128, 128, 0.35), (256, 256, 0.30)], rng)
    # Fine pitting
    pits = np.clip((0.32 - sandcast) / 0.32, 0.0, 1.0) ** 1.8

    height = 0.35 * coarse + 0.55 * sandcast - 0.30 * pits
    nx, ny, nz = height_to_normals(height, strength=3.2)

    # Slightly dusty/weathered near-white so frame tinting preserves subtle iron grit
    val = 0.82 + 0.12 * coarse + 0.06 * sandcast - 0.08 * pits
    r = np.clip(val * 1.015, 0.70, 1.0)
    g = np.clip(val * 1.000, 0.70, 1.0)
    b = np.clip(val * 0.985, 0.70, 1.0)
    save_base(np.stack([r, g, b], axis=-1), os.path.join(out_dir, "frame_iron_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "frame_iron_normal.png"),
                os.path.join(rgb_dir, "frame_iron_normal_rgb.png") if rgb_dir else None)


def gen_wood_floor(out_dir, rgb_dir):
    """Unpainted weathered timber floor & upper deck planks (natural gray-brown oak/pine)."""
    rng = np.random.default_rng(5793)
    shape = (SIZE, SIZE)

    warp = fbm(shape, [(4, 2, 1.0), (8, 4, 0.5)], rng)
    v = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)[:, None]
    phase = (v * 18.0 + warp * 1.6) * (2.0 * np.pi)
    rings = 0.5 + 0.5 * np.sin(phase)

    fibers = fbm(shape, [(64, 4, 0.45), (128, 8, 0.35), (256, 16, 0.25)], rng)
    wear = fbm(shape, [(6, 6, 0.5), (16, 16, 0.35), (48, 48, 0.2)], rng)
    crack_src = fbm(shape, [(128, 6, 0.6), (256, 12, 0.4)], rng)
    cracks = np.clip((0.28 - crack_src) / 0.28, 0.0, 1.0) ** 2.0

    # Subtle plank-to-plank shade bands (4 planks per tile along V)
    plank_idx = (np.floor(v * 4.0).astype(np.int32) % 4)
    plank_shade = np.array([0.96, 1.04, 0.91, 1.01], dtype=np.float32)[plank_idx]

    height = 0.30 * rings + 0.50 * fibers - 0.45 * cracks + 0.12 * wear
    nx, ny, nz = height_to_normals(height, strength=5.0)

    # Weathered barnwood / livestock-car oak palette (warm gray-brown)
    tone = (0.78 + 0.16 * fibers + 0.08 * rings - 0.18 * cracks) * plank_shade * (0.86 + 0.24 * wear)
    r = np.clip(tone * 0.48, 0.12, 0.68)
    g = np.clip(tone * 0.42, 0.10, 0.60)
    b = np.clip(tone * 0.34, 0.08, 0.50)
    save_base(np.stack([r, g, b], axis=-1), os.path.join(out_dir, "wood_floor_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "wood_floor_normal.png"),
                os.path.join(rgb_dir, "wood_floor_normal_rgb.png") if rgb_dir else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--rgb-out", default=None, help="Optional dir for RGB normal maps (Blender previews)")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.rgb_out:
        os.makedirs(args.rgb_out, exist_ok=True)
    gen_wood_body(args.out, args.rgb_out)
    gen_roof_steel(args.out, args.rgb_out)
    gen_frame_iron(args.out, args.rgb_out)
    gen_wood_floor(args.out, args.rgb_out)
    print("Generated textures in", args.out)


if __name__ == "__main__":
    main()
