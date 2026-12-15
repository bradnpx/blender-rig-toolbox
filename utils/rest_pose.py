"""Rest-pose fitting in world space without rebuilding the replacement rig."""

from dataclasses import dataclass
import math
import re

import bpy
from mathutils import Matrix, Vector

from .constraint_tools import (
    capture_constraint_state, reset_constraints, restore_constraint_state,
)


class RigMatchError(RuntimeError):
    """The requested fit cannot be completed without a partial/ambiguous result."""


@dataclass
class RestBone:
    head: Vector
    tail: Vector
    frame: Matrix
    parent: str | None
    connected: bool


def matrix_error(a, b):
    if not all(math.isfinite(v) for matrix in (a, b) for row in matrix for v in row):
        return math.inf
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4))


def _frame(head, tail, z_axis):
    if not all(math.isfinite(v) for vector in (head, tail, z_axis) for v in vector):
        raise RigMatchError('Non-finite bone coordinates or roll axes')
    y_axis = tail - head
    if not math.isfinite(y_axis.length) or y_axis.length < 1e-8:
        raise RigMatchError('Cannot fit a zero-length bone')
    y_axis.normalize()
    z_axis = z_axis - y_axis * z_axis.dot(y_axis)
    if z_axis.length < 1e-8:
        raise RigMatchError('Cannot determine bone roll from a degenerate transform')
    z_axis.normalize()
    x_axis = y_axis.cross(z_axis).normalized()
    frame = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    frame.translation = head
    return frame


def snapshot_bones(armature, world=None):
    world = world if world is not None else armature.matrix_world
    linear = world.to_3x3()
    result = {}
    for bone in armature.data.bones:
        head = world @ bone.head_local
        tail = world @ bone.tail_local
        z_axis = linear @ bone.matrix_local.to_3x3().col[2]
        result[bone.name] = RestBone(
            head, tail, _frame(head, tail, z_axis),
            bone.parent.name if bone.parent else None, bone.use_connect,
        )
    return result


def _check_world(matrix, name):
    if not all(math.isfinite(v) for row in matrix for v in row):
        raise RigMatchError(f'{name}: non-finite object transform')
    linear = matrix.to_3x3()
    if linear.determinant() <= 1e-12:
        raise RigMatchError(f'{name}: mirrored or singular object transform is unsupported')
    axes = [linear.col[i].normalized() for i in range(3)]
    if any(abs(axes[i].dot(axes[j])) > 1e-5 for i in range(3) for j in range(i)):
        raise RigMatchError(f'{name}: sheared object transform must be resolved before matching')


def _side(name):
    match = re.search(r'(?:[._-])(L|R|LEFT|RIGHT)(?:[._-]\d+)?$', name.upper())
    if match:
        return 'L' if match.group(1) in {'L', 'LEFT'} else 'R'
    return None


def _segment_distance(point, bone):
    segment = bone.tail - bone.head
    t = max(0.0, min(1.0, (point - bone.head).dot(segment) / segment.length_squared))
    return (point - (bone.head + segment * t)).length_squared


def choose_anchor(name, original, matched):
    """Prefer a matched ancestor, then a same-side nearest matched segment."""
    parent = original[name].parent
    while parent:
        if parent in matched:
            return parent
        parent = original[parent].parent
    side = _side(name)
    candidates = [candidate for candidate in matched
                  if not side or _side(candidate) in {None, side}]
    if not candidates:
        raise RigMatchError(f'{name}: no suitable matched anchor on this side of the rig')
    center = (original[name].head + original[name].tail) * 0.5
    return min(candidates, key=lambda candidate: (
        _segment_distance(center, original[candidate]), candidate,
    ))


def _write_geometry(context, armature, geometry, tolerance):
    context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode='EDIT')
    bones = armature.data.edit_bones
    # Temporarily disconnect everything so assignment order cannot pull child heads.
    for bone in bones:
        bone.use_connect = False
    for name, rest in geometry.items():
        bone = bones[name]
        bone.head = rest.head
        bone.tail = rest.tail
        bone.align_roll(rest.frame.to_3x3().col[2])
    disconnected = []
    for name, rest in geometry.items():
        if not rest.connected or not rest.parent:
            continue
        bone = bones[name]
        if (rest.head - geometry[rest.parent].tail).length <= tolerance:
            bone.use_connect = True
        else:
            disconnected.append(name)
    bpy.ops.object.mode_set(mode='OBJECT')
    context.view_layer.update()
    return disconnected


