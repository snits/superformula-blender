# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeping parts stuck to a shape while its sliders change.

A stuck part remembers the spot of its parent that its origin sits at: a direction on the
sphere the shape is made from, and how far out from the middle. When the parent's sliders
change, that spot moves, and the part is moved by the same amount. The spot is worked out from the formula rather than
from the mesh, because the parent's mesh depends on its parts once they are joined.

The move goes into the part's parent inverse, so its own Location stays free to edit.
"""

import math
from functools import lru_cache

import bpy
import numpy as np
from bpy.app.handlers import persistent
from mathutils import Matrix, Vector

from .nodes import PARAMS, find_modifier, get_input, live_key

KEY = "superformula_stick"  # on the part: spot (3 numbers), where the spot was, where the part was
CURVE_KEYS = ("m", "n1", "n2", "n3", "a", "b")


# ---------------------------------------------------------------- the shape as plain math

class Shape:
    """The same formula as the node group. All points are in the object's own space."""

    def __init__(self, values):
        p = dict(zip((key for _, key, *_ in PARAMS), values))
        self.size, self.taper = p["size"], p["taper"]
        self.half = max(abs(p["bend"]) / 2, 1e-5)
        self.side = -1.0 if p["bend"] < 0 else 1.0
        self.shift = self.size[2] / 2 if p["from_start"] else 0.0
        self.curves = {c: [p[f"{c}_{key}"] for key in CURVE_KEYS] for c in ("around", "profile")}
        self.peak = {"around": 0.0, "profile": 0.0}

        # The largest values over the same points the mesh has
        def round_up(count, m):
            step = max(m, 1) * 2
            return math.ceil(count / step - 0.001) * step

        lon = np.arange(n := round_up(p["resolution"], p["around_m"])) * (2 * np.pi / n)
        lon = np.where(lon > np.pi, lon - 2 * np.pi, lon)  # odd lobe counts only match this way round
        rings = round_up(p["resolution"] / 2, p["profile_m"])
        lat = np.linspace(-np.pi / 2, np.pi / 2, rings + 1)
        self.peak = {"around": self._log_radius(lon, "around").max(),
                     "profile": self._log_radius(lat, "profile").max()}
        around, profile = self.radius(lon, "around"), self.radius(lat, "profile")
        self.reach = 2 * (np.maximum(abs(np.cos(lon)), abs(np.sin(lon))) * around).max() * (
            np.cos(lat) * profile).max()
        self.tall = 2 * abs(np.sin(lat) * profile).max()

    def _log_radius(self, angle, curve):
        m, n1, n2, n3, a, b = self.curves[curve]
        turn = np.asarray(angle) * m / 4

        def log_term(wave, scale, power):
            size = abs(wave)
            return np.log(np.where(size > 2e-5, size, 1e-30) / scale) * power

        return -np.logaddexp(log_term(np.cos(turn), a, n2), log_term(np.sin(turn), b, n3)) / n1

    def radius(self, angle, curve):
        return np.maximum(np.exp(self._log_radius(angle, curve) - self.peak[curve]), 0.01)

    def _narrow(self, along):
        return max(1 - (self.taper * along + abs(self.taper) / 2), 0.01)

    def point(self, lon, lat, depth=1.0):
        """Where a point of the sphere ends up. depth is 0 in the middle and 1 on the surface."""
        wide, deep, height = self.size
        around, profile = float(self.radius(lon, "around")), float(self.radius(lat, "profile"))
        flat = math.cos(lat) * around * profile / self.reach * depth
        along = math.sin(lat) * profile / self.tall * depth
        narrow = self._narrow(along)
        x = math.cos(lon) * flat * wide * narrow * self.side
        y = math.sin(lon) * flat * deep * narrow
        # The middle line is an arc of this radius, around a center off to one side
        arc, turn = height / (2 * math.sin(self.half)), 2 * along * self.half
        x, z = ((arc + x) * math.cos(turn) - arc * math.cos(self.half), (arc + x) * math.sin(turn))
        return Vector((x * self.side, y, z + self.shift))

    def spot(self, point):
        """The (lon, lat, depth) that point() turns back into this point."""
        wide, deep, height = (max(s, 1e-9) for s in self.size)
        x, y, z = point[0] * self.side, point[1], point[2] - self.shift
        arc = height / (2 * math.sin(self.half))
        across = x + arc * math.cos(self.half)
        along = math.atan2(z, across) / (2 * self.half)
        narrow = self._narrow(min(max(along, -0.5), 0.5))
        x = (math.hypot(z, across) - arc) * self.side / narrow / wide * self.reach
        y = y / narrow / deep * self.reach
        z = along * self.tall
        lon = math.atan2(y, x)
        flat = math.hypot(x, y) / float(self.radius(lon, "around"))
        lat = math.atan2(z, flat)
        return lon, lat, math.hypot(z, flat) / float(self.radius(lat, "profile"))


