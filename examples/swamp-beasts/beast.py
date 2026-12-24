"""One swamp beast, described entirely by numbers, built from superformula shapes.

    beast(name)                     the original
    beast(name, body_width=3, ...)  a variant: same code, different numbers

Needs the Superformula 0.3.0 extension. Forward is -Y, up is +Z, the ground is z = 0.
Every part keeps its own live sliders afterwards.
"""
import math
import random

import bpy
from mathutils import Matrix, Vector

try:
    from bl_ext.user_default import superformula as sf
except ImportError:  # running with the bpy module, with the extension's folder on sys.path
    import superformula as sf

# The original beast. Counts of 0 and lengths of 0 leave that part off.
ORIGINAL = dict(
    # body: a limb from tail end to neck end
    body_length=2.5, body_width=1.8, body_height=1.35, body_taper=0.15, body_bend=0.9,
    body_ridges=9, body_fill=5.0, ride=1.0, pitch=0.1, warts=10, wart_size=0.2,
    # head
    neck=0.25, neck_width=0.85, head_length=1.25, head_width=1.25, head_height=0.7,
    head_taper=0.25, head_lobes=4, head_fill=3.0, head_pitch=-0.05, gape=0.4, tusk=0.4,
    eyes=2, eye_size=0.36, eye_spread=0.65, stalk=0.08,
    horn=0.0, horn_spread=0.9, horn_bend=0.8, frill=0.0, frill_lobes=9, frill_fill=2.0,
    # limbs
    leg_pairs=2, leg_width=0.5, splay=0.65, knee=0.35, foot=0.75, toes=5, claw=0.18, arms=0.0,
    # back and tail
    spines=6, spine_rows=1, spine_length=0.5, spine_width=0.3, spine_lean=0.5,
    tail=1.7, tail_width=0.75, tail_bend=-0.9, tail_lift=0.35, club=0.0,
    # colors
    skin=(0.10, 0.17, 0.05), belly=(0.42, 0.40, 0.17), spike=(0.62, 0.50, 0.30),
    eye=(0.95, 0.45, 0.02),
)
SIDE, UP = Vector((1, 0, 0)), Vector((0, 0, 1))


