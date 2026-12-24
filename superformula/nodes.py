# SPDX-License-Identifier: GPL-3.0-or-later
"""The superformula as a geometry node group.

A shape is a sphere whose points are pushed in or out by two superformula
curves: "around" (seen from above) and "profile" (seen from the side).

    r(t) = (|cos(m t / 4) / a|^n2 + |sin(m t / 4) / b|^n3) ^ (-1 / n1)

Starting from Blender's UV sphere keeps every shape closed, because no seam is
ever cut: r(t) is even, so both sides of t = +-180 degrees agree for any m.
"""

import math

import bpy

# Bump when the node group changes, so old files keep the group they were saved with.
VERSION = 3
TAG = "superformula_version"
CREASE_TAG = "superformula_crease_version"

_CURVE = (
    # key, label, type, default, min, max, description
    ("m", "Lobes (m)", "Int", 4, 0, 32, "How many times the curve repeats. 0 gives a plain circle"),
    ("lock", "Lock Exponents", "Bool", False, None, None,
     "Move n1, n2 and n3 as one, which goes from pointed through round to boxy"),
    ("n1", "Fill (n1)", "Float", 2.0, 0.05, 100.0,
     "Low values pinch the shape between lobes, high values fill it out"),
    ("n2", "Cos (n2)", "Float", 2.0, 0.0, 100.0, "Exponent of the cosine term"),
    ("n3", "Sin (n3)", "Float", 2.0, 0.0, 100.0, "Exponent of the sine term"),
    ("a", "Scale (a)", "Float", 1.0, 0.1, 10.0,
     "Make this differ from b to give neighbouring lobes different lengths"),
    ("b", "Scale (b)", "Float", 1.0, 0.1, 10.0,
     "Make this differ from a to give neighbouring lobes different lengths"),
)

LOCKED_KEYS = ("n2", "n3")  # these take n1's value while their curve is locked

# (panel, key, label, type, default, min, max, description)
PARAMS = (
    [(None, "size", "Size", "Vector", (2.0, 2.0, 2.0), 0.0, 1000.0,
      "Width, depth and height. The wider of width and depth is exact, "
      "so a three-lobed shape is not squashed to fill a square")]
    + [("Around (from above)", "around_" + key, *rest) for key, *rest in _CURVE]
    + [("Profile (from the side)", "profile_" + key, *rest) for key, *rest in _CURVE]
    + [("Limb", "taper", "Taper", "Float", 0.0, -1.0, 1.0,
        "Above 0 narrows the end (top), below 0 narrows the start (bottom)"),
       ("Limb", "bend", "Bend", "Angle", 0.0, -math.pi, math.pi,
        "Arch the shape towards its own X axis. Both ends stay where they are"),
       ("Limb", "from_start", "Grow from Start", "Bool", False, None, None,
        "Put the origin at the start instead of the middle, so changing the length "
        "leaves the start attached")]
    + [(None, "resolution", "Resolution", "Int", 64, 8, 512,
        "Points around the shape, rounded up so points land on the lobe tips")]
)


class _Value:
    """A node output that supports arithmetic, so formulas below read as formulas."""

    def __init__(self, tree, socket):
        self.tree, self.socket = tree, socket

    def math(self, operation, *others):
        node = self.tree.nodes.new("ShaderNodeMath")
        node.operation = operation
        for value, target in zip((self, *others), node.inputs):
            if isinstance(value, _Value):
                self.tree.links.new(value.socket, target)
            else:
                target.default_value = value
        return _Value(self.tree, node.outputs[0])

    def __add__(self, other): return self.math("ADD", other)
    def __sub__(self, other): return self.math("SUBTRACT", other)
    def __mul__(self, other): return self.math("MULTIPLY", other)
    def __truediv__(self, other): return self.math("DIVIDE", other)
    def __abs__(self): return self.math("ABSOLUTE")


def _crease(tree, geometry):
    """Shade edges sharper than 40 degrees as creases."""
    angle = _Value(
        tree, tree.nodes.new("GeometryNodeInputMeshEdgeAngle").outputs["Unsigned Angle"])
    crease = tree.nodes.new("GeometryNodeSetShadeSmooth")
    crease.domain = "EDGE"
    tree.links.new(geometry, crease.inputs[0])
    tree.links.new(angle.math("LESS_THAN", 0.7).socket, crease.inputs["Shade Smooth"])
    return crease.outputs[0]


