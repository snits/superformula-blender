"""Run with: python -m pytest tests   (needs bpy 5.3 and pytest)"""
import math, os, random, sys, tempfile
import bpy  # must come before bmesh
import bmesh, numpy as np, pytest
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import superformula as sf
from superformula import nodes
from superformula.presets import PRESETS

sf.register()


@pytest.fixture(autouse=True)
def empty_scene():
    bpy.ops.wm.read_homefile(use_empty=True)


def add(preset="SPHERE", location=(0, 0, 0), **settings):
    bpy.ops.mesh.superformula_add(preset=preset, location=location)
    obj = bpy.context.object
    for key, value in settings.items():
        setattr(obj.superformula, key, value)
    return obj


def mesh(obj):
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    bm.from_mesh(evaluated.to_mesh())
    return bm


def points(obj):
    bm = mesh(obj)
    return np.array([v.co[:] for v in bm.verts], dtype=float)


def closed(bm):
    return bool(bm.edges) and all(e.is_manifold and e.is_contiguous for e in bm.edges)


def volume(obj):
    bm = mesh(obj)
    return bm.calc_volume(signed=True)


def select(active, *others):
    bpy.ops.object.select_all(action="DESELECT")
    for o in (active, *others):
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


def reference(theta, m, n1, n2, n3, a, b):
    t = m * theta / 4
    c, s = abs(np.cos(t)), abs(np.sin(t))
    c, s = np.where(c < 1e-9, 0, c), np.where(s < 1e-9, 0, s)
    return ((c / a) ** n2 + (s / b) ** n3) ** (-1 / n1)


def test_default_is_a_sphere():
    r = np.linalg.norm(points(add()), axis=1)
    assert np.allclose(r, 1, atol=1e-5)


@pytest.mark.parametrize("curve", [
    (5, .6, 1.7, 1.7, 1, 1), (3, 5, 6, 6, 1, 1), (8, 2, 6, 6, 1, .7), (7, .3, .4, .9, 1, 1), (4, 30, 30, 30, 1, 1)])
def test_matches_the_formula(curve):
    keys = ("m", "n1", "n2", "n3", "a", "b")
    # Equator of the shape against the formula, up to the overall scale
    obj = add(**{"around_" + k: v for k, v in zip(keys, curve)})
    p = points(obj)
    p = p[abs(p[:, 2]) < 1e-6]
    assert len(p) >= 64
    got = np.hypot(p[:, 0], p[:, 1])
    step = 2 * np.pi / len(p)  # exact angles, since read-back ones carry rounding error
    want = reference(np.round(np.arctan2(p[:, 1], p[:, 0]) / step) * step, *curve)
    want /= want.max(); got /= got.max()
    keep = want > 0.011
    assert np.allclose(got[keep], want[keep], atol=2e-3)
    # Side profile: with a round "around", undo the separate width/height scaling
    obj = add(**{"profile_" + k: v for k, v in zip(keys, curve)}, resolution=128)
    p = points(obj)
    p = p[(abs(p[:, 1]) < 1e-6) & (p[:, 0] >= -1e-6)]
    fi = np.linspace(-np.pi / 2, np.pi / 2, len(p))
    r = reference(fi, *curve); r = np.maximum(r / r.max(), .01)
    x, z = r * np.cos(fi), r * np.sin(fi)
    order = np.lexsort((np.round(np.arctan2(p[:, 2] * abs(z).max(), p[:, 0] * x.max()), 6),))
    assert np.allclose(p[order, 0], x / x.max(), atol=3e-3)
    assert np.allclose(p[order, 2], z / abs(z).max(), atol=3e-3)


@pytest.mark.parametrize("preset", PRESETS)
def test_presets_are_closed_and_fit_their_size(preset):
    obj = add(preset)
    bm = mesh(obj)
    assert closed(bm) and bm.calc_volume(signed=True) > 0
    p, size = points(obj), np.array(obj.superformula.size)
    extent = 2 * abs(p).max(axis=0)
    assert np.isclose((extent / size)[:2].max(), 1, atol=1e-4)
    assert np.isclose((extent / size)[2], 1, atol=1e-4)


def test_random_settings_stay_finite_and_closed():
    rng = random.Random(1)
    obj = add(resolution=48)
    for _ in range(150):
        for _, key, _, kind, _, low, high, _ in nodes.PARAMS:
            if key in ("size", "resolution"):
                continue
            if kind == "Bool":
                value = rng.random() < 0.5
            elif kind == "Int":
                value = rng.randint(low, high)
            elif low < 0:
                value = rng.uniform(low, high)
            else:
                value = math.exp(rng.uniform(math.log(max(low, .05)), math.log(high)))
            setattr(obj.superformula, key, value)
        bm = mesh(obj)
        assert closed(bm)
        assert all(math.isfinite(c) and abs(c) < 3 for v in bm.verts for c in v.co)


