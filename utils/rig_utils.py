"""
Rig-related utility functions
"""

import bpy
from .helpers import report


def is_rig():
    """Check if active object is an armature"""
    return bpy.context.active_object and bpy.context.active_object.type == 'ARMATURE'


def is_active_rig():
    """Check that active object is a rig"""
    active = bpy.context.active_object
    return active and active.type == 'ARMATURE'


def is_only_selected_rigs():
    """
    Poll for rig tools - checks that there are ONLY two armatures selected 
    and one is an active object
    """
    objects = bpy.context.selected_objects
    return (len(objects) == 2 and 
            bpy.context.active_object in objects and 
            objects[0].type == 'ARMATURE' and 
            objects[1].type == 'ARMATURE')


def is_edit_mode():
    """Check if current mode is EDIT mode"""
    return bpy.context.object and bpy.context.object.mode == 'EDIT'


def get_rig():
    """Get the active rig if it's an armature"""
    if bpy.context.active_object and bpy.context.active_object.type == 'ARMATURE':
        return bpy.context.active_object
    else:
        report('Object is not an armature', 'get_rig error', 'ERROR')
        return None


def get_rigs():
    """
    Sample two selected rigs and store their data for functionalities
    
    Returns:
        Dictionary with 'target' (active) and 'source' (other selected) rigs
    """
    objects = bpy.context.selected_objects
    if len(objects) == 1:
        return {
            'target': objects[0],
            'source': objects[0]
        }
    for o in objects:
        if o != bpy.context.active_object:
            return {
                'target': bpy.context.active_object,
                'source': o
            }


def get_unmatched_joints(hide_matched=False, rigs=None):
    """Return old/source-only append records and new/target-only trim records.

    ``hide_matched`` is retained for API compatibility but no longer hides bones.
    Explicit rig references prevent mode/active-object changes from reversing roles.
    Both lists contain stable metadata, never transient EditBone references.
    """
    rigs = rigs if rigs is not None else get_rigs()
    source = rigs['source']
    target = rigs['target']

    def records(rig, names):
        bones = rig.data.edit_bones if rig.mode == 'EDIT' else rig.data.bones
        return [{'bone': name,
                 'parent': bones[name].parent.name if bones[name].parent else None,
                 'is_connected': bones[name].use_connect}
                for name in sorted(names)]

    source_bones = source.data.edit_bones if source.mode == 'EDIT' else source.data.bones
    target_bones = target.data.edit_bones if target.mode == 'EDIT' else target.data.bones
    source_names = set(source_bones.keys())
    target_names = set(target_bones.keys())
    return {'append': records(source, source_names - target_names),
            'trim': records(target, target_names - source_names)}


def is_duplicate_bone(bone, list_of_dupes):
    """Check if bone is in list of duplicates"""
    for i in list_of_dupes:
        if bone.name == i['bone']:
            return False
    return True


def has_parent(bone, debug=False):
    """Check if bone has a parent"""
    parent = bone.get('parent') or bone.get('connect_to')
    if debug:
        print(parent)
    return parent


def check_for_parents(rig):
    """Check all bones in rig for parents"""
    bpy.ops.object.mode_set(mode='EDIT')
    for bone in rig.data.edit_bones:
        has_parent(bone, True)


def copy_action_constraints(source, target):
    """Copy action constraints from source rig to target rig"""
    for bone_source in source.pose.bones:
        if bone_source.name in target.pose.bones:
            bone_target = target.pose.bones[bone_source.name]
            for c in bone_source.constraints:
                if c.type == "ACTION":
                    if c.name in bone_target.constraints:
                        target_constraint = bone_target.constraints[c.name]
                        if target_constraint.type == "ACTION":
                            target_constraint.action = c.action
                            print(f"Transferred action constraint '{c.name}' from '{bone_source.name}' to '{bone_target.name}'")
                    else:
                        # Create a new action constraint if it doesn't exist in the target bone
                        new_constraint = bone_target.constraints.new(type='ACTION')
                        new_constraint.name = c.name
                        new_constraint.action = c.action
                        print(f"Created and transferred action constraint '{c.name}' from '{bone_source.name}' to '{bone_target.name}'")
