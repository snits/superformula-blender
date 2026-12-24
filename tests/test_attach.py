"""Run with: python -m pytest tests   (needs bpy 5.3 and pytest)"""
import math, os, random, tempfile
import bpy, numpy as np, pytest
from mathutils import Vector
from test_superformula import closed, empty_scene, mesh, points, select, sf
from superformula import attach, nodes


def random_sliders(rng, obj):
    for _, key, _, kind, _, low, high, _ in nodes.PARAMS:
        if key == "resolution":
            continue
        value = (rng.random() < .5 if kind == "Bool" else rng.randint(low, high) if kind == "Int"
                 else [rng.uniform(.3, 4) for _ in range(3)] if kind == "Vector"
                 else rng.uniform(low, high) if low < 0
                 else math.exp(rng.uniform(math.log(max(low, .3)), math.log(min(high, 20)))))
        setattr(obj.superformula, key, value)


def test_math_matches_the_mesh():
    rng = random.Random(4)
    obj = sf.add("S", resolution=32)
    for _ in range(60):
        random_sliders(rng, obj)
        shape, p = attach.shape_of(obj), points(obj)
        segments = _segments(obj)
        rings = (len(p) - 2) // segments + 1
        want = [shape.point(math.pi * (1 - 2 * i / segments), math.pi * (j / rings - .5))
                for j in range(1, rings) for i in range(segments)]
        want = np.array(want)
        for q in p[:: max(1, len(p) // 40)]:
            near = min(np.linalg.norm(want - q, axis=1).min(),
                       *(np.linalg.norm(np.array(shape.point(0, s * math.pi / 2)) - q) for s in (-1, 1)))
            assert near < 2e-3


def _segments(obj):
    s = obj.superformula
    step = max(s.around_m, 1) * 2
    return math.ceil(s.resolution / step - .001) * step


def test_spot_undoes_point():
    rng = random.Random(5)
    obj = sf.add("S")
    for _ in range(200):
        random_sliders(rng, obj)
        obj.superformula.taper = rng.uniform(-.9, .9)
        for key in ('n1', 'n2', 'n3'):  # sharper spikes run into rounding error
            for curve in ('around_', 'profile_'):
                setattr(obj.superformula, curve + key, rng.uniform(1, 6))
        # Thicker or more bent shapes fold through themselves, so a point has several spots
        obj.superformula.bend = rng.uniform(-1, 1)
        obj.superformula.size = [rng.uniform(.3, 1), rng.uniform(.3, 1), rng.uniform(1, 4)]
        shape = attach.shape_of(obj)
        lon, lat = rng.uniform(-3, 3), rng.uniform(-1.4, 1.4)
        want = rng.uniform(.1, 1)
        point = shape.point(lon, lat, want)
        a, b, depth = shape.spot(point)
        assert (shape.point(a, b, depth) - point).length < 1e-3 and abs(depth - want) < 1e-2


def where(obj):
    bpy.context.view_layer.update()
    return obj.matrix_world.translation.copy()


def creature():
    body = sf.add("Body", size=(2, 2, 2), location=(3, 0, 1), rotation=(0, 0, .5))
    at = lambda *p: body.matrix_basis @ Vector(p)
    thigh = sf.add("Thigh", "LIMB", start=at(.9, 0, 0), end=at(2, 0, 0), size=(.4, .4, 1))
    shin = sf.add("Shin", "LIMB", start=at(1.95, 0, 0), end=at(1.95, 0, -1), size=(.3, .3, 1))
    foot = sf.add("Foot", "STARFISH", location=at(1.95, 0, -1.02), size=(.6, .6, .2))
    assert sf.combine(body, [foot, shin, thigh]) == 1
    return body, thigh, shin, foot


def test_joined_parts_form_a_chain_and_stay_joined():
    body, thigh, shin, foot = creature()
    assert (thigh.parent, shin.parent, foot.parent) == (body, thigh, shin)
    before = [where(o) for o in (thigh, shin, foot)]
    location = thigh.location.copy()
    body.superformula.size = (4, 4, 4)
    moved = [where(o) - b for o, b in zip((thigh, shin, foot), before)]
    want = body.matrix_world.to_3x3() @ Vector((.9, 0, 0))  # the thigh starts at .9
    assert all((m - want).length < 1e-4 for m in moved)
    assert thigh.location == location and sf.pieces(body) == 1 and closed(mesh(body))
    thigh.superformula.size = (.4, .4, 2)        # a longer thigh carries the shin and foot out
    assert ((where(foot) - before[2]).length > 1.5) and sf.pieces(body) == 1
    thigh.superformula.size = (.4, .4, 1.1)      # and back again
    body.superformula.size = (2, 2, 2)
    assert all((where(o) - b).length < 1e-4 for o, b in zip((thigh, shin, foot), before))


def test_moving_the_base_does_not_shift_parts_on_it():
    body, thigh, *_ = creature()
    body.location.x += 2
    where(body)
    assert np.isclose((where(thigh) - where(body)).length, .9, atol=1e-5)


def test_moving_a_part_by_hand_picks_a_new_spot():
    body = sf.add("Body")
    horn = sf.add("Horn", "LIMB", start=(.95, 0, 0), end=(2, 0, 0))
    sf.combine(body, [horn])
    sf.place(horn, (0, 0, .95), (0, 0, 2))
    where(horn)
    body.superformula.size = (2, 2, 4)
    assert (where(horn) - Vector((0, 0, 1.9))).length < 1e-4


def test_save_and_duplicate_keep_parts_stuck():
    body, thigh, *_ = creature()
    select(body, *body.children_recursive)
    bpy.ops.object.duplicate()
    copy = bpy.context.object
    start = where(thigh)
    copy.superformula.size = (4, 4, 4)
    assert (where(thigh) - start).length < 1e-6
    limb = next(c for c in copy.children)
    assert np.isclose((where(limb) - where(copy)).length, 1.8, atol=1e-4)
    path = os.path.join(tempfile.mkdtemp(), "t.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    body, thigh = bpy.data.objects["Body"], bpy.data.objects["Thigh"]
    body.superformula.size = (4, 4, 4)
    assert np.isclose((where(thigh) - where(body)).length, 1.8, atol=1e-4)


def test_stick_and_unstick_without_joining():
    body, hat = sf.add("Body"), sf.add("Hat", location=(0, 0, 1))
    bpy.ops.mesh.primitive_cube_add(location=(0, 1, 0))
    cube = bpy.context.object
    select(body, hat, cube)
    bpy.ops.object.superformula_stick()
    body.superformula.size = (4, 6, 8)
    assert (where(hat) - Vector((0, 0, 4))).length < 1e-4
    assert (where(cube) - Vector((0, 3, 0))).length < 1e-4
    assert not sf.parts_of(body)
    select(hat)
    bpy.ops.object.superformula_unstick()
    body.superformula.size = (2, 2, 2)
    assert (where(hat) - Vector((0, 0, 4))).length < 1e-4 and not sf.is_stuck(hat)
    with pytest.raises(ValueError, match="already follows"):
        sf.stick(body, hat)
    with pytest.raises(ValueError, match="not a superformula"):
        sf.stick(hat, cube)


def test_separating_a_middle_part_keeps_the_rest_attached():
    body, thigh, shin, foot = creature()
    before = where(foot)
    sf.separate(body, next(m for m in sf.parts_of(body) if m.object == thigh))
    assert thigh.parent is None and not sf.is_stuck(thigh)
    assert shin.parent == body and foot.parent == shin
    assert (where(foot) - before).length < 1e-5


def test_cuts_follow_too_and_hold_no_parts():
    body = sf.add("Body")
    hole = sf.add("Hole", location=(1, 0, 0), size=(.8, .8, .8))
    sf.combine(body, [hole], "DIFFERENCE")
    eye = sf.add("Eye", location=(1, 0, 0), size=(.5, .5, .5))
    sf.combine(body, [eye])
    assert eye.parent == body
    body.superformula.size = (4, 2, 2)
    assert (where(hole) - Vector((2, 0, 0))).length < 1e-4


def test_an_ordinary_mesh_as_base_still_carries_its_parts():
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    star = sf.add("Star", "STARFISH", location=(0, 0, 1))
    sf.combine(cube, [star])
    cube.location.x = 2
    assert star.parent == cube and not sf.is_stuck(star) and np.isclose(where(star).x, 2)


def test_a_part_in_the_middle_stays_in_the_middle():
    body, core = sf.add("Body"), sf.add("Core", location=(1e-4, 0, 0), size=(1, 1, 1))
    sf.combine(body, [core])
    body.superformula.size = (6, 6, 6)
    assert where(core).length < 1e-3


def test_undo_and_redo_keep_parts_stuck():
    body, thigh, *_ = creature()
    start = where(thigh)
    bpy.ops.ed.undo_push(message="before")
    body.superformula.size = (4, 4, 4)
    grown = where(thigh)
    assert (grown - start).length > .8
    bpy.ops.ed.undo_push(message="after")
    bpy.ops.ed.undo()
    assert (where(bpy.data.objects["Thigh"]) - start).length < 1e-5
    bpy.ops.ed.redo()
    assert (where(bpy.data.objects["Thigh"]) - grown).length < 1e-5


def test_an_old_creature_can_be_stuck_in_one_go():
    body, thigh, shin, foot = creature()
    for part in (thigh, shin, foot):       # as 0.2.0 left them: all on the body, nothing stuck
        bpy.context.view_layer.update()
        attach.set_parent(part, body)
        sf.unstick(part)
    before = where(foot)
    select(body, thigh, shin, foot)
    assert bpy.ops.object.superformula_stick() == {"FINISHED"}
    assert (thigh.parent, shin.parent, foot.parent) == (body, thigh, shin)
    assert (where(foot) - before).length < 1e-5
    body.superformula.size = (4, 4, 4)
    assert sf.pieces(body) == 1
    select(thigh, body)
    with pytest.raises(RuntimeError, match="already follows"):
        bpy.ops.object.superformula_stick()