def _preflight(context, source, target, name_map):
    if source == target or source.type != 'ARMATURE' or target.type != 'ARMATURE':
        raise RigMatchError('Select two different armatures; make the new rig active')
    if source in target.children_recursive:
        raise RigMatchError('The fitted rig must not be an object descendant of the new rig')
    if target.library or target.data.library or target.override_library:
        raise RigMatchError('The new rig must be a local editable armature, not a linked/override rig')
    if target.data.users != 1 or source.data == target.data:
        raise RigMatchError('Make the new armature data single-user before matching')
    if target.hide_get() or target.hide_viewport:
        raise RigMatchError('The new rig must be visible in the current view layer')
    animation = target.animation_data
    if animation:
        if animation.action or any(not track.mute and track.strips for track in animation.nla_tracks):
            raise RigMatchError('Remove/stash the new rig\'s active Action/NLA before rest-pose fitting')
        object_channels = ('location', 'rotation_', 'scale', 'delta_')
        if any(not driver.mute and driver.data_path.startswith(object_channels)
               for driver in animation.drivers):
            raise RigMatchError('Disable drivers on the new rig\'s object transform before matching')
    identity = Matrix.Identity(4)
    if any(matrix_error(bone.matrix_basis, identity) > 1e-5 for bone in target.pose.bones):
        raise RigMatchError('Clear the new rig\'s pose transforms before matching (Alt-G, Alt-R, Alt-S)')
    for new_name, old_name in name_map.items():
        if new_name not in target.data.bones or old_name not in source.data.bones:
            raise RigMatchError(f'Invalid bone mapping: {new_name!r} -> {old_name!r}')
    _check_world(source.matrix_world, source.name)
    _check_world(target.matrix_world, target.name)


def _object_state(target):
    fields = ('parent', 'parent_type', 'parent_bone', 'rotation_mode', 'matrix_parent_inverse',
              'location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale',
              'delta_location', 'delta_rotation_euler',
              'delta_rotation_quaternion', 'delta_scale')
    references = {'parent', 'parent_type', 'parent_bone', 'rotation_mode'}
    return {name: (getattr(target, name) if name in references else
                   getattr(target, name).copy() if hasattr(getattr(target, name), 'copy') else
                   tuple(getattr(target, name))) for name in fields}


def _restore_object(target, state):
    # Restore raw channels, never decompose an evaluated world matrix (constraints may affect it).
    for name, value in state.items():
        setattr(target, name, value)


def _preserve_children(context, children, tolerance, changed):
    context.view_layer.update()
    for child, _, world in children:
        if matrix_error(child.matrix_world, world) <= tolerance:
            continue
        animation = child.animation_data
        channels = ('location', 'rotation_', 'scale', 'delta_')
        animated = animation and (animation.action or
                   any(not track.mute and track.strips for track in animation.nla_tracks) or
                   any(not driver.mute and driver.data_path.startswith(channels)
                       for driver in animation.drivers))
        if child.library or child.override_library or animated or any(not c.mute for c in child.constraints):
            raise RigMatchError(f'{child.name}: cannot compensate a moved constrained/animated/linked child safely')
        changed.add(child.as_pointer())
        child.matrix_world = world
        context.view_layer.update()
        if matrix_error(child.matrix_world, world) > tolerance:
            raise RigMatchError(f'{child.name}: child world transform could not be preserved')


def _normalize_object(target):
    target.parent = None
    target.parent_type = 'OBJECT'
    target.parent_bone = ''
    target.matrix_parent_inverse = Matrix.Identity(4)
    target.delta_location = (0, 0, 0)
    target.delta_rotation_euler = (0, 0, 0)
    target.delta_rotation_quaternion = (1, 0, 0, 0)
    target.delta_scale = (1, 1, 1)
    target.matrix_basis = Matrix.Identity(4)
    target.matrix_world = Matrix.Identity(4)


