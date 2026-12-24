# SPDX-License-Identifier: GPL-3.0-or-later
"""Superformula shapes with live sliders that combine with other objects.

From a script (all angles in radians):

    from bl_ext.user_default import superformula as sf

    body = sf.add("Body", "PUMPKIN", location=(0, 0, 1), material=skin)
    leg = sf.add("Leg", "LIMB", start=(0.5, 0, 1), end=(1.5, 0, 0), size=(0.3, 0.3, 1),
                 taper=0.6, bend=0.8, around_m=5)
    sf.combine(body, [leg])            # returns the number of separate pieces; 1 means joined
    sf.combine(body, [hole], "DIFFERENCE")

    leg.superformula.bend = 1.2        # every slider stays live
    sf.place(leg, (0.5, 0, 1), (2, 0, 0))   # move its two ends
    body.superformula.size = (3, 3, 2)      # joined parts stay on the surface
    sf.stick(hat, body)                # the same for a part that is not joined

    body.superformula.around_lock = True    # n1, n2 and n3 move as one, starting from n1
    body.superformula.around_n2 = 8         # sets all three
    body.superformula.around_lock = False   # they stay at 8 and are separate again

A misspelled slider or a value outside its limits raises an error. help(sf.add),
help(sf.combine) and sf.sliders() say more.
"""

import bpy
from bpy.props import (
    BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty)
from bpy_extras.object_utils import AddObjectHelper, object_data_add

from . import attach
from .attach import is_stuck, stick, stick_all, unstick
from .draw import VIEW3D_OT_superformula_draw_limb
from .nodes import LOCKED_KEYS, PARAMS, find_modifier, get_input, live_key
from .presets import PRESET_ITEMS, PRESETS
from .shapes import (
    add, apply_preset, combine, is_closed, make_live, parts_of, pieces, place, placeholder_mesh,
    separate)

OPERATIONS = (
    ("UNION", "Join", "Merge the selected objects into the active one"),
    ("DIFFERENCE", "Cut", "Cut the selected objects out of the active one"),
    ("INTERSECT", "Overlap", "Keep only what the active object shares with each selected one"),
)


def sliders():
    """Every slider as {name: (lowest, highest, what it does)}."""
    return {key: (low, high, text) for _, key, _, _, _, low, high, text in PARAMS}


# ---------------------------------------------------------------- settings by name

def _setting(key, label, kind, default, low, high, description):
    """A property on obj.superformula that reads and writes the modifier's input."""

    def read(self):
        socket = self.input(key)
        return socket.value if socket else default

    def write(self, value):
        if key.endswith("_lock") and self.input(key).value and not value:
            # Unlocking keeps the shape: n2 and n3 start from where n1 is now
            modifier, curve = find_modifier(self.id_data), key.removesuffix("lock")
            for name in LOCKED_KEYS:
                get_input(modifier, curve + name).value = self.input(curve + "n1").value
        self.input(key).value = value
        self.id_data.update_tag()

    options = dict(name=label, description=description, get=read, set=write)
    if kind == "Bool":
        return BoolProperty(**options)
    options.update(min=low, max=high)
    if kind == "Vector":
        return FloatVectorProperty(size=3, subtype="XYZ", **options)
    if kind == "Angle":
        return FloatProperty(subtype="ANGLE", **options)
    return (IntProperty if kind == "Int" else FloatProperty)(**options)


