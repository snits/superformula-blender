"""Run with: python -m pytest tests   (needs bpy 5.3 and pytest)"""
import os, tempfile
import bpy, numpy as np, pytest
from test_superformula import closed, empty_scene, mesh, points, select, sf, volume
from superformula import attach, nodes

PINCHED = dict(around_m=5, around_n1=.5, around_n2=1.7, around_n3=3)


def exponents(obj, curve="around"):
    return [round(getattr(obj.superformula, f"{curve}_{n}"), 4) for n in ("n1", "n2", "n3")]


def socket(obj, key):
    return nodes.get_input(nodes.find_modifier(obj), key)


@pytest.mark.parametrize("curve, other", [("around", "profile"), ("profile", "around")])
def test_a_locked_shape_uses_n1_for_all_three(curve, other):
    values = dict(m=4, n1=6, n2=1.7, n3=3)
    locked = sf.add("Locked", **{f"{curve}_{k}": v for k, v in values.items()})
    twin = sf.add("Twin", **{f"{curve}_{k}": v for k, v in (values | dict(n2=6, n3=6)).items()})
    assert not np.allclose(points(locked), points(twin), atol=1e-3)
    setattr(locked.superformula, curve + "_lock", True)
    assert np.allclose(points(locked), points(twin), atol=1e-5)
    assert exponents(locked, curve) == [6, 6, 6] and exponents(locked, other) == [2, 2, 2]


def test_dragging_n1_in_the_panel_moves_all_three():
    obj, twin = sf.add("S", around_lock=True), sf.add("T", around_n1=9, around_n2=9, around_n3=9)
    socket(obj, "around_n1").value = 9  # the panel's slider is the modifier's own input
    obj.update_tag()
    assert exponents(obj) == [9, 9, 9] and np.allclose(points(obj), points(twin), atol=1e-5)


@pytest.mark.parametrize("key", ["around_n1", "around_n2", "around_n3"])
def test_setting_any_locked_exponent_sets_all_three(key):
    obj = sf.add("S", around_lock=True)
    setattr(obj.superformula, key, 7)
    assert exponents(obj) == [7, 7, 7]


def test_unlocking_keeps_the_shape():
    obj = sf.add("S", **PINCHED, around_lock=True)
    obj.superformula.around_n1 = 4
    before = points(obj)
    obj.superformula.around_lock = False
    assert exponents(obj) == [4, 4, 4] and np.allclose(points(obj), before, atol=1e-6)
    obj.superformula.around_n2 = 8
    assert exponents(obj) == [4, 8, 4]
    obj.superformula.around_lock = False  # already unlocked, so nothing to copy
    assert exponents(obj) == [4, 8, 4]


def test_locked_exponents_share_the_limits_of_n1():
    obj = sf.add("S")
    obj.superformula.around_n2 = 0
    obj.superformula.around_lock = True
    with pytest.raises(ValueError, match="around_n2 must be from 0.05"):
        obj.superformula.around_n2 = 0  # n1 divides, so it cannot be 0
    assert exponents(obj) == [2, 2, 2]


def test_add_locks_first_whatever_the_order():
    a = sf.add("A", around_n2=5, around_lock=True)
    b = sf.add("B", around_lock=True, around_n2=5)
    assert exponents(a) == exponents(b) == [5, 5, 5]
    c = sf.add("C", around_n1=4, around_n2=5, around_n3=6, around_lock=True)
    assert exponents(c) == [4, 4, 4]  # n1 wins, as it does when the lock is closed later


def test_copying_every_slider_copies_the_shape():
    free, locked = sf.add("Free", **PINCHED), sf.add("Locked", around_m=5, around_n1=5, around_lock=True)
    for source, start in ((free, dict(around_lock=True)), (locked, PINCHED)):
        copy = sf.add("Copy", **start)
        for key in sf.sliders():
            setattr(copy.superformula, key, getattr(source.superformula, key))
        assert exponents(copy) == exponents(source)
        assert copy.superformula.around_lock == source.superformula.around_lock
        assert np.allclose(points(copy), points(source), atol=1e-5)


def test_a_preset_loads_exactly_on_a_locked_shape():
    obj = sf.add("S", around_lock=True, profile_lock=True)
    sf.apply_preset(obj, "STARFISH")
    assert exponents(obj) == [.12, 1.7, 1.7] and not obj.superformula.around_lock


def test_parts_stay_on_a_locked_shape():
    # Uneven sockets underneath, so ignoring the lock would put the part somewhere else
    body = sf.add("Body", **PINCHED, profile_lock=True)
    body.superformula.around_lock = True
    eye = sf.add("Eye", location=attach.shape_of(body).point(.5, .4), size=(.3, .3, .3))
    assert sf.combine(body, [eye]) == 1

    def off():
        bpy.context.view_layer.update()
        alone = sf.add("Alone", **{k: getattr(body.superformula, k) for k in sf.sliders()})
        return np.linalg.norm(points(alone) - eye.matrix_world.translation, axis=1).min()

    start = eye.matrix_world.translation.copy()
    socket(body, "around_n1").value = 12
    socket(body, "profile_n1").value = 12
    body.update_tag()
    assert off() < .06 and (eye.matrix_world.translation - start).length > .1
    now = eye.matrix_world.translation.copy()
    body.superformula.around_lock = body.superformula.profile_lock = False
    assert off() < .06 and (eye.matrix_world.translation - now).length < 1e-5
    assert sf.pieces(body) == 1 and closed(mesh(body))


def test_lock_survives_save_duplicate_and_keyframes():
    obj = sf.add("S", **PINCHED, around_lock=True)
    select(obj)
    bpy.ops.object.duplicate()
    assert bpy.context.object.superformula.around_lock
    path = os.path.join(tempfile.mkdtemp(), "t.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    obj = bpy.data.objects["S"]
    assert obj.superformula.around_lock and exponents(obj) == [.5, .5, .5]
    slot = socket(obj, "around_n1")
    slot.value = 3; slot.keyframe_insert("value", frame=1)
    slot.value = 30; slot.keyframe_insert("value", frame=20)
    twin = sf.add("T", around_m=5, around_n1=30, around_n2=30, around_n3=30)
    bpy.context.scene.frame_set(20)
    assert np.isclose(volume(obj), volume(twin), rtol=1e-4)


def test_shapes_from_older_versions_have_no_lock_but_still_work():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(__file__), "made_by_0_1_0.blend"))
    old = bpy.data.objects["Shell"]
    assert not old.superformula.has("around_lock") and not old.superformula.around_lock
    with pytest.raises(AttributeError, match="older version"):
        old.superformula.around_lock = True
    old.superformula.around_n1, old.superformula.around_n2 = 3, 7
    assert exponents(old)[:2] == [3, 7]
