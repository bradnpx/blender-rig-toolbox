"""Constraint recalibration shared by Match Rigs and Reset Constraints."""

import math

import bpy


class ConstraintResetError(RuntimeError):
    """A constraint could not be calibrated; no partial reset is retained."""


def constraint_owners(armature):
    yield None, armature.constraints
    for bone in armature.pose.bones:
        yield bone.name, bone.constraints


def capture_constraint_state(armature):
    states = []
    for _, constraints in constraint_owners(armature):
        for constraint in constraints:
            state = {'constraint': constraint, 'mute': constraint.mute,
                     'influence': constraint.influence}
            if constraint.type == 'STRETCH_TO':
                state['rest_length'] = constraint.rest_length
            elif constraint.type == 'CHILD_OF':
                state['inverse_matrix'] = constraint.inverse_matrix.copy()
                state['set_inverse_pending'] = constraint.set_inverse_pending
            states.append(state)
    return states


def restore_constraint_state(states):
    for state in states:
        for key, value in state.items():
            if key != 'constraint':
                setattr(state['constraint'], key, value)


def _update(context, armature, stabilize=None):
    armature.update_tag(refresh={'OBJECT', 'DATA', 'TIME'})
    context.view_layer.update()
    if stabilize:
        stabilize()


def _action_paths(action):
    if not action:
        return set()
    paths = {curve.data_path for curve in getattr(action, 'fcurves', ())}
    for layer in getattr(action, 'layers', ()):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', ()):
                paths.update(curve.data_path for curve in bag.fcurves)
    return paths


def _preflight(armature, entries):
    if armature.library or armature.override_library or armature.data.library:
        raise ConstraintResetError('Constraint calibration requires a local editable armature')
    protected = set()
    for name, constraint in entries:
        if constraint.target is None or (
            constraint.subtarget and constraint.target.type == 'ARMATURE'
            and constraint.subtarget not in constraint.target.data.bones
        ):
            raise ConstraintResetError(f'{name or armature.name}: {constraint.name} has a missing target/bone')
        fields = ['mute', 'influence']
        fields += ['rest_length'] if constraint.type == 'STRETCH_TO' else ['inverse_matrix', 'set_inverse_pending']
        protected.update(constraint.path_from_id(field) for field in fields)
    animation = armature.animation_data
    if not animation:
        return
    influence_paths = {constraint.path_from_id('influence') for _, constraint in entries}
    paths = {driver.data_path for driver in animation.drivers
             if not driver.mute and driver.data_path not in influence_paths}
    paths.update(_action_paths(animation.action))
    for track in animation.nla_tracks:
        if not track.mute:
            for strip in track.strips:
                if not strip.mute:
                    paths.update(_action_paths(strip.action))
    conflict = sorted(protected & paths)
    if conflict:
        raise ConstraintResetError('Driven/keyframed calibration parameters must be disabled first: '
                                   + ', '.join(conflict))


def _check_child_target(context, constraint):
    target = constraint.target.evaluated_get(context.evaluated_depsgraph_get())
    matrix = target.matrix_world.copy()
    if constraint.subtarget and target.type == 'ARMATURE':
        matrix @= target.pose.bones[constraint.subtarget].matrix
    if not all(math.isfinite(v) for row in matrix for v in row):
        raise ConstraintResetError(f'Non-finite Child Of target: {constraint.name}')
    enabled_scale = [getattr(constraint, 'use_scale_' + axis) for axis in 'xyz']
    scales = matrix.to_scale()
    if any(enabled and abs(scales[i]) < 1e-8 for i, enabled in enumerate(enabled_scale)):
        raise ConstraintResetError(f'Singular Child Of target scale: {constraint.name}')
    if all(enabled_scale) and abs(matrix.determinant()) < 1e-12:
        raise ConstraintResetError(f'Singular Child Of target matrix: {constraint.name}')


def _parameters(entries):
    values = []
    for _, constraint in entries:
        if constraint.type == 'CHILD_OF':
            values.extend(v for row in constraint.inverse_matrix for v in row)
        else:
            values.append(constraint.rest_length)
    return values