def test_combine_stays_live_and_separates():
    body = add("ROUNDED_BOX")
    limb = add("LIMB", location=(0, 0, 1.2))
    alone = volume(body)
    select(body, limb)
    assert bpy.ops.object.superformula_combine(operation="UNION") == {"FINISHED"}
    joined = volume(body)
    assert alone < joined < alone + volume(limb) and closed(mesh(body))
    limb.superformula.size = (1, 1, 2)          # slider on the part changes the whole
    assert closed(mesh(body))
    fatter = volume(body)
    assert fatter > joined * 1.02
    body.superformula.size = (3, 3, 3)          # slider on the base too
    assert volume(body) > fatter * 2
    body.superformula.size = (2, 2, 2)
    bpy.ops.object.superformula_combine(operation="DIFFERENCE")  # same pair: switches, not stacks
    assert len(sf.parts_of(body)) == 1 and volume(body) < alone
    body.location.x = 5                          # part follows the base
    bpy.context.view_layer.update()
    assert np.isclose(limb.matrix_world.translation.x, 5)
    bpy.ops.object.superformula_separate(modifier=sf.parts_of(body)[0].name)
    assert np.isclose(volume(body), alone) and limb.parent is None and not limb.hide_render
    bpy.context.view_layer.update()
    assert np.isclose(limb.matrix_world.translation.x, 5)


def test_combines_with_an_ordinary_mesh_and_refuses_loops():
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    star = add("STARFISH", location=(0, 0, 1))
    select(cube, star)
    bpy.ops.object.superformula_combine(operation="UNION")
    assert volume(cube) > 8.02
    select(star, cube)
    with pytest.raises(RuntimeError, match="already part of"):
        bpy.ops.object.superformula_combine(operation="UNION")


def test_survives_save_duplicate_keyframe_and_convert():
    obj = add("STARFISH")
    select(obj)
    bpy.ops.object.duplicate()
    copy = bpy.context.object
    copy.superformula.around_m = 7
    assert obj.superformula.around_m == 5 and copy.superformula.around_m == 7
    assert sum(nodes.TAG in t for t in bpy.data.node_groups) == 1
    before = volume(copy)
    path = os.path.join(tempfile.mkdtemp(), "t.blend")
    name = copy.name
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    copy = bpy.data.objects[name]
    assert copy.superformula.around_m == 7 and np.isclose(volume(copy), before)
    slot = nodes.get_input(nodes.find_modifier(copy), "around_n1")
    slot.value = .6; slot.keyframe_insert("value", frame=1)
    slot.value = 5; slot.keyframe_insert("value", frame=20)
    bpy.context.scene.frame_set(1); v1 = volume(copy)
    bpy.context.scene.frame_set(20); assert volume(copy) > v1 * 1.1
    select(copy)
    bpy.ops.object.convert(target="MESH")
    assert len(copy.modifiers) == 0 and len(copy.data.vertices) > 1000


def test_open_meshes_still_combine():
    bpy.ops.mesh.primitive_monkey_add()  # has open edges
    monkey = bpy.context.object
    before = len(mesh(monkey).verts)
    limb = add("LIMB", location=(0, 0, 1))
    select(monkey, limb)
    bpy.ops.object.superformula_combine(operation="UNION")
    assert len(mesh(monkey).verts) > before


def test_materials_follow_their_parts():
    body, limb = add("SPHERE"), add("LIMB", location=(0, 0, 1.2))
    for obj, name in ((body, "skin"), (limb, "horn")):
        obj.data.materials.append(bpy.data.materials.new(name))
    select(body, limb)
    bpy.ops.object.superformula_combine(operation="UNION")
    bpy.context.view_layer.update()
    result = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    used = {result.materials[p.material_index].name for p in result.polygons}
    assert used == {"skin", "horn"}


def test_base_already_parented_to_the_part():
    limb, body = add("LIMB"), add("SPHERE")
    body.parent = limb
    select(body, limb)
    bpy.ops.object.superformula_combine(operation="UNION")
    assert limb.parent is None and volume(body) > 0


def test_plain_objects_reject_settings():
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    with pytest.raises(AttributeError, match="not a superformula"):
        cube.superformula.around_m = 3
    assert cube.superformula.around_m == 4 and not cube.modifiers


def test_unregisters_cleanly():
    sf.unregister()
    assert not hasattr(bpy.types.Object, "superformula")
    sf.register()


def test_bad_settings_raise():
    obj = add("LIMB")
    settings = obj.superformula
    before = {k: tuple(v) if k == "size" else v for k in sf.sliders() for v in [getattr(settings, k)]}
    with pytest.raises(AttributeError, match="no slider 'lobes'"):
        settings.lobes = 3
    for key, value in dict(around_m=99, around_n1=0, bend=60, taper=2, size=(1, -1, 1)).items():
        with pytest.raises(ValueError, match=key):
            setattr(settings, key, value)
    assert before == {k: tuple(v) if k == "size" else v for k in before for v in [getattr(settings, k)]}
    objects = len(bpy.data.objects)
    with pytest.raises(AttributeError):
        sf.add("x", "LIMB", lobes=3)
    with pytest.raises(ValueError, match="no preset"):
        sf.add("x", "LEG")
    assert len(bpy.data.objects) == objects  # a failed add leaves nothing behind


