"""Run: blender --background --factory-startup --python-exit-code 1 --python tests/test_rest_pose.py"""

import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('rig_toolbox', ROOT / '__init__.py',
                                             submodule_search_locations=[str(ROOT)])
addon = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = addon
spec.loader.exec_module(addon)
addon.register()

from rig_toolbox.utils.rest_pose import RigMatchError, match_rest_pose, snapshot_bones, matrix_error
from rig_toolbox.utils.constraint_tools import ConstraintResetError, reset_constraints
from rig_toolbox.utils.rig_utils import get_unmatched_joints


def select(*objects, active=None):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.context.selected_objects):
        obj.select_set(False)
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = active or objects[-1]
    bpy.context.view_layer.update()


def empty(name, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    return obj


def armature(name, bones):
    obj = bpy.data.objects.new(name, bpy.data.armatures.new(name + 'Data'))
    bpy.context.collection.objects.link(obj)
    select(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    for entry in bones:
        bone = obj.data.edit_bones.new(entry[0])
        bone.head, bone.tail = entry[1:3]
        bone.roll = entry[3] if len(entry) > 3 else 0.0
        bone.use_deform = True
    for entry in bones:
        if len(entry) > 4 and entry[4]:
            bone = obj.data.edit_bones[entry[0]]
            bone.parent = obj.data.edit_bones[entry[4]]
            bone.use_connect = entry[5] if len(entry) > 5 else False
    bpy.ops.object.mode_set(mode='OBJECT')
    return obj


class RestPoseTests(unittest.TestCase):
    def setUp(self):
        if bpy.context.object and bpy.context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for data in list(bpy.data.armatures):
            if not data.users:
                bpy.data.armatures.remove(data)
        for text in list(bpy.data.texts):
            if text.name.startswith('Rig Toolbox Match Report'):
                bpy.data.texts.remove(text)

    def pair(self):
        old = armature('Fitted', [('root', (1, 2, 0), (1, 4, 0), 0.4)])
        new = armature('New', [('root', (0, 0, 0), (0, 1, 0), -0.2)])
        select(old, new, active=new)
        return old, new

    def assertVector(self, actual, expected, tolerance=1e-5):
        self.assertLessEqual((Vector(actual) - Vector(expected)).length, tolerance)

    def assertGeometry(self, actual, expected):
        self.assertVector(actual.head, expected.head)
        self.assertVector(actual.tail, expected.tail)
        self.assertVector(actual.frame.to_3x3().col[2], expected.frame.to_3x3().col[2])

    def test_existing_ui_operator_runs_new_engine(self):
        old, new = self.pair()
        result = bpy.ops.wsh.match_rigs()
        self.assertEqual(result, {'FINISHED'})
        self.assertGeometry(snapshot_bones(new)['root'], snapshot_bones(old)['root'])
        self.assertEqual(bpy.context.active_object, new)
        self.assertEqual(bpy.context.mode, 'OBJECT')
        self.assertEqual(set(bpy.context.selected_objects), {old, new})
        report = json.loads(bpy.data.texts['Rig Toolbox Match Report'].as_string())
        self.assertEqual(report['matched'], 1)
        self.assertLess(report['max_position_error'], 1e-5)

    def test_world_space_transfer_and_roll(self):
        old, new = self.pair()
        old.location = (3, -2, 1)
        old.rotation_euler = (0.3, -0.2, 0.7)
        old.scale = (1.5, 1.5, 1.5)
        new.location = (-2, 3, 4)
        new.rotation_euler = (-0.1, 0.5, -0.4)
        new.scale = (0.7, 1.2, 2.0)
        bpy.context.view_layer.update()
        before = snapshot_bones(old)['root']
        match_rest_pose(bpy.context, old, new)
        self.assertGeometry(snapshot_bones(new)['root'], before)
        self.assertGeometry(snapshot_bones(old)['root'], before)
        self.assertLess(matrix_error(new.matrix_world, Matrix.Identity(4)), 1e-5)
        self.assertVector(new.location, (0, 0, 0))
        self.assertVector(new.scale, (1, 1, 1))

    def test_parent_deltas_and_child_world_preserved(self):
        old, new = self.pair()
        parent = empty('ObjectParent', (4, 0, 0))
        new.parent = parent
        new.delta_location = (2, 0, 0)
        new.delta_rotation_euler = (0, 0, 0.3)
        new.delta_scale = (2, 2, 2)
        child = empty('Child', (3, 7, 2))
        child.parent = new
        bpy.context.view_layer.update()
        child_world = child.matrix_world.copy()
        select(old, new, active=new)
        match_rest_pose(bpy.context, old, new)
        self.assertIsNone(new.parent)
        self.assertLess(matrix_error(new.matrix_world, Matrix.Identity(4)), 1e-5)
        self.assertLess(matrix_error(child.matrix_world, child_world), 1e-5)
        self.assertEqual(child.parent, new)

    def test_unmatched_offset_uses_original_ancestor_frame(self):
        old = armature('Fitted', [('root', (5, 0, 0), (7, 0, 0), 0.7)])
        new = armature('New', [('root', (0, 0, 0), (0, 1, 0), 0.2),
                               ('helper', (1, 0.5, 0), (1, 1, 0), -0.4, 'root')])
        new.scale = (2, 2, 2)
        select(old, new)
        original = snapshot_bones(new)
        fitted = snapshot_bones(old)
        delta = fitted['root'].frame @ original['root'].frame.inverted()
        expected_head = delta @ original['helper'].head
        expected_tail = delta @ original['helper'].tail
        result = match_rest_pose(bpy.context, old, new)
        actual = snapshot_bones(new)['helper']
        self.assertVector(actual.head, expected_head)
        self.assertVector(actual.tail, expected_tail)
        self.assertAlmostEqual((actual.tail - actual.head).length,
                               (original['helper'].tail - original['helper'].head).length, places=5)
        self.assertEqual(result['anchors'], {'helper': 'root'})

    def test_nearest_anchor_does_not_cross_sides(self):
        old = armature('Fitted', [('arm.L', (4, 0, 0), (4, 2, 0)),
                                  ('arm.R', (-4, 0, 0), (-4, 2, 0))])
        new = armature('New', [('arm.L', (2, 0, 0), (2, 1, 0)),
                               ('arm.R', (-2, 0, 0), (-2, 1, 0)),
                               ('helper.L', (-1.9, 0, 0), (-1.9, 0.3, 0))])
        select(old, new)
        result = match_rest_pose(bpy.context, old, new)
        self.assertEqual(result['anchors']['helper.L'], 'arm.L')

    def test_connected_joint_conflict_is_reported_not_snapped(self):
        old = armature('Fitted', [('root', (0, 0, 0), (0, 2, 0))])
        new = armature('New', [('root', (0, 0, 0), (0, 1, 0)),
                               ('helper', (0, 1, 0), (0, 1.5, 0), 0, 'root', True)])
        select(old, new)
        result = match_rest_pose(bpy.context, old, new)
        self.assertVector(new.data.bones['helper'].head_local, (0, 1, 0))
        self.assertFalse(new.data.bones['helper'].use_connect)
        self.assertEqual(new.data.bones['helper'].parent.name, 'root')
        self.assertEqual(result['disconnected'], ['helper'])

    def test_explicit_renamed_bone_mapping(self):
        old = armature('Fitted', [('old_arm', (2, 0, 0), (2, 3, 0))])
        new = armature('New', [('new_arm', (0, 0, 0), (0, 1, 0))])
        select(old, new)
        self.assertEqual(bpy.ops.wsh.match_rigs(name_map_json='{"new_arm": "old_arm"}'), {'FINISHED'})
        self.assertGeometry(snapshot_bones(new)['new_arm'], snapshot_bones(old)['old_arm'])

    def test_unmatched_inspection_preserves_visibility_mode_and_roles(self):
        old, new = self.pair()
        old.data.bones['root'].hide = True
        new.data.bones['root'].hide = True
        before = bpy.context.active_object
        result = get_unmatched_joints(True, rigs={'source': old, 'target': new})
        self.assertEqual(result, {'append': [], 'trim': []})
        self.assertEqual(bpy.context.active_object, before)
        self.assertTrue(old.data.bones['root'].hide)
        self.assertTrue(new.data.bones['root'].hide)
        self.assertEqual(bpy.context.mode, 'OBJECT')

    def test_no_matches_is_non_destructive(self):
        old = armature('Fitted', [('old', (0, 0, 0), (0, 2, 0))])
        new = armature('New', [('new', (1, 0, 0), (1, 1, 0))])
        select(old, new)
        before = snapshot_bones(new)['new']
        with self.assertRaises(RigMatchError):
            match_rest_pose(bpy.context, old, new)
        self.assertGeometry(snapshot_bones(new)['new'], before)

    def test_non_neutral_new_pose_rejected(self):
        old, new = self.pair()
        new.pose.bones['root'].location = (1, 0, 0)
        with self.assertRaisesRegex(RigMatchError, 'pose transforms'):
            match_rest_pose(bpy.context, old, new)

    def test_active_action_rejected(self):
        old, new = self.pair()
        new.animation_data_create().action = bpy.data.actions.new('ExistingAnimation')
        with self.assertRaisesRegex(RigMatchError, 'Action/NLA'):
            match_rest_pose(bpy.context, old, new)

    def test_shared_armature_data_rejected(self):
        old, new = self.pair()
        copy = new.copy()
        bpy.context.collection.objects.link(copy)
        with self.assertRaisesRegex(RigMatchError, 'single-user'):
            match_rest_pose(bpy.context, old, new)

    def test_missing_constraint_target_rolls_back_all_changes(self):
        old, new = self.pair()
        parent = empty('OriginalParent', (4, 0, 0))
        new.parent = parent
        new.location = (1, 2, 3)
        new.delta_scale = (2, 2, 2)
        constraint = new.pose.bones['root'].constraints.new('CHILD_OF')
        select(old, new)
        before = snapshot_bones(new)['root']
        world = new.matrix_world.copy()
        object_count = len(bpy.data.objects)
        with self.assertRaises(RigMatchError):
            match_rest_pose(bpy.context, old, new)
        self.assertGeometry(snapshot_bones(new)['root'], before)
        self.assertEqual(new.parent, parent)
        self.assertLess(matrix_error(new.matrix_world, world), 1e-5)
        self.assertEqual(len(bpy.data.objects), object_count)
        self.assertEqual(len(new.pose.bones['root'].constraints), 1)
        self.assertIsNone(constraint.target)

    def test_post_edit_failure_restores_edit_mode_and_selection(self):
        old, new = self.pair()
        before = snapshot_bones(new)['root']
        bpy.ops.object.mode_set(mode='EDIT')
        with patch('rig_toolbox.utils.rest_pose.reset_constraints', side_effect=RuntimeError('injected')):
            with self.assertRaisesRegex(RigMatchError, 'injected'):
                match_rest_pose(bpy.context, old, new)
        self.assertEqual(bpy.context.mode, 'EDIT_ARMATURE')
        self.assertEqual(bpy.context.active_object, new)
        bpy.ops.object.mode_set(mode='OBJECT')
        self.assertGeometry(snapshot_bones(new)['root'], before)

    def test_child_of_and_stretch_to_recalibrated(self):
        old = armature('Fitted', [('root', (0, 0, 0), (0, 1, 0))])
        new = armature('New', [('root', (0, 0, 0), (0, 2, 0))])
        parent = empty('ConstraintParent', (5, 2, 0))
        endpoint = empty('StretchTarget', (0, 3, 0))
        child = new.pose.bones['root'].constraints.new('CHILD_OF')
        child.target = parent
        child.inverse_matrix = Matrix.Identity(4)
        stretch = new.pose.bones['root'].constraints.new('STRETCH_TO')
        stretch.target = endpoint
        stretch.rest_length = 9.0
        select(old, new)
        result = match_rest_pose(bpy.context, old, new)
        self.assertEqual(result['constraints'], {'child_of': 1, 'stretch_to': 1})
        self.assertAlmostEqual(stretch.rest_length, 3.0, places=5)
        self.assertFalse(child.set_inverse_pending)
        self.assertLess(matrix_error(child.inverse_matrix, parent.matrix_world.inverted()), 1e-5)

    def test_muted_zero_influence_and_drivers_are_restored(self):
        old, new = self.pair()
        endpoint = empty('Endpoint', (1, 5, 0))
        parent = empty('ConstraintParent', (8, 0, 0))
        child = new.pose.bones['root'].constraints.new('CHILD_OF')
        child.target = parent
        child.mute = True
        child.influence = 0.0
        stretch = new.pose.bones['root'].constraints.new('STRETCH_TO')
        stretch.target = endpoint
        stretch.mute = True
        driver = stretch.driver_add('influence')
        driver.driver.expression = '0.3'
        stretch.rest_length = 9
        select(old, new)
        match_rest_pose(bpy.context, old, new)
        self.assertTrue(child.mute)
        self.assertEqual(child.influence, 0.0)
        self.assertTrue(stretch.mute)
        self.assertFalse(driver.mute)
        self.assertAlmostEqual(stretch.influence, 0.3, places=5)
        self.assertAlmostEqual(stretch.rest_length, 3.0, places=5)
        self.assertFalse(child.set_inverse_pending)

    def test_multiple_child_of_inverses_cancel_neutral_offsets(self):
        old, new = self.pair()
        for location in [(5, 0, 0), (0, 7, 0)]:
            constraint = new.pose.bones['root'].constraints.new('CHILD_OF')
            constraint.target = empty('Parent', location)
            constraint.inverse_matrix = Matrix.Identity(4)
        select(old, new)
        result = match_rest_pose(bpy.context, old, new)
        self.assertEqual(result['constraints']['child_of'], 2)
        self.assertLess(matrix_error(new.pose.bones['root'].matrix,
                                    new.data.bones['root'].matrix_local), 1e-5)

    def test_armature_object_child_of_is_reset_and_identity(self):
        old, new = self.pair()
        constraint = new.constraints.new('CHILD_OF')
        constraint.target = empty('ObjectConstraintParent', (5, 0, 0))
        select(old, new)
        result = match_rest_pose(bpy.context, old, new)
        self.assertEqual(result['constraints']['child_of'], 1)
        self.assertLess(matrix_error(new.matrix_world, Matrix.Identity(4)), 1e-5)

    def test_object_constraint_that_prevents_identity_rolls_back(self):
        old, new = self.pair()
        constraint = new.constraints.new('COPY_LOCATION')
        constraint.target = empty('CopyTarget', (5, 0, 0))
        select(old, new)
        before = snapshot_bones(new)['root']
        with self.assertRaisesRegex(RigMatchError, 'Object constraints'):
            match_rest_pose(bpy.context, old, new)
        self.assertGeometry(snapshot_bones(new)['root'], before)
        self.assertFalse(constraint.mute)

    def test_reset_operator_preserves_pose_mode_and_active_bone(self):
        old, new = self.pair()
        constraint = new.pose.bones['root'].constraints.new('STRETCH_TO')
        constraint.target = empty('Endpoint', (0, 4, 0))
        select(old, new)
        bpy.ops.object.mode_set(mode='POSE')
        new.data.bones.active = new.data.bones['root']
        self.assertEqual(bpy.ops.wsh.reset_constraints(), {'FINISHED'})
        self.assertEqual(bpy.context.mode, 'POSE')
        self.assertEqual(new.data.bones.active.name, 'root')
        self.assertEqual(bpy.context.active_object, new)

    def test_child_of_target_changed_by_stretch_settles_to_final_inverse(self):
        bones = [('root', (0, 0, 0), (0, 1, 0)),
                 ('tip', (0, 1, 0), (0, 2, 0), 0, 'root', True),
                 ('control', (2, 0, 0), (2, 1, 0))]
        old = armature('Fitted', bones)
        new = armature('New', bones)
        stretch = new.pose.bones['root'].constraints.new('STRETCH_TO')
        stretch.target = empty('Endpoint', (0, 4, 0))
        stretch.rest_length = 8
        child = new.pose.bones['control'].constraints.new('CHILD_OF')
        child.target, child.subtarget = new, 'tip'
        select(old, new)
        match_rest_pose(bpy.context, old, new)
        self.assertAlmostEqual(stretch.rest_length, 4.0, places=5)
        self.assertLess(matrix_error(new.pose.bones['control'].matrix,
                                    new.data.bones['control'].matrix_local), 1e-5)

    def test_bone_parented_constraint_target_keeps_original_world(self):
        old = armature('Fitted', [('root', (0, 0, 0), (0, 3, 0)),
                                  ('control', (3, 0, 0), (3, 1, 0))])
        new = armature('New', [('root', (0, 0, 0), (0, 1, 0)),
                               ('control', (3, 0, 0), (3, 1, 0))])
        child_target = empty('BoneParentedTarget', (0, 1, 0))
        child_target.parent, child_target.parent_type, child_target.parent_bone = new, 'BONE', 'root'
        child = new.pose.bones['control'].constraints.new('CHILD_OF')
        child.target = child_target
        stretch = new.pose.bones['control'].constraints.new('STRETCH_TO')
        stretch.target = child_target
        select(old, new)
        world = child_target.matrix_world.copy()
        match_rest_pose(bpy.context, old, new)
        self.assertLess(matrix_error(child_target.matrix_world, world), 1e-5)
        self.assertLess(matrix_error(child.inverse_matrix, world.inverted()), 1e-5)
        self.assertEqual(child_target.parent, new)
        self.assertEqual(child_target.parent_bone, 'root')
        self.assertAlmostEqual(stretch.rest_length, (world.translation - Vector((3, 0, 0))).length, places=5)

    def test_constrained_child_and_signed_channels_are_restored_on_failure(self):
        old, new = self.pair()
        new.location = (3, 0, 0)
        new.rotation_euler = (0, 0, 7.0)
        new.scale = (-2, -2, 1)
        child = empty('ConstrainedChild', (1, 2, 3))
        child.parent = new
        constraint = child.constraints.new('COPY_LOCATION')
        constraint.target = empty('FixedChildTarget', (5, 0, 0))
        select(old, new)
        child_basis = child.matrix_basis.copy()
        child_world = child.matrix_world.copy()
        target_rotation = new.rotation_euler.copy()
        target_scale = new.scale.copy()
        with patch('rig_toolbox.utils.rest_pose.reset_constraints', side_effect=RuntimeError('injected')):
            with self.assertRaises(RigMatchError):
                match_rest_pose(bpy.context, old, new)
        self.assertLess(matrix_error(child.matrix_basis, child_basis), 1e-5)
        self.assertLess(matrix_error(child.matrix_world, child_world), 1e-5)
        self.assertVector(new.rotation_euler, target_rotation)
        self.assertVector(new.scale, target_scale)

    def test_driven_stretch_reference_is_rejected_not_counted(self):
        old, new = self.pair()
        constraint = new.pose.bones['root'].constraints.new('STRETCH_TO')
        constraint.target = empty('Endpoint', (0, 4, 0))
        driver = constraint.driver_add('rest_length')
        driver.driver.expression = '9.0'
        select(old, new)
        before = snapshot_bones(new)['root']
        with self.assertRaisesRegex(RigMatchError, 'calibration parameters'):
            match_rest_pose(bpy.context, old, new)
        self.assertGeometry(snapshot_bones(new)['root'], before)
        self.assertFalse(driver.mute)
        self.assertAlmostEqual(constraint.rest_length, 9.0, places=5)

    def test_keyframed_stretch_reference_rejected_by_standalone_reset(self):
        old, new = self.pair()
        constraint = new.pose.bones['root'].constraints.new('STRETCH_TO')
        constraint.target = empty('Endpoint', (0, 4, 0))
        constraint.rest_length = 7.0
        constraint.keyframe_insert('rest_length', frame=1)
        select(old, new)
        with self.assertRaisesRegex(ConstraintResetError, 'calibration parameters'):
            reset_constraints(bpy.context, new)
        self.assertAlmostEqual(constraint.rest_length, 7.0, places=5)

    def test_singular_child_of_target_is_rejected(self):
        old, new = self.pair()
        constraint = new.pose.bones['root'].constraints.new('CHILD_OF')
        constraint.target = empty('SingularTarget', (4, 0, 0))
        constraint.target.scale = (0, 1, 1)
        select(old, new)
        before = snapshot_bones(new)['root']
        with self.assertRaisesRegex(RigMatchError, 'Singular Child Of'):
            match_rest_pose(bpy.context, old, new)
        self.assertGeometry(snapshot_bones(new)['root'], before)

    def test_disabled_child_of_scale_axis_allows_singular_unused_axis(self):
        old, new = self.pair()
        constraint = new.pose.bones['root'].constraints.new('CHILD_OF')
        constraint.target = empty('PartiallySingularTarget', (4, 0, 0))
        constraint.target.scale = (0, 1, 1)
        constraint.use_scale_x = False
        select(old, new)
        result = match_rest_pose(bpy.context, old, new)
        self.assertEqual(result['constraints']['child_of'], 1)

    def test_fitted_rig_descendant_of_new_is_rejected(self):
        old, new = self.pair()
        old.parent = new
        select(old, new)
        with self.assertRaisesRegex(RigMatchError, 'descendant'):
            match_rest_pose(bpy.context, old, new)

    def test_standalone_armature_object_stretch_is_reset(self):
        old, new = self.pair()
        constraint = new.constraints.new('STRETCH_TO')
        constraint.target = empty('ObjectEndpoint', (0, 4, 0))
        constraint.rest_length = 9
        select(old, new)
        counts = reset_constraints(bpy.context, new)
        self.assertEqual(counts['stretch_to'], 1)
        self.assertAlmostEqual(constraint.rest_length, 4.0, places=5)

    def test_weighted_mesh_matches_rest_and_representative_poses(self):
        bones = [('root', (0, 0, 0), (0, 2, 0), 0.3),
                 ('tip', (0, 2, 0), (0, 3, 0), -0.2, 'root', True)]
        old = armature('Fitted', bones)
        new = armature('New', [('root', (0, 0, 0), (0, 1, 0)),
                               ('tip', (0, 1, 0), (0, 2, 0), 0, 'root', True)])
        mesh = bpy.data.meshes.new('CharacterData')
        mesh.from_pydata([(0.3, 0.5, 0), (-0.2, 1.5, 0.1), (0.4, 2.6, -0.1)], [], [])
        obj = bpy.data.objects.new('Character', mesh)
        bpy.context.collection.objects.link(obj)
        group = obj.vertex_groups.new(name='root')
        group.add([0, 1], 1.0, 'REPLACE')
        group = obj.vertex_groups.new(name='tip')
        group.add([2], 1.0, 'REPLACE')
        modifier = obj.modifiers.new('Armature', 'ARMATURE')
        modifier.object = old
        select(old, new)
        match_rest_pose(bpy.context, old, new)
        self.assertEqual(modifier.object, old)  # Match never cuts over automatically.
        for angle in [0.0, 0.5, -0.8]:
            for rig in (old, new):
                rig.pose.bones['root'].rotation_mode = 'XYZ'
                rig.pose.bones['root'].rotation_euler = (0.2 * angle, 0, angle)
                rig.pose.bones['tip'].rotation_mode = 'XYZ'
                rig.pose.bones['tip'].rotation_euler = (angle, 0.3 * angle, 0)
            bpy.context.view_layer.update()
            def vertices(rig):
                modifier.object = rig
                bpy.context.view_layer.update()
                evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
                return [vertex.co.copy() for vertex in evaluated.data.vertices]
            old_vertices = vertices(old)
            new_vertices = vertices(new)
            for actual, expected in zip(new_vertices, old_vertices):
                self.assertVector(actual, expected)
            modifier.object = old


if __name__ == '__main__':
    print('Testing Blender', bpy.app.version_string)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RestPoseTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    addon.unregister()
    if not result.wasSuccessful():
        raise RuntimeError('Blender rig-matching regression tests failed')