def reset_constraints(context, armature, stabilize=None):
    """Run native reset buttons until inverse/length parameters stabilize (at most 8 passes).

    The caller establishes the intended pose. ``stabilize`` optionally maintains parented
    target objects' world transforms after dependency-graph changes. Original influences,
    mutes, influence-driver states, selection, active bone and mode are restored.
    Animated calibration parameters are rejected, not overwritten or silently ignored.
    """
    entries = [(name, constraint) for name, constraints in constraint_owners(armature)
               for constraint in constraints if constraint.type in {'CHILD_OF', 'STRETCH_TO'}]
    _preflight(armature, entries)
    if not entries:
        return {'child_of': 0, 'stretch_to': 0}
    original_mode = context.object.mode if context.object else 'OBJECT'
    original_active = context.view_layer.objects.active
    selected = list(context.selected_objects)
    active_bone = armature.data.bones.active
    active_name = active_bone.name if active_bone else None
    pose_position = armature.data.pose_position
    states = capture_constraint_state(armature)
    state_by_constraint = {state['constraint'].as_pointer(): state for state in states}
    animation = armature.animation_data
    paths = {constraint.path_from_id('influence') for _, constraint in entries}
    driver_states = [(driver, driver.mute) for driver in animation.drivers
                     if driver.data_path in paths] if animation else []
    succeeded = False
    try:
        if original_mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for obj in selected:
            obj.select_set(False)
        armature.select_set(True)
        context.view_layer.objects.active = armature
        armature.data.pose_position = 'POSE'
        child_of = [(name, c) for name, c in entries if c.type == 'CHILD_OF']
        for iteration in range(8):
            previous = _parameters(entries)
            for driver, _ in driver_states:
                driver.mute = True
            # Old inverses cannot contaminate the baseline used for another inverse.
            for _, constraint in child_of:
                constraint.mute = True
            _update(context, armature, stabilize)
            for name, constraint in child_of:
                mode = 'POSE' if name else 'OBJECT'
                if armature.mode != mode:
                    bpy.ops.object.mode_set(mode=mode)
                if name:
                    armature.data.bones.active = armature.data.bones[name]
                constraint.mute = False
                constraint.influence = 1.0
                _update(context, armature, stabilize)
                _check_child_target(context, constraint)
                with context.temp_override(object=armature, active_object=armature, constraint=constraint):
                    result = bpy.ops.constraint.childof_set_inverse(
                        constraint=constraint.name, owner='BONE' if name else 'OBJECT')
                _update(context, armature, stabilize)
                inverse = constraint.inverse_matrix
                if 'FINISHED' not in result or constraint.set_inverse_pending:
                    raise ConstraintResetError(f'Set Inverse failed: {name or armature.name}/{constraint.name}')
                if not all(math.isfinite(v) for row in inverse for v in row) or abs(inverse.determinant()) < 1e-12:
                    raise ConstraintResetError(f'Unusable Child Of inverse: {constraint.name}')
                constraint.mute = True
            for state in states:
                state['constraint'].mute = state['mute']
                state['constraint'].influence = state['influence']
            for driver, mute in driver_states:
                driver.mute = mute
            _update(context, armature, stabilize)
            for name, constraint in entries:
                if constraint.type != 'STRETCH_TO':
                    continue
                mode = 'POSE' if name else 'OBJECT'
                if armature.mode != mode:
                    bpy.ops.object.mode_set(mode=mode)
                if name:
                    armature.data.bones.active = armature.data.bones[name]
                for driver, _ in driver_states:
                    if driver.data_path == constraint.path_from_id('influence'):
                        driver.mute = True
                constraint.mute = False
                constraint.influence = 1.0
                _update(context, armature, stabilize)
                with context.temp_override(object=armature, active_object=armature, constraint=constraint):
                    result = bpy.ops.constraint.stretchto_reset(
                        constraint=constraint.name, owner='BONE' if name else 'OBJECT')
                _update(context, armature, stabilize)
                if ('FINISHED' not in result or not math.isfinite(constraint.rest_length)
                        or constraint.rest_length <= 0):
                    raise ConstraintResetError(f'Reset Original Length failed: {name or armature.name}/{constraint.name}')
                state = state_by_constraint[constraint.as_pointer()]
                constraint.mute, constraint.influence = state['mute'], state['influence']
                for driver, mute in driver_states:
                    driver.mute = mute
                _update(context, armature, stabilize)
            current = _parameters(entries)
            if not all(math.isfinite(v) for v in current):
                raise ConstraintResetError('Non-finite calibration parameters')
            change = max(abs(a - b) / (1.0 + abs(b)) for a, b in zip(current, previous))
            if iteration > 0 and change <= 1e-6:
                succeeded = True
                break
        if not succeeded:
            raise ConstraintResetError('Constraint calibration did not converge in 8 passes; resolve interacting/cyclic constraints')
    except Exception as exc:
        if isinstance(exc, ConstraintResetError):
            raise
        raise ConstraintResetError(str(exc)) from exc
    finally:
        if not succeeded:
            restore_constraint_state(states)
        else:
            for state in states:
                state['constraint'].mute = state['mute']
                state['constraint'].influence = state['influence']
        for driver, mute in driver_states:
            driver.mute = mute
        armature.data.pose_position = pose_position
        if armature.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        armature.data.bones.active = armature.data.bones.get(active_name) if active_name else None
        for obj in list(context.selected_objects):
            obj.select_set(False)
        for obj in selected:
            obj.select_set(True)
        context.view_layer.objects.active = original_active
        if original_active and original_mode != 'OBJECT':
            bpy.ops.object.mode_set(mode=original_mode)
        _update(context, armature, stabilize if succeeded else None)
    return {'child_of': sum(c.type == 'CHILD_OF' for _, c in entries),
            'stretch_to': sum(c.type == 'STRETCH_TO' for _, c in entries)}
