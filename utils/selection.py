"""
Selection utility functions for handling object, bone, and mode operations
"""

import bpy


def mode(mode_name=None):
    """
    Set the mode of the active object or return the current mode
    
    Args:
        mode_name: Mode to switch to (OBJECT, EDIT, POSE, etc.). If None, returns current mode.
    
    Returns:
        Current mode if mode_name is None
    """
    if mode_name and bpy.context.object.mode != mode_name:
        bpy.ops.object.mode_set(mode=mode_name.upper())
    else:
        return bpy.context.object.mode


def get_selected():
    """
    Get selected objects based on current mode
    
    Returns:
        List of selected objects/bones depending on mode
    """
    current_mode = mode()
    if current_mode == 'POSE':
        return list(bpy.context.selected_pose_bones)
    elif current_mode == 'EDIT':
        return list(bpy.context.selected_editable_bones)
    elif current_mode == 'OBJECT':
        return list(bpy.context.selected_objects)
    else:
        print("Invalid mode or no active object.")
        return []


def get_active():
    """
    Get the active object/bone based on current mode
    
    Returns:
        Active object or bone depending on mode
    """
    current_mode = mode()
    if current_mode == 'OBJECT':
        return bpy.context.active_object
    elif current_mode == 'POSE':
        return bpy.context.active_bone
    elif current_mode == 'EDIT':
        return bpy.context.active_editable_bone
    else:
        return None


def deselect_inactive_object():
    """Deselect all but the active object"""
    objects = bpy.context.selected_objects
    if len(objects) > 2:
        return False
    for o in objects:
        if o != bpy.context.active_object:
            o.select_set(False)


def invert_active_object():
    """When two items are selected, switch the active selection"""
    objects = bpy.context.selected_objects
    if len(objects) != 2:
        return False
    for o in objects:
        if o != bpy.context.active_object:
            bpy.context.view_layer.objects.active = o
            return