def world(obj):
    bpy.context.view_layer.update()
    return [obj.matrix_world @ Vector(p) for p in points(obj)]


@pytest.mark.parametrize("bend", [0, 0.001, 0.8, -0.8, math.pi, -math.pi])
@pytest.mark.parametrize("taper", [0, 0.7, -1])
def test_limbs_reach_both_points(bend, taper):
    for start, end in (((1, 2, 3), (2, 0, 3.5)), ((0, 0, 1), (0, 0, 0)), ((0, 0, 0), (0, 3, 0))):
        limb = sf.add("Leg", "LIMB", start=start, end=end, size=(.3, .3, 9), bend=bend, taper=taper)
        assert closed(mesh(limb)) and volume(limb) > 0
        p = world(limb)
        for target in (start, end):
            assert min((q - Vector(target)).length for q in p) < 2e-3
    limb.superformula.size = (.3, .3, 1)  # shortening keeps the start in place
    assert min(q.length for q in world(limb)) < 2e-3


def test_taper_bend_and_roll_directions():
    kw = dict(start=(0, 0, 0), end=(2, 0, 0), size=(.4, .4, 1))
    p = np.array(world(sf.add("t", "LIMB", taper=.8, **kw)))
    width = lambda q, x: np.ptp(q[abs(q[:, 0] - x) < .15][:, 1])
    assert width(p, 1.7) < width(p, .3) * .6
    p = np.array(world(sf.add("t", "LIMB", taper=-.8, **kw)))
    assert width(p, .3) < width(p, 1.7) * .6
    middle = lambda o: np.mean([q for q in world(o) if abs(q[0] - 1) < .1], axis=0)
    assert middle(sf.add("t", "LIMB", bend=1.5, **kw))[2] > .3    # arches up
    assert middle(sf.add("t", "LIMB", bend=-1.5, **kw))[2] < -.3
    assert abs(middle(sf.add("t", "LIMB", bend=1.5, roll=math.pi / 2, **kw))[1]) > .3


def test_script_combine_reports_gaps_and_keeps_joins_crisp():
    body = sf.add("Body")
    leg = sf.add("Leg", "LIMB", start=(.5, 0, 0), end=(2, 0, 0))
    assert sf.combine(body, [leg]) == 1
    sf.place(leg, (3, 0, 0), (4, 0, 0))
    assert sf.pieces(body) == 2
    sf.place(leg, (.5, 0, 0), (2, 0, 0))
    bump = sf.add("Bump", location=(0, 0, 1), size=(.8, .8, .8))
    sf.combine(body, [bump])
    assert body.modifiers[-1].name == sf.shapes.CREASES
    bm = mesh(body)
    seam = [e for e in bm.edges if abs(e.calc_face_angle()) > .75]
    assert seam and not any(e.smooth for e in seam)
    for modifier in sf.parts_of(body):
        sf.separate(body, modifier)
    assert len(body.modifiers) == 1
    with pytest.raises(ValueError):
        sf.combine(body, [body])
    with pytest.raises(ValueError):
        sf.combine(body, [leg], "JOIN")


def test_place_a_part_whose_base_moved():
    body = sf.add("Body")
    leg = sf.add("Leg", "LIMB", start=(.5, 0, 0), end=(2, 0, 0))
    sf.combine(body, [leg])
    body.location, body.rotation_euler = (3, 1, 0), (0, 0, 1)
    sf.place(leg, (3, 1, 0), (5, 1, 0))
    assert min((q - Vector((5, 1, 0))).length for q in world(leg)) < 2e-3


def test_loading_a_preset_keeps_a_placed_limb_in_place():
    leg = sf.add("Leg", "LIMB", start=(0, 0, 0), end=(0, 0, 3), size=(.4, .4, 1))
    select(leg)
    bpy.ops.object.superformula_preset(preset="STARFISH")
    assert leg.superformula.around_m == 5 and leg.superformula.from_start
    assert np.isclose(leg.superformula.size[2], 3)


def test_files_from_0_1_0_still_work():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(__file__), "made_by_0_1_0.blend"))
    beetle, shell = bpy.data.objects["Beetle"], bpy.data.objects["Shell"]
    before = volume(beetle)
    assert before > 0 and not shell.superformula.has("bend")
    shell.superformula.around_m = 10
    assert not np.isclose(volume(beetle), before)
    with pytest.raises(AttributeError, match="older version"):
        shell.superformula.bend = 1
    sf.apply_preset(shell, "SPHERE")
    horn = sf.add("New horn", "LIMB", start=(0, 0, 1), end=(0, 0, 3), bend=1)
    assert sf.combine(beetle, [horn]) >= 1 and horn.superformula.has("bend")
