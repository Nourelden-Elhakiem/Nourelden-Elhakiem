"""Original illustration geometry. Run in Blender 4.3+ in background mode.
blender -b -t 6 -P studio/metal.py -- lid board frame
"""

import os
import random
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "renders"
OUT.mkdir(exist_ok=True)
R = random.Random(23)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = int(os.environ.get("SAMPLES", "24"))
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 5
scene.cycles.transparent_max_bounces = 5
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.resolution_percentage = int(os.environ.get("SCALE", "100"))
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
world = bpy.data.worlds.new("Softbox studio")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.19, 0.235, 0.35, 1)


def look(o, point=(0, 0, 0)):
    o.rotation_euler = (Vector(point) - o.location).to_track_quat("-Z", "Y").to_euler()


bpy.ops.object.camera_add(location=(7, -11, 8.9))
cam = scene.camera = bpy.context.object
look(cam)
cam.data.type = "ORTHO"


def light(pos, color, power, size, height):
    bpy.ops.object.light_add(type="AREA", location=pos)
    obj = bpy.context.object
    look(obj)
    l = obj.data
    l.color = color
    l.energy = power
    l.shape = "RECTANGLE"
    l.size = size
    l.size_y = height


light((-4, -4, 8), (0.94, 0.98, 1), 700, 6, 2)
light((4, 3, 6), (0.67, 0.85, 1), 810, 3, 6)
light((-4, 5, 3), (0.50, 0.75, 1), 520, 6, 1)
light((-5, -1, -1), (0.18, 0.5, 1), 280, 5, 0.55)
light((6, -2, 1), (0.98, 0.98, 1), 340, 1, 6)
light((-2, -6, 0.9), (0.65, 0.84, 1), 270, 1, 4)
light((3, 0, -2), (0.16, 0.57, 1), 180, 4, 0.5)


