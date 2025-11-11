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


def get_unmatched_joints(hide_matched=False):
    """
    Sample the joints in source rig that do not exist in target rig
    
    Args:
        hide_matched: If True, hides any matched bones and displays only the unmatched
    
    Returns:
        Dictionary with 'trim' and 'append' lists of bones
    """
    rigs = get_rigs()
    matched_target_bones = []
    unmatched_target_bones = []
    
    bpy.context.view_layer.objects.active = rigs['source']
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.view_layer.objects.active = rigs['target']
    bpy.ops.object.mode_set(mode='EDIT')

    # Iterate through bones in source rig
    for bone_source in rigs['source'].data.edit_bones:
        # Check if the corresponding bone exists in target rig
        bone_target = rigs['target'].data.edit_bones.get(bone_source.name)
        if not bone_target:
            if bone_source.parent:
                parent = bone_source.parent.name
                is_connected = bone_source.use_connect
            else:
                parent = None
                is_connected = False
            matched_target_bones.append({
                'bone': bone_source.name,
                'parent': parent,
                'is_connected': is_connected
            })
        elif hide_matched:
            bone_target.hide = True
    
    if hide_matched:
        for bone in rigs['target'].data.edit_bones:
            if bone.hide == False:
                unmatched_target_bones.append(bone)

    print("----------------------------------bones to append")
    for b in matched_target_bones:
        print(b)

    print("----------------------------------bones to trim")
    for b in unmatched_target_bones:
        print(b)

    return {"trim": matched_target_bones, "append": unmatched_target_bones}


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