class SuperformulaSettings(bpy.types.PropertyGroup):
    __slots__ = ()
    __annotations__ = {key: _setting(key, *rest) for _, key, *rest in PARAMS}

    def input(self, key):
        """The input that decides this slider's value. Locked exponents share one."""
        modifier = find_modifier(self.id_data)
        return get_input(modifier, live_key(modifier, key)) if modifier else None

    def has(self, key):
        """Whether this object has the slider. Plain objects have none."""
        return self.input(key) is not None

    def __setattr__(self, key, value):
        # Blender drops errors raised inside a property's setter, and would let a
        # misspelled name through, so check here where scripts can see the error.
        limits = sliders()
        if key not in limits:
            raise AttributeError(f"no slider {key!r}; choose from {', '.join(limits)}")
        if find_modifier(self.id_data) is None:
            raise AttributeError(f"{self.id_data.name!r} is not a superformula object")
        if not self.has(key):
            raise AttributeError(f"{self.id_data.name!r} was made by an older version of the "
                                 f"add-on, which had no {key!r} slider")
        low, high, _ = limits[live_key(find_modifier(self.id_data), key)]
        if low is not None:
            for number in value if hasattr(value, "__len__") else (value,):
                if not low <= number <= high:
                    raise ValueError(f"{key} must be from {low:g} to {high:g}, not {number:g}")
        super().__setattr__(key, value)


# ---------------------------------------------------------------- operators

class MESH_OT_superformula_add(bpy.types.Operator, AddObjectHelper):
    """Add a superformula shape whose sliders stay live"""
    bl_idname = "mesh.superformula_add"
    bl_label = "Superformula"
    bl_options = {"REGISTER", "UNDO"}

    preset: EnumProperty(name="Preset", items=PRESET_ITEMS, default="STARFISH")

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def execute(self, context):
        label = PRESETS[self.preset][0]
        obj = object_data_add(context, placeholder_mesh(label), operator=self, name=label)
        make_live(obj, self.preset)
        return {"FINISHED"}


class OBJECT_OT_superformula_preset(bpy.types.Operator):
    """Set the sliders to a starting shape"""
    bl_idname = "object.superformula_preset"
    bl_label = "Load Preset"
    bl_options = {"REGISTER", "UNDO"}

    preset: EnumProperty(name="Preset", items=PRESET_ITEMS)

    @classmethod
    def poll(cls, context):
        return find_modifier(context.object) is not None

    def execute(self, context):
        apply_preset(context.object, self.preset)
        return {"FINISHED"}


class OBJECT_OT_superformula_combine(bpy.types.Operator):
    """Combine the selected objects with the active one, keeping all of them editable"""
    bl_idname = "object.superformula_combine"
    bl_label = "Combine"
    bl_options = {"REGISTER", "UNDO"}

    operation: EnumProperty(name="Operation", items=OPERATIONS)

    @classmethod
    def poll(cls, context):
        base = context.object
        return (context.mode == "OBJECT" and base is not None and base.type == "MESH"
                and any(o != base and o.type == "MESH" for o in context.selected_objects))

    @classmethod
    def description(cls, context, properties):
        return next(text for key, _, text in OPERATIONS if key == properties.operation)

    def execute(self, context):
        base = context.object
        parts = [o for o in context.selected_objects if o != base and o.type == "MESH"]
        try:
            count = combine(base, parts, self.operation)
        except ValueError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        if count != 1:
            self.report({"WARNING"}, f"{base.name} is now in {count} separate pieces")
        return {"FINISHED"}


class OBJECT_OT_superformula_separate(bpy.types.Operator):
    """Take this part out of the combination, leaving it as its own object"""
    bl_idname = "object.superformula_separate"
    bl_label = "Separate"
    bl_options = {"REGISTER", "UNDO"}

    modifier: StringProperty()

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.mode == "OBJECT"

    def execute(self, context):
        base = context.object
        modifier = next((m for m in parts_of(base) if m.name == self.modifier), None)
        if modifier is None:
            self.report({"ERROR"}, f"{base.name} has no combined part {self.modifier!r}")
            return {"CANCELLED"}
        separate(base, modifier)
        return {"FINISHED"}