def _deformation_warnings(context, source, target, mapping, tolerance):
    warnings = []
    depsgraph = context.evaluated_depsgraph_get()
    source_eval = source.evaluated_get(depsgraph)
    target_eval = target.evaluated_get(depsgraph)
    error = 0.0
    for new_name, old_name in mapping.items():
        old = source.data.bones[old_name]
        new = target.data.bones[new_name]
        if old.use_deform != new.use_deform:
            warnings.append(f'{new_name}: deform flag differs; check existing weight groups')
        if not old.use_deform or not new.use_deform:
            continue
        old_matrix = (source_eval.matrix_world @ source_eval.pose.bones[old_name].matrix
                      @ old.matrix_local.inverted() @ source_eval.matrix_world.inverted())
        new_matrix = (target_eval.matrix_world @ target_eval.pose.bones[new_name].matrix
                      @ new.matrix_local.inverted() @ target_eval.matrix_world.inverted())
        error = max(error, matrix_error(old_matrix, new_matrix))
        old_parent = old.parent.name if old.parent else None
        new_parent = new.parent.name if new.parent else None
        if old_parent != mapping.get(new_parent, new_parent):
            warnings.append(f'{new_name}: deform-bone parent differs; test posed deformation')
        if old.bbone_segments > 1 or new.bbone_segments > 1:
            warnings.append(f'{new_name}: B-Bone shape/settings are not transferred; review deformation')
    if not math.isfinite(error):
        raise RigMatchError('Non-finite evaluated deformation matrices')
    if error > tolerance:
        warnings.append('Current evaluated deform matrices differ; matching does not retarget animation '
                        'or replace the new rig\'s deformation logic')
    source_names = set(source.data.bones.keys())
    target_names = set(target.data.bones.keys())
    for obj in context.scene.objects:
        if obj.type != 'MESH' or not any(mod.type == 'ARMATURE' and mod.object == source
                                        for mod in obj.modifiers):
            continue
        missing = sorted(group.name for group in obj.vertex_groups
                         if group.name in source_names and group.name not in target_names
                         and source.data.bones[group.name].use_deform)
        if missing:
            warnings.append(f'{obj.name}: vertex groups missing on new rig: {", ".join(missing)}')
        if any(mod.type == 'ARMATURE' and mod.object == source and mod.use_bone_envelopes
               for mod in obj.modifiers):
            warnings.append(f'{obj.name}: envelope settings are not transferred; review deformation')
    return error, warnings