def material(name, color, rough=0.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = rough
    mat.diffuse_color = (*color, 1)
    return mat


class Tube:
    """A shape run between two points, which other parts can be attached to."""

    def __init__(self, name, start, direction, length, width, height, **options):
        self.start, self.along, self.length = Vector(start), direction.normalized(), length
        self.up = SIDE.cross(self.along) * -1
        self.bend = options.get("bend", 0.0)
        self.obj = sf.add(name, "LIMB", start=start, end=self.start + self.along * length,
                          size=(height, width, 1), **options)

    def middle(self, t):
        """The point a fraction t of the way along the bent middle line."""
        half = max(abs(self.bend) / 2, 1e-5)
        turn = (2 * t - 1) * half
        arch = (math.sin((half + turn) / 2) * math.sin((half - turn) / 2)
                * self.length / math.sin(half)) * math.copysign(1, self.bend)
        run = self.length * (0.5 + math.sin(turn) / (2 * math.sin(half)))
        return self.start + self.along * run + self.up * arch

    def surface(self, t, angle):
        """The surface point at t, angle radians from the top, and the direction out to it."""
        bpy.context.view_layer.update()
        out = self.up * math.cos(angle) + SIDE * math.sin(angle)
        to_local = self.obj.matrix_world.inverted()
        origin, ahead = to_local @ self.middle(t), to_local.to_3x3() @ out
        hit, point, *_ = self.obj.ray_cast(origin, ahead)
        if not hit:
            raise ValueError(f"{self.obj.name} has no surface at {t:.2f}, {angle:.2f}")
        return self.obj.matrix_world @ point, out


def spread(count, low, high):
    return [(low + high) / 2] if count == 1 else [
        low + (high - low) * i / (count - 1) for i in range(count)]


def beast(name="Swamp beast", join=True, **changes):
    """Build the beast with some numbers changed. Returns (body object, all parts, pieces)."""
    unknown = set(changes) - set(ORIGINAL)
    if unknown:
        raise ValueError(f"no such number: {', '.join(sorted(unknown))}")
    n = type("Numbers", (), ORIGINAL | changes)
    skin, belly = material("Skin", n.skin), material("Belly", n.belly)
    spike, eye = material("Spike", n.spike), material("Eye", n.eye, 0.1)
    dark = material("Pupil", (0.005, 0.005, 0.005), 0.1)
    parts = []

    def limb(label, start, end, width, mat, depth=None, **options):
        parts.append(sf.add(label, "LIMB", start=start, end=end, size=(width, depth or width, 1),
                            material=mat, **{"resolution": 24} | options))

    def ball(label, at, size, mat, **options):
        parts.append(sf.add(label, "SPHERE", location=at, size=size, material=mat,
                            **{"resolution": 24} | options))

    def cone(label, start, end, width, **options):
        limb(label, start, end, width, spike, taper=0.95, resolution=16, **options)

    # Body and belly
    forward = Vector((0, -math.cos(n.pitch), math.sin(n.pitch)))
    rear = Vector((0, 0, n.ride)) - forward * n.body_length / 2
    body = Tube("Body", rear, forward, n.body_length, n.body_width, n.body_height,
                bend=n.body_bend, taper=n.body_taper, around_m=n.body_ridges,
                around_n1=n.body_fill, material=skin, resolution=64)
    under = Tube("Belly", rear - body.up * n.body_height * 0.09 + forward * n.body_length * 0.04,
                 forward, n.body_length * 0.92, n.body_width * 0.84, n.body_height * 0.92,
                 bend=n.body_bend, taper=n.body_taper, material=belly, resolution=48)
    parts.append(under.obj)

    # Neck and head
    look = Vector((0, -math.cos(n.head_pitch), math.sin(n.head_pitch)))
    base = body.middle(0.85)
    nape = body.middle(0.97) + (look + forward).normalized() * n.neck
    limb("Neck", base, nape + look * n.head_length * 0.2, n.neck_width, skin, bend=-0.3,
         resolution=32)
    head = Tube("Head", nape, look, n.head_length, n.head_width, n.head_height,
                taper=n.head_taper, around_m=n.head_lobes, around_n1=n.head_fill, bend=0.35,
                material=skin, resolution=48)
    parts.append(head.obj)
    drop = Vector((0, -math.cos(n.head_pitch - n.gape), math.sin(n.head_pitch - n.gape)))
    jaw = Tube("Jaw", nape - head.up * n.head_height * 0.28, drop, n.head_length * 0.95,
               n.head_width * 0.88, n.head_height * 0.5, taper=n.head_taper, bend=-0.3,
               material=belly, resolution=40)
    parts.append(jaw.obj)

    if n.tusk:
        for side in (-1, 1):
            at = jaw.middle(0.78) + SIDE * side * n.head_width * 0.34 * (1 - 0.78 * n.head_taper)
            cone("Tusk", at, at + (UP + SIDE * side * 0.35 + look * 0.15) * n.tusk,
                 n.tusk * 0.4)

    for angle in spread(n.eyes, -n.eye_spread, n.eye_spread):
        point, out = head.surface(0.42, angle)
        at = point + out * n.stalk
        limb("Stalk", point - out * 0.12, at + out * 0.02, n.eye_size * 0.62, skin)
        size = Vector((1, 1, 1)) * n.eye_size
        ball("Eyelid", at - look * n.eye_size * 0.14 + UP * n.eye_size * 0.1, size * 1.12, skin)
        ball("Eye", at, size, eye)
        gaze = (look + out * 0.35 + SIDE * math.sin(angle) * 0.25).normalized()
        ball("Pupil", at + gaze * n.eye_size * 0.33, size * 0.44, dark)

    if n.horn:
        for side in (-1, 1):
            point, out = head.surface(0.25, side * n.horn_spread)
            cone("Horn", point - out * 0.1, point + (out + UP * 0.5 - look * 0.3) * n.horn,
                 0.14 + n.horn * 0.2, bend=n.horn_bend)
    if n.frill:
        at = head.middle(0.12)
        parts.append(sf.add("Frill", "FLOWER", start=at - look * 0.12, end=at + look * 0.06,
                            size=(n.frill, n.frill, 1), around_m=n.frill_lobes,
                            around_n1=n.frill_fill, material=spike, resolution=64))

    # Legs, front pair first. arms lifts the front pair off the ground.
    for pair, t in enumerate(spread(n.leg_pairs, 0.8, 0.2)):
        lift = n.arms if pair == 0 else 0.0
        for side in (-1, 1):
            point, out = body.surface(t, side * 1.75)
            hip = point - out * 0.3 * n.leg_width
            fan = Vector((0, -(t - 0.45) * 0.9, 0))
            ground = Vector((hip.x + side * n.splay, hip.y, 0.06 if n.foot else -0.02)) + fan
            held = hip + SIDE * side * n.splay * 0.7 + Vector((0, -0.75, -0.45)) * n.splay * 1.3
            end = ground.lerp(held, lift)
            joint = hip.lerp(end, 0.45) + SIDE * side * n.splay * 0.4 + UP * n.knee * (1 - 1.6 * lift)
            limb("Thigh", hip, joint, n.leg_width, skin, bend=0.3)
            shin = (end - joint).normalized() * n.leg_width * 0.25
            limb("Shin", joint - shin, end + UP * 0.03, n.leg_width * 0.8, skin, taper=0.35)
            if n.foot:
                tilt = Matrix.Rotation(lift * 1.1, 3, "X")
                parts.append(sf.add("Foot", "STARFISH", location=end, material=skin,
                                    rotation=(tilt @ Matrix.Rotation(-math.pi / 2, 3, "Z")).to_euler(),
                                    size=(n.foot, n.foot, max(0.14, n.foot * 0.24)),
                                    around_m=n.toes, around_n1=0.5, resolution=40))
                for turn in (-1, 0, 1) if n.claw else ():
                    angle = turn * 2 * math.pi / n.toes
                    toe = tilt @ Vector((math.sin(angle), -math.cos(angle), 0))
                    at = end + toe * n.foot * 0.36
                    cone("Claw", at, at + toe * (n.claw + n.foot * 0.1) - UP * 0.03,
                         n.foot * 0.17)

    # Back
    rows = spread(n.spine_rows, -0.75, 0.75) if n.spine_rows > 1 else [0]
    for t in spread(n.spines, 0.12, 0.88):
        for angle in rows:
            point, out = body.surface(t, angle)
            length = n.spine_length * (0.55 + 0.45 * math.sin(math.pi * t))
            cone("Spine", point - out * 0.1, point + (out - body.along * n.spine_lean) * length,
                 n.spine_width, bend=-0.4)
    dice = random.Random(3)
    for i in range(n.warts):
        point, out = body.surface(dice.uniform(0.15, 0.85),
                                  (-1) ** i * dice.uniform(0.4, 1.3))
        ball("Wart", point - out * 0.02, Vector((1, 1, 1)) * n.wart_size * dice.uniform(0.6, 1.2),
             belly, resolution=16)

    # Tail
    if n.tail:
        root = body.middle(0.14)
        tip = Vector((0, root.y + n.tail, n.tail_lift))
        limb("Tail", root, tip, n.tail_width, skin, taper=0.88, bend=n.tail_bend, resolution=40)
        if n.club:
            parts.append(sf.add("Club", "PUMPKIN", location=tip, size=(n.club,) * 3, around_m=7,
                                around_n1=1.0, rotation=(math.pi / 2, 0, 0), material=spike,
                                resolution=42))

    body.obj.name = name
    pieces = sf.combine(body.obj, parts) if join else None
    return body.obj, parts, pieces
