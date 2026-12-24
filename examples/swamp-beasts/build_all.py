"""Build the original beast and all variants in one file, in rows. CLEARS THE OPEN SCENE.

    blender --background --python build_all.py -- swamp-beasts.blend

Needs the Superformula 0.3.0 extension. Edit variants.py to make new beasts.
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beast import beast  # noqa: E402
from variants import VARIANTS  # noqa: E402

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
scene = bpy.context.scene
for i, (name, numbers) in enumerate(VARIANTS.items()):
    group = bpy.data.collections.new(name)
    scene.collection.children.link(group)
    bpy.context.view_layer.active_layer_collection = (
        bpy.context.view_layer.layer_collection.children[name])
    body, parts, pieces = beast(name, **numbers)
    body.location.x += i % 5 * 5  # the parts are parented to the body
    body.location.y += i // 5 * 9
    print(name, len(parts) + 1, "parts,", pieces, "piece(s)")
bpy.ops.object.light_add(type="SUN", rotation=(0.7, 0.2, -0.6))
bpy.context.object.data.energy = 3
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sys.argv[sys.argv.index("--") + 1]))