def _build():
    tree = bpy.data.node_groups.new("Superformula", "GeometryNodeTree")
    tree.is_modifier = True
    tree[TAG] = VERSION
    nodes, links = tree.nodes, tree.links

    # Interface
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    panels = {None: None}
    for panel, key, label, kind, default, low, high, description in PARAMS:
        if panel not in panels:
            panels[panel] = tree.interface.new_panel(panel)
        socket = tree.interface.new_socket(
            label, in_out="INPUT", socket_type="NodeSocket" + kind.replace("Angle", "Float"),
            parent=panels[panel], description=description)
        if kind == "Angle":
            socket.subtype = "ANGLE"
        socket.default_value = default
        if kind != "Bool":
            socket.min_value, socket.max_value = low, high
        tree["id_" + key] = socket.identifier

    group_in = nodes.new("NodeGroupInput")
    inputs = {s.identifier: s for s in group_in.outputs}
    p = {key: _Value(tree, inputs[tree["id_" + key]]) for _, key, *_ in PARAMS}

    # Locked exponents all take n1. A Switch also makes Blender gray out the unused inputs.
    for curve in ("around", "profile"):
        for key in LOCKED_KEYS:
            switch = nodes.new("GeometryNodeSwitch")
            switch.input_type = "FLOAT"
            for name, value in (("Switch", "lock"), ("False", key), ("True", "n1")):
                links.new(p[f"{curve}_{value}"].socket, switch.inputs[name])
            p[f"{curve}_{key}"] = _Value(tree, switch.outputs[0])

    def separate(socket):
        node = nodes.new("ShaderNodeSeparateXYZ")
        links.new(socket, node.inputs[0])
        return [_Value(tree, s) for s in node.outputs]

    # Sphere. Rounding the point count to a multiple of 2m puts a point on every
    # tip and every notch, which keeps creases straight.
    def round_up(count, m):
        step = m.math("MAXIMUM", 1.0) * 2.0
        return (count / step - 0.001).math("CEIL") * step

    sphere = nodes.new("GeometryNodeMeshUVSphere")
    segments = round_up(p["resolution"], p["around_m"])
    rings = round_up(p["resolution"] / 2.0, p["profile_m"])
    links.new(segments.socket, sphere.inputs["Segments"])
    links.new(rings.socket, sphere.inputs["Rings"])
    geometry = sphere.outputs["Mesh"]

    def largest(value):
        node = nodes.new("GeometryNodeAttributeStatistic")
        links.new(geometry, node.inputs["Geometry"])
        links.new(value.socket, node.inputs["Attribute"])
        return _Value(tree, node.outputs["Max"])

    def radius(angle, curve):
        """r(angle), scaled so its largest value is 1.

        Worked out in logarithms because large exponents overflow otherwise.
        """
        turn = angle * p[curve + "_m"] / 4.0

        def log_term(wave, scale, power):
            size = abs(wave)
            size = size * size.math("GREATER_THAN", 2e-5)  # rounding error at a true zero
            return (size.math("MAXIMUM", 1e-30) / scale).math("LOGARITHM", 2.718281828) * power

        t1 = log_term(turn.math("COSINE"), p[curve + "_a"], p[curve + "_n2"])
        t2 = log_term(turn.math("SINE"), p[curve + "_b"], p[curve + "_n3"])
        # log(exp(t1) + exp(t2))
        total = t1.math("MAXIMUM", t2) + (
            (abs(t1 - t2) * -1.0).math("EXPONENT") + 1.0).math("LOGARITHM", 2.718281828)
        log_r = total / p[curve + "_n1"] * -1.0
        # The floor stops notches from closing up into a single point.
        return (log_r - largest(log_r)).math("EXPONENT").math("MAXIMUM", 0.01)

    x, y, z = separate(nodes.new("GeometryNodeInputPosition").outputs[0])
    flat = (x * x + y * y).math("SQRT")  # cosine of the latitude
    around = radius(y.math("ARCTAN2", x), "around")
    profile = radius(z.math("ARCTAN2", flat), "profile")
    x, y, z = x * around * profile, y * around * profile, z * profile

    # Fit to Size
    width, depth, height = separate(p["size"].socket)
    reach = largest(abs(x).math("MAXIMUM", abs(y))) * 2.0
    x, y, z = x / reach * width, y / reach * depth, z / (largest(abs(z)) * 2.0) * height

    # Taper: 1 at one end, 1 - |taper| at the other
    along = z / height.math("MAXIMUM", 1e-6)  # -0.5 at the start, 0.5 at the end
    taper = p["taper"]
    narrow = (taper * along + abs(taper) * 0.5) * -1.0 + 1.0
    narrow = narrow.math("MAXIMUM", 0.01)
    x, y = x * narrow, y * narrow

    # Bend: the middle line becomes an arc whose ends stay at z = +-height / 2.
    # half is half the arc's angle, kept off zero so a straight shape is not 0 / 0.
    side = p["bend"].math("LESS_THAN", 0.0) * -2.0 + 1.0
    half = (abs(p["bend"]) * 0.5).math("MAXIMUM", 1e-5)
    turn = along * half * 2.0
    arch = (((half + turn) * 0.5).math("SINE") * ((half - turn) * 0.5).math("SINE")
            * height / half.math("SINE"))
    inward = x * side
    x = (arch + inward * turn.math("COSINE")) * side
    z = turn.math("SINE") * height / (half.math("SINE") * 2.0) + inward * turn.math("SINE")

    z = z + p["from_start"] * height * 0.5
    combine = nodes.new("ShaderNodeCombineXYZ")
    for value, target in zip((x, y, z), combine.inputs):
        links.new(value.socket, target)
    move = nodes.new("GeometryNodeSetPosition")
    links.new(geometry, move.inputs["Geometry"])
    links.new(combine.outputs[0], move.inputs["Position"])

    # Smooth shading, except across creases
    smooth = nodes.new("GeometryNodeSetShadeSmooth")
    links.new(move.outputs[0], smooth.inputs[0])
    shape = _crease(tree, smooth.outputs[0])

    # The object's own mesh is a lone placeholder point. Joining it in and
    # deleting it again passes the object's materials on to the shape.
    mark = nodes.new("GeometryNodeStoreNamedAttribute")
    mark.data_type = "BOOLEAN"
    mark.inputs["Name"].default_value = "placeholder"
    mark.inputs["Value"].default_value = True
    links.new(group_in.outputs["Geometry"], mark.inputs["Geometry"])
    join = nodes.new("GeometryNodeJoinGeometry")
    links.new(shape, join.inputs[0])
    links.new(mark.outputs[0], join.inputs[0])  # the newest link joins first, so material 0 is its
    marked = nodes.new("GeometryNodeInputNamedAttribute")
    marked.data_type = "BOOLEAN"
    marked.inputs["Name"].default_value = "placeholder"
    delete = nodes.new("GeometryNodeDeleteGeometry")
    links.new(join.outputs[0], delete.inputs["Geometry"])
    links.new(marked.outputs["Attribute"], delete.inputs["Selection"])
    material = nodes.new("GeometryNodeSetMaterialIndex")
    links.new(delete.outputs[0], material.inputs["Geometry"])
    links.new(material.outputs[0], nodes.new("NodeGroupOutput").inputs[0])
    return tree