_shape = lru_cache(maxsize=4096)(Shape)


def shape_of(obj):
    """obj's Shape, or None for a plain object."""
    modifier = find_modifier(obj)
    if modifier is None:
        return None
    values = []
    for _, key, _, _, default, *_ in PARAMS:
        socket = get_input(modifier, live_key(modifier, key))  # None in shapes from older versions
        value = socket.value if socket else default
        values.append(tuple(value) if key == "size" else value)
    return _shape(tuple(values))


# ---------------------------------------------------------------- sticking

def _origin(part):
    """The part's origin in its parent's space."""
    return part.matrix_parent_inverse @ part.matrix_basis.translation


def _remember(part, shape):
    origin = _origin(part)
    lon, lat, depth = shape.spot(origin)
    spot = lon, lat, min(depth, 1.0)  # a part outside follows the nearest surface
    part[KEY] = [*spot, *shape.point(*spot), *origin]


def set_parent(part, parent):
    """Change part's parent without moving it. Needs up-to-date world matrices."""
    world = part.matrix_world.copy()
    part.parent = parent
    part.matrix_parent_inverse = parent.matrix_world.inverted() if parent else Matrix()
    part.matrix_basis = world


def is_stuck(obj):
    return obj.parent is not None and KEY in obj and find_modifier(obj.parent) is not None


def _check(parts, to):
    if find_modifier(to) is None:
        raise ValueError(f"{to.name!r} is not a superformula object")
    above = to
    while above:
        if above in parts:
            raise ValueError(f"{to.name!r} already follows {above.name!r}")
        above = above.parent


def stick_all(parts, to):
    """Stick a whole creature's parts at once, each to its nearest neighbor, starting from to."""
    _check(parts, to)
    bpy.context.view_layer.update()
    stick_to_nearest(to, parts)


def stick(part, to):
    """Make part follow the spot of to's surface that it sits at now, when sliders change.

    combine() does this by itself for the parts it joins. Moving the part by hand picks a new spot.
    """
    _check([part], to)
    bpy.context.view_layer.update()
    set_parent(part, to)
    _remember(part, shape_of(to))


def unstick(part):
    """Stop following the surface. The part still moves along with its parent."""
    part.pop(KEY, None)


def stick_to_nearest(base, parts, others=()):
    """Attach each part to whichever shape its origin is in or closest to.

    Works outwards from base, so a foot ends up on its shin, the shin on its thigh and the
    thigh on the body. others are shapes already attached to base that parts may also sit on.
    """
    # A shape that hangs from one of the parts cannot hold it as well
    hanging = {child for part in parts for child in part.children_recursive}
    hosts = [(obj, shape_of(obj), obj.matrix_world.copy())
             for obj in (base, *others) if obj not in hanging]
    if hosts[0][1] is None:  # an ordinary mesh has no sliders to follow
        for part in parts:
            set_parent(part, base)
        return
    waiting = {part: (math.inf, None) for part in parts}

    def consider(host, shape, matrix):
        inverse = matrix.inverted_safe()
        for part, (best, _) in waiting.items():
            origin = part.matrix_world.translation
            lon, lat, depth = shape.spot(inverse @ origin)
            gap = 0.0 if depth <= 1 else (matrix @ shape.point(lon, lat) - origin).length
            if gap < best:
                waiting[part] = gap, host

    for host in hosts:
        if host[1]:
            consider(*host)
    while waiting:
        part = min(waiting, key=lambda p: waiting[p][0])
        _, host = waiting.pop(part)
        set_parent(part, host or base)
        _remember(part, shape_of(host or base))
        if shape := shape_of(part):
            consider(part, shape, part.matrix_world.copy())


@persistent
def follow(scene=None, depsgraph=None):
    """Before Blender recalculates, move stuck parts whose spot has moved."""
    shapes = {}
    for part in bpy.data.objects:
        if KEY not in part or part.library:
            continue
        parent = part.parent
        if parent not in shapes:
            shapes[parent] = shape_of(parent)
        shape = shapes[parent]
        if shape is None:
            continue
        values = list(part[KEY])
        spot, was, origin = values[:3], Vector(values[3:6]), Vector(values[6:])
        if (_origin(part) - origin).length > 1e-6 * (1 + origin.length):
            _remember(part, shape)  # moved by hand, so it sits at a new spot now
            continue
        now = shape.point(*spot)
        if (now - was).length > 1e-6 * (1 + was.length):
            part.matrix_parent_inverse = Matrix.Translation(now - was) @ part.matrix_parent_inverse
            part[KEY] = [*spot, *now, *_origin(part)]


def register():
    bpy.app.handlers.depsgraph_update_pre.append(follow)


def unregister():
    bpy.app.handlers.depsgraph_update_pre.remove(follow)
