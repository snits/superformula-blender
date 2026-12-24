# SPDX-License-Identifier: GPL-3.0-or-later
"""Making and combining shapes. These are the functions scripts call."""

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

from . import attach
from .nodes import CREASE_TAG, PARAMS, get_crease_group, get_group
from .presets import PRESETS

PREFIX = "Superformula "  # marks the Boolean modifiers this add-on made
CREASES = "Superformula creases"


# ---------------------------------------------------------------- making shapes

def placeholder_mesh(name):
    """The single point that the node group replaces with the shape."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(0, 0, 0)], [], [])
    return mesh


def make_live(obj, preset):
    """Turn an object holding a placeholder mesh into a superformula shape."""
    obj.modifiers.new("Superformula", "NODES").node_group = get_group()
    apply_preset(obj, preset)


def apply_preset(obj, preset):
    """Set the sliders to a preset, which unlocks the exponents.

    A limb that has been placed keeps its size and place.
    """
    if preset not in PRESETS:
        raise ValueError(f"no preset {preset!r}; choose from {', '.join(PRESETS)}")
    settings, values = obj.superformula, PRESETS[preset][1]
    keep = {"resolution"} | ({"size", "from_start"} if settings.from_start else set())
    for _, key, _, _, default, *_ in PARAMS:
        if key not in keep and settings.has(key):
            setattr(settings, key, values.get(key, default))


def add(name, preset="SPHERE", *, start=None, end=None, roll=0.0,
        location=(0, 0, 0), rotation=(0, 0, 0), material=None, **sliders):
    """Add a shape and return it.

    Give start and end to run the shape's length from one point to the other. The
    height in size is then ignored. Otherwise give location and rotation. sliders
    are the names on obj.superformula, such as around_m=5 or taper=0.6.
    """
    if (start is None) != (end is None):
        raise ValueError("give both start and end, or neither")
    obj = bpy.data.objects.new(name, placeholder_mesh(name))
    try:
        make_live(obj, preset)
        # Locks first and n1 last, so the order given makes no difference and a locked n1 wins
        for key in sorted(sliders, key=lambda k: (not k.endswith("_lock"), k.endswith("_n1"))):
            setattr(obj.superformula, key, sliders[key])
        if start is None:
            obj.location, obj.rotation_euler = location, rotation
        else:
            place(obj, start, end, roll)
    except Exception:
        bpy.data.meshes.remove(obj.data)  # takes the object with it
        raise
    if material:
        obj.data.materials.append(material)
    bpy.context.collection.objects.link(obj)
    return obj


def place(obj, start, end, roll=0.0):
    """Run obj's length from start to end, in world space.

    The side a positive bend arches towards faces up. roll turns it, in radians.
    """
    start, end = Vector(start), Vector(end)
    length = (end - start).length
    if length < 1e-6:
        raise ValueError("start and end are the same point")
    settings = obj.superformula
    settings.from_start = True
    settings.size = (settings.size[0], settings.size[1], length)
    turn = (end - start).to_track_quat("Z", "X") @ Quaternion((0, 0, 1), roll)
    if obj.parent:
        bpy.context.view_layer.update()  # so the parent's position is current
    obj.matrix_world = Matrix.LocRotScale(start, turn, None)


# ---------------------------------------------------------------- combining

def parts_of(obj):
    """The Boolean modifiers on obj that this add-on made."""
    return [m for m in obj.modifiers if m.type == "BOOLEAN" and m.name.startswith(PREFIX)]


def is_built_from(obj, target):
    """Whether target is a part of obj, or a part of one of its parts."""
    sources = [m.object for m in obj.modifiers if m.type == "BOOLEAN" and m.object]
    return target in sources or any(is_built_from(source, target) for source in sources)


def _surface(obj):
    """obj's finished surface as a bmesh. The caller frees it."""
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    surface = bmesh.new()
    surface.from_mesh(evaluated.to_mesh())
    evaluated.to_mesh_clear()
    return surface