def _build_crease():
    tree = bpy.data.node_groups.new("Superformula Creases", "GeometryNodeTree")
    tree.is_modifier = True
    tree[CREASE_TAG] = VERSION
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    start = tree.nodes.new("NodeGroupInput").outputs[0]
    tree.links.new(_crease(tree, start), tree.nodes.new("NodeGroupOutput").inputs[0])
    return tree


def _find_or_build(tag, build):
    for tree in bpy.data.node_groups:
        if tree.get(tag) == VERSION and tree.library is None:
            return tree
    return build()


def get_group():
    """The shape node group in this file, built on first use."""
    return _find_or_build(TAG, _build)


def get_crease_group():
    """The node group that keeps joins crisp, built on first use."""
    return _find_or_build(CREASE_TAG, _build_crease)


def find_modifier(obj):
    """The superformula modifier on obj, or None."""
    for modifier in obj.modifiers if obj else ():
        if modifier.type == "NODES" and modifier.node_group and TAG in modifier.node_group:
            return modifier
    return None


def get_input(modifier, key):
    """The modifier's live input for key. Its .value can be read, set and drawn.

    None if the shape was made by an older version that lacks this slider.
    """
    identifier = modifier.node_group.get("id_" + key)
    return getattr(modifier.properties.inputs, identifier) if identifier else None


def live_key(modifier, key):
    """The key of the input that decides key's value: n1 for a locked n2 or n3."""
    curve, _, name = key.partition("_")
    if name in LOCKED_KEYS:
        lock = get_input(modifier, curve + "_lock")
        if lock and lock.value:
            return curve + "_n1"
    return key