def match_rest_pose(context, source, target, name_map=None, tolerance=1e-5):
    """Fit the active replacement rig; on failure restore geometry, transforms and constraints.

    name_map maps NEW bone names to FITTED/OLD names. Unmatched bone offsets are rigid,
    measured in the original new rig's world space; anchor length changes do not scale them.
    The mesh is never rebound, reweighted, or switched to the replacement here.
    """
    name_map = dict(name_map or {})
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise RigMatchError('Tolerance must be a finite positive number')
    initial_active = context.view_layer.objects.active
    initial_mode = context.object.mode if context.object else 'OBJECT'
    initial_selected = list(context.selected_objects)
    if initial_mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    succeeded = False
    modified = False
    try:
        context.view_layer.update()
        _preflight(context, source, target, name_map)
        local_original = snapshot_bones(target, Matrix.Identity(4))
        original = snapshot_bones(target)
        fitted = snapshot_bones(source)
        mapping = {name: name_map.get(name, name) for name in original
                   if name_map.get(name, name) in fitted}
        if not mapping:
            raise RigMatchError('No matching bones; provide at least one exact name or explicit mapping')
        if len(set(mapping.values())) != len(mapping):
            raise RigMatchError('Bone mapping must be one-to-one; multiple new bones map to one old bone')
        desired = {}
        for name, old_name in mapping.items():
            old = fitted[old_name]
            desired[name] = RestBone(old.head.copy(), old.tail.copy(), old.frame.copy(),
                                     original[name].parent, original[name].connected)
        anchors = {}
        for name in original:
            if name in mapping:
                continue
            anchor = choose_anchor(name, original, mapping)
            anchors[name] = anchor
            delta = desired[anchor].frame @ original[anchor].frame.inverted()
            rest = original[name]
            desired[name] = RestBone(delta @ rest.head, delta @ rest.tail,
                                     delta @ rest.frame, rest.parent, rest.connected)

        object_state = _object_state(target)
        constraints_state = capture_constraint_state(target)
        original_pose_position = target.data.pose_position
        children = [(child, _object_state(child), child.matrix_world.copy()) for child in target.children]
        changed_children = set()
        object_mutes = [(c, c.mute) for c in target.constraints]
        warnings = []
        if target.parent:
            warnings.append('New rig detached from its object parent to ensure identity world transforms')
        for label, obj in [('Fitted rig', source), ('New rig', target)]:
            scales = [obj.matrix_world.to_3x3().col[i].length for i in range(3)]
            if max(scales) - min(scales) > tolerance:
                warnings.append(f'{label} has nonuniform object scale; test posed deformation')

        for obj in list(context.selected_objects):
            obj.select_set(False)
        target.select_set(True)
        context.view_layer.objects.active = target
        modified = True
        for constraint, _ in object_mutes:
            constraint.mute = True
        _normalize_object(target)
        target.data.pose_position = 'POSE'
        disconnected = _write_geometry(context, target, desired, tolerance)
        if disconnected:
            warnings.append('Disconnected conflicting edit joints to preserve exact coordinates: '
                            + ', '.join(disconnected))
        for constraint, mute in object_mutes:
            constraint.mute = mute
        stabilize = lambda: _preserve_children(context, children, tolerance, changed_children)
        stabilize()
        counts = reset_constraints(context, target, stabilize=stabilize)
        stabilize()
        context.view_layer.update()
        if matrix_error(target.matrix_basis, Matrix.Identity(4)) > tolerance:
            raise RigMatchError('New rig object channels could not be normalized')
        evaluated_world = target.evaluated_get(context.evaluated_depsgraph_get()).matrix_world
        if matrix_error(evaluated_world, Matrix.Identity(4)) > tolerance:
            raise RigMatchError('Object constraints move the normalized new rig; resolve them before matching')
        actual = snapshot_bones(target)
        point_error = max(max((actual[name].head - rest.head).length,
                              (actual[name].tail - rest.tail).length)
                          for name, rest in desired.items())
        roll_error = max((actual[name].frame.to_3x3().col[2]
                          - rest.frame.to_3x3().col[2]).length for name, rest in desired.items())
        if not all(math.isfinite(v) for v in (point_error, roll_error)) or point_error > tolerance or roll_error > tolerance:
            raise RigMatchError(f'Rest-pose validation failed: position={point_error:g}, axes={roll_error:g}')
        deform_error, deform_warnings = _deformation_warnings(context, source, target, mapping, tolerance)
        warnings.extend(deform_warnings)
        result = {
            'source': source.name, 'target': target.name,
            'matched': len(mapping), 'approximated': len(anchors),
            'mapping': mapping, 'anchors': anchors,
            'old_only': sorted(set(fitted) - set(mapping.values())),
            'disconnected': disconnected, 'constraints': counts,
            'max_position_error': point_error, 'max_axis_error': roll_error,
            'current_deform_matrix_error': deform_error, 'warnings': warnings,
        }
        succeeded = True
        return result
    except Exception as exc:
        if modified:
            if target.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            restore_constraint_state(constraints_state)
            _restore_object(target, object_state)
            _write_geometry(context, target, local_original, tolerance)
            target.data.pose_position = original_pose_position
            context.view_layer.update()
            for child, child_state, _ in children:
                if child.as_pointer() in changed_children:
                    _restore_object(child, child_state)
            context.view_layer.update()
        if isinstance(exc, RigMatchError):
            raise
        raise RigMatchError(str(exc)) from exc
    finally:
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for obj in list(context.selected_objects):
            obj.select_set(False)
        if succeeded:
            source.select_set(True)
            target.select_set(True)
            context.view_layer.objects.active = target
        else:
            for obj in initial_selected:
                obj.select_set(True)
            context.view_layer.objects.active = initial_active
            if initial_active and initial_mode != 'OBJECT':
                bpy.ops.object.mode_set(mode=initial_mode)