class OBJECT_OT_superformula_stick(bpy.types.Operator):
    """Make the selected objects stay on the active shape, or on each other, when sliders change"""
    bl_idname = "object.superformula_stick"
    bl_label = "Stick to Surface"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return (context.mode == "OBJECT" and find_modifier(context.object) is not None
                and any(o != context.object for o in context.selected_objects))

    def execute(self, context):
        base = context.object
        try:
            stick_all([o for o in context.selected_objects if o != base], base)
        except ValueError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class OBJECT_OT_superformula_unstick(bpy.types.Operator):
    """Stop following the surface. The part still moves along with its parent"""
    bl_idname = "object.superformula_unstick"
    bl_label = "Unstick"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.object is not None and is_stuck(context.object)

    def execute(self, context):
        unstick(context.object)
        return {"FINISHED"}


# ---------------------------------------------------------------- interface

class VIEW3D_PT_superformula(bpy.types.Panel):
    bl_label = "Superformula"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Superformula"

    def draw(self, context):
        layout = self.layout
        layout.operator_menu_enum("mesh.superformula_add", "preset", text="Add Shape", icon="ADD")
        layout.operator("view3d.superformula_draw_limb", icon="GREASEPENCIL")
        obj = context.object
        if obj is None or obj.type != "MESH":
            return

        if is_stuck(obj):
            row = layout.row(align=True)
            row.label(text=f"Stuck to {obj.parent.name}", icon="PINNED")
            row.operator("object.superformula_unstick", text="", icon="X")
        modifier = find_modifier(obj)
        if modifier:
            layout.operator_menu_enum("object.superformula_preset", "preset", text="Load Preset")
            column = layout.column()
            column.use_property_split = True
            box, current, settings = column, None, obj.superformula
            for panel, key, label, *_ in PARAMS:
                socket = get_input(modifier, key)
                if socket is None or key.endswith("_lock"):  # made by an older version, or drawn below
                    continue
                if panel != current:
                    current = panel
                    box = column.box() if panel else column
                    if panel:
                        box.label(text=panel)
                curve, _, name = key.partition("_")
                if name == "n1" and settings.has(curve + "_lock"):
                    locked = getattr(settings, curve + "_lock")
                    row = box.row(align=True)
                    row.prop(socket, "value", text=label)
                    row.prop(settings, curve + "_lock", text="",
                             icon="LOCKED" if locked else "UNLOCKED")
                elif live_key(modifier, key) != key:  # follows n1, so show that value
                    row = box.row()
                    row.enabled = False
                    row.prop(settings, key, text=label)
                else:
                    box.prop(socket, "value", text=label)

        box = layout.box()
        box.label(text=f"Combine into {obj.name}")
        row = box.row(align=True)
        for operation, label, _ in OPERATIONS:
            row.operator("object.superformula_combine", text=label).operation = operation
        box.operator("object.superformula_stick", icon="PINNED")
        for part in parts_of(obj):
            row = box.row(align=True)
            row.label(text=part.object.name if part.object else "(deleted)")
            row.prop(part, "operation", text="")
            row.operator("object.superformula_separate", text="", icon="X").modifier = part.name
        if modifier or parts_of(obj):
            layout.operator("object.convert", text="Convert to Plain Mesh").target = "MESH"


def draw_add_menu(self, context):
    self.layout.operator_menu_enum(
        "mesh.superformula_add", "preset", text="Superformula", icon="LIGHTPROBE_SPHERE")


CLASSES = (
    SuperformulaSettings,
    MESH_OT_superformula_add,
    OBJECT_OT_superformula_preset,
    OBJECT_OT_superformula_combine,
    OBJECT_OT_superformula_separate,
    OBJECT_OT_superformula_stick,
    OBJECT_OT_superformula_unstick,
    VIEW3D_OT_superformula_draw_limb,
    VIEW3D_PT_superformula,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Object.superformula = bpy.props.PointerProperty(type=SuperformulaSettings)
    bpy.types.VIEW3D_MT_mesh_add.append(draw_add_menu)
    attach.register()


def unregister():
    attach.unregister()
    bpy.types.VIEW3D_MT_mesh_add.remove(draw_add_menu)
    del bpy.types.Object.superformula
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