def mat(name, rgb, metal=0, rough=0.28, glow=0, grain=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    p = nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if glow:
        p.inputs["Emission Color"].default_value = (*rgb, 1)
        p.inputs["Emission Strength"].default_value = glow
    if grain:
        link = m.node_tree.links.new
        uv = nodes.new("ShaderNodeTexCoord")
        mul = nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = (2, 320, 5)
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 3.5
        noise.inputs["Detail"].default_value = 2
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = grain
        bump.inputs["Distance"].default_value = 0.003
        link(uv.outputs["Generated"], mul.inputs[0])
        link(mul.outputs[0], noise.inputs[0])
        link(noise.outputs[0], bump.inputs["Height"])
        link(bump.outputs[0], p.inputs["Normal"])
        p.inputs["Anisotropic"].default_value = 0.42
    return m


ti = mat("Satin titanium", (0.47, 0.52, 0.58), 0.89, 0.27, grain=0.30)
pearl = mat("Ceramic", (0.78, 0.82, 0.87), 0.34, 0.31)
silver = mat("Silver edge", (0.80, 0.86, 0.92), 0.93, 0.20)
slate = mat("Milled steel", (0.145, 0.19, 0.26), 0.86, 0.26)
ink = mat("Black anodized", (0.024, 0.036, 0.061), 0.78, 0.3)
void = mat("Carbon", (0.004, 0.009, 0.017), 0.17, 0.44)
blue = mat("Cobalt", (0.013, 0.108, 0.245), 0.74, 0.19)
pcb = mat("PCB", (0.008, 0.029, 0.059), 0.55, 0.35)
gold = mat("Copper", (0.88, 0.40, 0.132), 0.81, 0.26)
aqua = mat("Ion", (0.022, 0.63, 1), 0.27, 0.19, 2.6)
ice = mat("Plasma", (0.32, 0.87, 1), 0.2, 0.15, 3.8)
amber = mat("Amber", (1, 0.27, 0.032), 0.24, 0.31, 1.25)


def finish(obj, m, b=0.0):
    obj.data.materials.append(m)
    if b > 0:
        bev = obj.modifiers.new("Chamfer", "BEVEL")
        bev.width = b
        bev.segments = 3
        bev.harden_normals = True
        obj.modifiers.new("Normals", "WEIGHTED_NORMAL")
    return obj


def mesh(name, verts, faces, m, b=0):
    d = bpy.data.meshes.new(name)
    d.from_pydata(verts, [], faces)
    d.update()
    obj = bpy.data.objects.new(name, d)
    scene.collection.objects.link(obj)
    return finish(obj, m, b)


def prism(pts, z, h, m, b=0.0):
    n = len(pts)
    verts = [(x, y, z + dz) for dz in (-h / 2, h / 2) for x, y in pts]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [
        (i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)
    ]
    return mesh("Extrusion", verts, faces, m, b)


def box(x, y, z, w, d, h, m, b=0.0, c=0, turn=0):
    w /= 2
    d /= 2
    pts = (
        [(-w, -d), (w, -d), (w, d), (-w, d)]
        if not c
        else [
            (-w + c, -d),
            (w - c, -d),
            (w, -d + c),
            (w, d - c),
            (w - c, d),
            (-w + c, d),
            (-w, d - c),
            (-w, -d + c),
        ]
    )
    return prism(
        [(x + u * cos(turn) - v * sin(turn), y + u * sin(turn) + v * cos(turn)) for u, v in pts],
        z,
        h,
        m,
        b,
    )


def cyl(x, y, z, r, h, m, b=0, n=48):
    return prism(
        [(x + r * cos(2 * pi * i / n), y + r * sin(2 * pi * i / n)) for i in range(n)], z, h, m, b
    )


def line(pts, r, m):
    d = bpy.data.curves.new("Trace", "CURVE")
    d.dimensions = "3D"
    d.bevel_depth = r
    d.bevel_resolution = 2
    path = d.splines.new("POLY")
    path.points.add(len(pts) - 1)
    for p, xyz in zip(path.points, pts):
        p.co = (*xyz, 1)
    o = bpy.data.objects.new("Trace", d)
    scene.collection.objects.link(o)
    return finish(o, m)


def ring(x, y, z, r, wire, m, start=0, end=2 * pi):
    line(
        [
            (x + r * cos(t), y + r * sin(t), z)
            for t in (start + (end - start) * i / 96 for i in range(97))
        ],
        wire,
        m,
    )


def bolt(x, y, z, r=0.125):
    cyl(x, y, z + 0.002, r * 1.32, 0.01, void)
    cyl(x, y, z + 0.009, r, 0.022, slate, 0.008)
    ring(x, y, z + 0.017, r * 0.93, 0.005, silver)
    cyl(x, y, z + 0.021, r * 0.49, 0.005, void, 0, 6)
    cyl(x, y, z + 0.024, r * 0.33, 0.002, ink, 0, 6)


def stamp(x, y, z, scale, m):
    # NE monogram in a common 146 x 68 coordinate system.
    for pts in [
        [
            (0, 0),
            (14, 0),
            (14, 45),
            (52, 0),
            (68, 0),
            (68, 68),
            (54, 68),
            (54, 22),
            (16, 68),
            (0, 68),
        ],
        [(77, 54), (138, 54), (146, 68), (77, 68)],
        [(77, 27), (119, 27), (127, 41), (77, 41)],
        [(77, 0), (138, 0), (146, 14), (77, 14)],
    ]:
        prism([(x + (a - 73) * scale, y + (b - 34) * scale) for a, b in pts], z, 0.014, m, 0.003)


def lid():
    box(0, 0, -0.19, 4.67, 4.04, 0.12, ink, 0.026, 0.22)
    box(0, 0, -0.124, 4.78, 4.14, 0.042, aqua, 0.012, 0.21)
    box(0, 0, -0.084, 4.96, 4.32, 0.067, silver, 0.022, 0.24)
    box(0, 0, 0.033, 4.96, 4.32, 0.183, slate, 0.02, 0.24)
    box(0, 0, 0.167, 4.98, 4.34, 0.157, ti, 0.039, 0.25)
    box(0, 0, 0.240, 4.80, 4.16, 0.016, ink, 0.004, 0.23)
    box(0, 0, 0.249, 4.756, 4.116, 0.019, silver, 0.004, 0.22)
    box(0, 0, 0.26, 4.732, 4.092, 0.033, ti, 0.012, 0.22)
    for s in [-1, 1]:
        for t in [-1, 1]:
            bolt(2.07 * s, 1.74 * t, 0.278)
        for i in range(16):
            x = s * (0.88 + i * 0.071)
            box(x, -2.161, 0.022, 0.044, 0.012, 0.125, void, 0.004)
            box(2.481, x * 0.84, 0.022, 0.012, 0.044, 0.125, void, 0.004)
    box(0, -2.162, 0.022, 1.15, 0.018, 0.083, void, 0.008)
    for i in range(5):
        box(-0.45 + i * 0.107, -2.175, 0.022, 0.07, 0.01, 0.044, aqua if i < 4 else blue)
    box(2.488, 0, 0.02, 0.016, 0.9, 0.059, ink)
    box(2.501, 0, 0.02, 0.01, 0.68, 0.028, aqua)
    for j in range(2):
        for i in range(20):
            x = (i - 9.5) * 0.142
            y = 1.73 - j * 0.115
            box(x, y, 0.278, 0.081, 0.049, 0.006, ink, 0.002, 0.015)
    for s in [-1, 1]:
        for j in range(7):
            x = 2.04 * s
            y = (j - 3) * 0.14
            box(x, y, 0.278, 0.25, 0.047, 0.006, slate, 0.002, 0.019)
            box(x, y, 0.282, 0.22, 0.024, 0.004, ink)
    for i in range(3):
        box(
            -1.55 + i * 0.125,
            -1.44,
            0.282,
            0.079,
            0.308,
            0.012,
            gold if i == 0 else ink,
            0.004,
            turn=-0.48,
        )
    for i in range(48):
        box(0.53 + i * 0.025, -1.42, 0.279, R.choice([0.005, 0.009, 0.017]), 0.155, 0.006, slate)
    for i in range(2):
        box(0, -1.34 - i * 0.077, 0.279, 0.53, 0.018, 0.005, slate)
    stamp(0, 0.04, 0.284, 0.0177, void)
    for s in [-1, 1]:
        for t in [-1, 1]:
            line(
                [
                    (s * 1.34, t * 1.04, 0.279),
                    (s * 1.55, t * 1.04, 0.279),
                    (s * 1.55, t * 0.83, 0.279),
                ],
                0.009,
                slate,
            )


def board():
    box(0, 0, -0.048, 4.64, 4.0, 0.11, ink, 0.025, 0.2)
    box(0, 0, 0.014, 4.66, 4.02, 0.026, gold, 0.006, 0.2)
    box(0, 0, 0.043, 4.66, 4.02, 0.049, pcb, 0.012, 0.2)
    for s in [-1, 1]:
        for t in [-1, 1]:
            cyl(2.056 * s, 1.73 * t, 0.073, 0.142, 0.016, gold)
            cyl(2.056 * s, 1.73 * t, 0.083, 0.098, 0.018, void)
        for i in range(32):
            u = (i - 15.5) * 0.105
            box(u, s * 1.88, 0.079, 0.051, 0.174, 0.017, gold, 0.004)
            box(s * 2.20, u * 0.89, 0.079, 0.147, 0.05, 0.018, ti, 0.004)
            for t in [-1, 1]:
                a = (i - 15.5) * 0.058
                vv = abs(a) * 0.5
                pts = [
                    (a, 0.92, 0.074),
                    (a, 1.16 + vv * 0.55, 0.074),
                    (a * 1.46, 1.56 + vv * 0.25, 0.074),
                    (a * 1.46, 1.78, 0.074),
                ]
                if s == 1:
                    pts = [(y, x, z) for x, y, z in pts]
                line(
                    [(t * x, t * y, z) for x, y, z in pts],
                    0.009,
                    [slate, blue, gold, blue, slate, aqua, blue, blue][i % 8],
                )
        for i in range(3):
            y = (i - 1) * 0.827
            box(s * 1.665, y, 0.13, 0.595, 0.71, 0.115, void, 0.013)
            box(s * 1.665, y, 0.19, 0.523, 0.64, 0.026, slate, 0.009)
            for j in range(8):
                box(s * 1.985, y + 0.08 * (j - 3.5), 0.115, 0.081, 0.037, 0.063, ti, 0.004)
                box(s * 1.34, y + 0.08 * (j - 3.5), 0.115, 0.081, 0.037, 0.063, ti, 0.004)
            box(s * 1.665, y - 0.135, 0.206, 0.223, 0.025, 0.01, silver)
            box(s * 1.665, y - 0.21, 0.206, 0.14, 0.015, 0.01, ti)
        for i in range(9):
            box(
                s * 1.60,
                (i % 3 - 1) * 0.125 + (1 if i < 3 else -1) * 1.505,
                0.14,
                0.175,
                0.082,
                0.111,
                ink,
                0.01,
            )
    for z, w, h, m in [
        (0.118, 2.34, 0.1, slate),
        (0.19, 2.25, 0.052, silver),
        (0.225, 2.14, 0.04, ink),
        (0.25, 2.05, 0.025, aqua),
        (0.286, 1.98, 0.062, blue),
        (0.315, 1.90, 0.01, ink),
    ]:
        box(0, 0, z, w, w, h, m, 0.008, 0.062)
    for i in range(8):
        for j in range(8):
            x = (i - 3.5) * 0.222
            y = (j - 3.5) * 0.222
            box(x, y, 0.332, 0.208, 0.208, 0.025, R.choice([blue, blue, blue, slate, pcb]), 0.005)
            for k in range(3):
                box(
                    x,
                    y + 0.049 * (k - 1),
                    0.346,
                    0.148,
                    0.022,
                    0.005,
                    R.choice([aqua, blue, slate, blue, blue]),
                )
    for i in range(4):
        a = i * pi / 2
        for j in range(16):
            x, y = -0.9 + 0.12 * j, 1.175
            box(
                x * cos(a) - y * sin(a),
                y * cos(a) + x * sin(a),
                0.12,
                0.043,
                0.14,
                0.057,
                gold,
                0.004,
                turn=a,
            )


def frame():
    box(0, 0, -0.21, 4.53, 3.96, 0.17, ink, 0.06, 0.25)
    for i in range(36):
        box((i - 17.5) * 0.128, 0, -0.08, 0.073, 4.21, 0.295, slate, 0.018, 0.03)
    box(0, 0, 0.067, 4.91, 4.32, 0.092, silver, 0.02, 0.24)
    box(0, 0, 0.134, 4.88, 4.29, 0.069, ink, 0.016, 0.24)
    box(0, 0, 0.192, 4.85, 4.26, 0.063, slate, 0.014, 0.24)
    box(0, 0, 0.23, 4.49, 3.90, 0.03, void, 0.008, 0.20)
    box(0, 0, 0.25, 3.78, 3.34, 0.041, blue, 0.017, 0.15)
    box(0, 0, 0.28, 3.67, 3.22, 0.024, ink, 0.008, 0.13)
    for i in range(22):
        for j in range(17):
            cyl((i - 10.5) * 0.151, (j - 8) * 0.17, 0.31, 0.031, 0.047, gold, 0, 8)
    for s in [-1, 1]:
        for t in [-1, 1]:
            x, y = 2.06 * s, 1.73 * t
            cyl(x, y, 0.3, 0.167, 0.11, slate, 0.015)
            cyl(x, y, 0.425, 0.093, 0.169, ti, 0.016)
            cyl(x, y, 0.519, 0.078, 0.035, gold, 0.008)
        box(s * 2.11, 0, 0.302, 0.2, 2.57, 0.099, ink, 0.018)
        for j in range(17):
            box(s * 2.11, (j - 8) * 0.139, 0.367, 0.143, 0.072, 0.038, silver, 0.006)
        box(0, s * 1.975, 0.242, 2.69, 0.052, 0.036, aqua, 0.009)
    for s in [-1, 1]:
        box(s * 1.17, -2.113, -0.082, 0.92, 0.18, 0.184, ink, 0.015)
        for i in range(4):
            box(
                s * 1.17 + (i - 1.5) * 0.16,
                -2.212,
                -0.071,
                0.104,
                0.014,
                0.061,
                aqua if i == 0 else blue,
                0.005,
            )
        box(2.31, s * 1.16, -0.082, 0.18, 0.84, 0.184, ink, 0.015)
        box(2.404, s * 1.16, -0.071, 0.014, 0.604, 0.044, gold, 0.002)


def render(part):
    for obj in list(scene.objects):
        if obj.type not in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(obj, do_unlink=True)
    cam.location = (7, -11, 8.9)
    look(cam)
    cam.data.ortho_scale = 7.2
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 924
    globals()[part]()
    scene.render.filepath = str(OUT / (part + ".png"))
    bpy.ops.render.render(write_still=True)


def study(width, eye=(7, -11, 8.9), target=(0, 0, 0)):
    cam.location = eye
    look(cam, target)
    cam.data.ortho_scale = width
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 810


def scada():
    study(7.35, (7, -11, 11.6))
    for i in range(3):
        z = (i - 1) * 0.40
        x = (i - 1) * 0.37 - 0.4
        y = (i - 1) * 0.13 + 0.2
        box(x, y, z, 3.41, 4.1, 0.161, [slate, blue, ti][i], 0.052, 0.12)
        box(x, y, z - 0.077, 3.28, 3.98, 0.044, aqua if i == 1 else silver, 0.015, 0.10)
        box(x - 1.38, y, z + 0.083, 0.074, 3.5, 0.016, ink, 0.005)
        for j in range(6):
            cyl(x - 1.54, y + (j - 2.5) * 0.60, z + 0.088, 0.054, 0.017, void, 0.004)
    for a in range(2):
        box(-0.71, 1.93 - a * 0.217, 0.495, 1.02 - 0.21 * a, 0.113, 0.026, void, 0.008)
    for i in range(9):
        box(0.83 + i * 0.06, 1.858, 0.496, 0.035, 0.27, 0.024, ink)
    for i in range(10):
        y = 1.29 - i * 0.221
        width = [2.25, 1.75, 2.14, 1.14, 2.35, 1.73, 2.3, 2.25, 1.7, 1.15][i]
        if i in (4, 5):
            box(-1.175 + width / 2, y, 0.504, width + 0.1, 0.191, 0.026, blue, 0.009)
        box(
            -1.175 + width / 2, y, 0.524, width, 0.063, 0.018, aqua if i in (4, 5) else slate, 0.006
        )
    x, y, z = 0.67, 0.12, 0.795
    ring(x, y, z, 0.998, 0.119, ink)
    ring(x, y, z + 0.055, 1.03, 0.081, silver)
    ring(x, y, z + 0.063, 0.913, 0.026, aqua)
    ring(x, y, z - 0.044, 1.108, 0.012, blue)

    def handle(start, stop, r, m):
        line([(x + u * 0.89, y - u * 0.46, z) for u in (start, stop)], r, m)

    handle(0.99, 2.78, 0.132, slate)
    handle(1.18, 1.39, 0.172, silver)
    handle(1.39, 2.66, 0.18, ink)
    for j in range(16):
        handle(1.50 + j * 0.067, 1.53 + j * 0.067, 0.183, slate)
    handle(2.66, 2.73, 0.179, aqua)


def books():
    study(7.43, (9, -15, 7.1), (0.09, 0, -0.04))
    for i, (x, w, h, m) in enumerate(
        [
            (-1.98, 0.71, 3.91, slate),
            (-1.25, 0.57, 3.67, ti),
            (-0.57, 0.66, 4.11, ink),
            (0.13, 0.54, 3.91, ti),
            (1.02, 0.72, 3.52, gold),
        ]
    ):
        angle = 0.30 if i == 4 else 0
        start = set(scene.objects)
        d = 2.79 if i != 2 else 3.12
        y = -d / 2
        z = -2.04 + h / 2
        for s in (-1, 1):
            box(s * (w - 0.071) / 2, 0, z, 0.074, d, h, m, 0.028)
        box(0, y + 0.08, z, w, 0.23, h, m, 0.068)
        box(0, 0.038, z, w - 0.095, d - 0.19, h - 0.127, pearl, 0.015)
        for j in range(6):
            box((j - 2.5) * w / 9, 0.038, z + h / 2 - 0.062, 0.009, d - 0.246, 0.006, ti)
        for j in [0, 1]:
            for k in [0, 1]:
                box(
                    0,
                    y - 0.041,
                    z + (h / 2 - 0.294 - j * 0.114) * (2 * k - 1),
                    w - 0.074,
                    0.025,
                    0.036,
                    ink if i in [1, 3] else silver,
                    0.008,
                )
        for k in range(i + 1):
            box(
                0,
                y - 0.047,
                z - 0.85 + k * 0.123,
                w * 0.37,
                0.016,
                0.047,
                ink if i in [1, 3] else gold if i == 2 else silver,
                0.004,
            )
        box(
            0,
            y - 0.049,
            z + h * 0.20,
            w * 0.61,
            0.019,
            0.50,
            ink if i in [1, 3, 4] else gold,
            0.009,
        )
        box(0, y - 0.061, z + h * 0.20, w * 0.19, 0.016, 0.31, silver, 0.004, turn=0)
        # Rotate a full volume about its bottom edge.
        from mathutils import Matrix

        for obj in set(scene.objects) - start:
            obj.matrix_world = (
                Matrix.Translation((x, -0.25 if i == 2 else 0, -2.04))
                @ Matrix.Rotation(angle, 4, "Y")
                @ Matrix.Translation((0, 0, 2.04))
            )


def loan():
    study(7.8, (4, -11, 10))
    mint = mat("Verdigris", (0.035, 0.81, 0.54), 0.45, 0.22, 0.86)
    for z, r, h, m in [
        (-0.54, 2.35, 0.18, ink),
        (-0.40, 2.52, 0.17, slate),
        (-0.28, 2.54, 0.09, silver),
        (-0.18, 2.45, 0.13, void),
        (-0.10, 2.44, 0.04, mint),
        (0.07, 2.53, 0.26, slate),
        (0.247, 2.56, 0.16, ti),
        (0.34, 2.24, 0.074, void),
        (0.38, 2.14, 0.048, ink),
    ]:
        cyl(0, 0, z, r, h, m, 0.026, 128)
    for i in range(124):
        a = i * pi / 62
        box(2.53 * cos(a), 2.53 * sin(a), 0.062, 0.027, 0.057, 0.192, ink, 0.007, turn=a)
    for i in range(8):
        bolt(2.394 * cos(i * pi / 4), 2.394 * sin(i * pi / 4), 0.33, 0.085)
    ring(0, 0, 0.36, 2.21, 0.046, silver)
    ring(0, 0, 0.432, 1.32, 0.021, slate)
    for i in range(61):
        a = radians(-25 + i * 4)
        s = 0.32 if i % 5 == 0 else 0.145
        box(
            (2.012 - s / 2) * cos(a),
            (2.012 - s / 2) * sin(a),
            0.442,
            s,
            0.046,
            0.046,
            mint if i < 24 else silver,
            0.009,
            turn=a,
        )
    ring(0, 0, 0.45, 1.57, 0.058, mint, radians(-25), radians(66))
    ring(0, 0, 0.45, 1.57, 0.052, slate, radians(70), radians(215))
    for i in range(11):
        box((i - 5) * 0.163, -0.87, 0.43, 0.089, 0.28, 0.04, mint if i < 7 else slate, 0.009)
    angle = radians(62)
    prism(
        [
            (u * cos(angle) - v * sin(angle), u * sin(angle) + v * cos(angle))
            for u, v in [(-0.53, -0.121), (1.93, 0), (-0.53, 0.121)]
        ],
        0.56,
        0.126,
        silver,
        0.031,
    )
    cyl(0, 0, 0.64, 0.354, 0.24, slate, 0.033)
    cyl(0, 0, 0.78, 0.244, 0.07, ti, 0.022)
    cyl(0, 0, 0.83, 0.086, 0.054, mint, 0.014)


def market():
    study(7.88, (3, -12, 9))
    violet = mat("Iris", (0.243, 0.207, 0.81), 0.76, 0.23)
    from mathutils import Matrix

    for s in [-1, 1]:
        # Two racetrack profiles perpendicular at the joint.
        M = (
            Matrix.Rotation(0.31, 4, "Y")
            @ Matrix.Rotation(0.16, 4, "Z")
            @ Matrix.Translation((s * 1.32, 0, 0))
            @ Matrix.Rotation((-0.33 if s < 0 else pi / 2 - 0.33), 4, "X")
        )

        def contour(z, r, M=M):
            return [
                tuple(M @ Vector((side * (0.628 + r * cos(a)), side * r * sin(a), z)))
                for side in [1, -1]
                for a in [-pi / 2 + i * pi / 48 for i in range(49)]
            ]

        def band(z, h, ri, ro, m, b):
            loops = [
                contour(z - h / 2, ri),
                contour(z - h / 2, ro),
                contour(z + h / 2, ro),
                contour(z + h / 2, ri),
            ]
            n = len(loops[0])
            faces = []
            for k in range(4):
                for i in range(n):
                    j = (i + 1) % n
                    t = (k + 1) % 4
                    faces.append((k * n + i, k * n + j, t * n + j, t * n + i))
            mesh("Link", [p for loop in loops for p in loop], faces, m, b)

        band(0, 0.63, 0.709, 1.363, ti if s < 0 else violet, 0.103)
        for t in [-1, 1]:
            band(t * 0.318, 0.012, 0.858, 1.161, slate if s < 0 else ink, 0.004)
            band(t * 0.33, 0.022, 0.99, 1.026, silver, 0.006)
        band(0, 0.128, 1.352, 1.38, ink, 0.012)
        band(0, 0.035, 1.378, 1.39, silver, 0.004)


if __name__ == "__main__":
    for part in sys.argv[sys.argv.index("--") + 1 :]:
        render(part)