def is_closed(obj):
    """Whether obj's surface has no holes or loose pieces."""
    surface = _surface(obj)
    closed = bool(surface.faces) and all(edge.is_manifold for edge in surface.edges)
    surface.free()
    return closed


def pieces(obj):
    """How many unconnected pieces obj's surface has. More than 1 can mean a gap."""
    surface = _surface(obj)
    left, count = set(surface.verts), 0
    while left:
        count += 1
        reached = [left.pop()]
        while reached:
            for edge in reached.pop().link_edges:
                for vert in edge.verts:
                    if vert in left:
                        left.remove(vert)
                        reached.append(vert)
    surface.free()
    return count


def combine(base, parts, operation="UNION"):
    """Join parts to base (UNION), cut them out (DIFFERENCE) or keep the overlap (INTERSECT).

    Everything stays editable. Each loose part sticks to the shape its origin is in or
    closest to, so it stays attached when sliders change (see attach.py). Combining the same pair again changes the operation.
    Returns the number of separate pieces in the result.
    """
    parts = list(parts)
    if operation not in {"UNION", "DIFFERENCE", "INTERSECT"}:
        raise ValueError(f"no operation {operation!r}; use UNION, DIFFERENCE or INTERSECT")
    for obj in (base, *parts):
        if obj.type != "MESH":
            raise ValueError(f"{obj.name} is not a mesh")
    for part in parts:
        if part == base:
            raise ValueError(f"{base.name} cannot be combined with itself")
        if is_built_from(part, base):
            raise ValueError(f"{base.name} is already part of {part.name}")
    bpy.context.view_layer.update()
    ancestors, above = [], base.parent
    while above:
        ancestors.append(above)
        above = above.parent
    # Look at every surface before changing anything: each look after a change
    # would recalculate everything joined so far.
    closed = {obj: is_closed(obj) for obj in (base, *parts)}
    others = [m.object for m in parts_of(base)
              if m.object and m.operation == "UNION" and m.object not in parts]
    for part in parts:
        modifier = next((m for m in parts_of(base) if m.object == part), None)
        if modifier is None:
            modifier = base.modifiers.new(PREFIX + part.name, "BOOLEAN")
            # Manifold is about three times faster but gives nothing for open meshes.
            modifier.solver = "MANIFOLD" if closed[base] and closed[part] else "EXACT"
            modifier.material_mode = "TRANSFER"  # each part keeps its own material
            modifier.object = part
        modifier.operation = operation
        # The part stays selectable as a wireframe.
        part.display_type = "WIRE"
        part.hide_render = True
    loose = [part for part in parts if part.parent is None and part not in ancestors]
    if operation == "UNION":
        attach.stick_to_nearest(base, loose, others)
    else:  # a cut follows the base but is nothing to attach other parts to
        for part in loose:
            attach.stick_to_nearest(base, [part])
    if parts and _creases(base) is None:
        # Without this, highlights smear across the new edges where parts meet.
        modifier = base.modifiers.new(CREASES, "NODES")
        modifier.node_group = get_crease_group()
        modifier.use_pin_to_last = True
    bpy.context.view_layer.update()
    return pieces(base)


def separate(base, modifier):
    """Undo one combination, given its modifier from parts_of(base)."""
    part = modifier.object
    base.modifiers.remove(modifier)
    if not parts_of(base) and _creases(base):
        base.modifiers.remove(_creases(base))
    if part is None:  # the part was deleted
        return
    bpy.context.view_layer.update()
    joined = {m.object for m in parts_of(base)}
    if part.parent == base or part.parent in joined:
        attach.set_parent(part, None)
        attach.unstick(part)
    left_behind = [child for child in part.children if child in joined]
    for child in left_behind:
        attach.set_parent(child, None)
    attach.stick_to_nearest(base, left_behind, joined - set(left_behind))
    if not any(m.object == part for o in bpy.data.objects for m in parts_of(o)):
        part.display_type = "TEXTURED"
        part.hide_render = False


def _creases(obj):
    return next((m for m in obj.modifiers if m.type == "NODES" and m.node_group
                 and CREASE_TAG in m.node_group), None)
