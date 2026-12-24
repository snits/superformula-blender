# SPDX-License-Identifier: GPL-3.0-or-later
"""Drawing a limb in the 3D view with two clicks."""

import bpy
from bpy.props import EnumProperty
from bpy_extras import view3d_utils

from . import shapes
from .presets import PRESET_ITEMS

THICKNESS = 0.25  # starting width as a share of the length


class VIEW3D_OT_superformula_draw_limb(bpy.types.Operator):
    """Click where a limb starts, then where it ends. Clicks land on surfaces"""
    bl_idname = "view3d.superformula_draw_limb"
    bl_label = "Draw Limb"
    bl_options = {"REGISTER", "UNDO"}

    preset: EnumProperty(name="Preset", items=PRESET_ITEMS, default="LIMB")

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.area and context.area.type == "VIEW_3D"

    def invoke(self, context, event):
        self.limb, self.start, self.on_surface = None, None, False
        self.before = context.view_layer.objects.active, list(context.selected_objects)
        # Started from the sidebar, context.region is the sidebar
        self.region = next(r for r in context.area.regions if r.type == "WINDOW")
        self.view = context.space_data.region_3d
        context.window.cursor_modal_set("CROSSHAIR")
        context.area.header_text_set("Click where the limb starts. Esc cancels")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type in {"ESC", "RIGHTMOUSE"}:
            if self.limb:
                bpy.data.meshes.remove(self.limb.data)
                active, selected = self.before
                context.view_layer.objects.active = active
                for obj in selected:
                    obj.select_set(True)
            self.finish(context)
            return {"CANCELLED"}
        mouse = event.mouse_x - self.region.x, event.mouse_y - self.region.y
        if self.start and event.type in {"MOUSEMOVE", "LEFTMOUSE"}:
            self.stretch_to(context, mouse)
        if event.type == "LEFTMOUSE" and event.value == "PRESS":
            if self.start is None:
                self.start, self.on_surface = self.point_under(
                    context, mouse, context.scene.cursor.location)
                context.area.header_text_set("Click where the limb ends. Esc cancels")
            elif self.limb:
                self.finish(context)
                return {"FINISHED"}
            return {"RUNNING_MODAL"}
        if event.type == "MOUSEMOVE":
            return {"RUNNING_MODAL"}
        return {"PASS_THROUGH"}  # zooming and orbiting still work

    def finish(self, context):
        context.window.cursor_modal_restore()
        context.area.header_text_set(None)

    def stretch_to(self, context, mouse):
        end, _ = self.point_under(context, mouse, self.start)
        along = end - self.start
        if along.length < 1e-3:
            return
        if self.limb is None:
            self.limb = shapes.add("Limb", self.preset)
            for obj in context.selected_objects:
                obj.select_set(False)
            self.limb.select_set(True)
            context.view_layer.objects.active = self.limb
        width = along.length * THICKNESS
        self.limb.superformula.size = (width, width, along.length)
        # Rounded ends only touch at a tip, so sink the start for a solid join.
        sink = along.normalized() * width / 2 if self.on_surface else along * 0
        shapes.place(self.limb, self.start - sink, end)

    def point_under(self, context, mouse, depth):
        """The surface point under the mouse, or a point as far away as depth."""
        origin = view3d_utils.region_2d_to_origin_3d(self.region, self.view, mouse)
        ray = view3d_utils.region_2d_to_vector_3d(self.region, self.view, mouse)
        while True:
            hit, point, _, _, obj, _ = context.scene.ray_cast(
                context.evaluated_depsgraph_get(), origin, ray)
            if not hit:
                return view3d_utils.region_2d_to_location_3d(
                    self.region, self.view, mouse, depth), False
            if self.limb is None or obj.original != self.limb:
                return point, True
            origin = point + ray * 1e-4  # look past the limb being drawn
