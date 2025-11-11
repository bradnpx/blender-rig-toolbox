"""
Bone operation operators
"""

import bpy
from bpy.types import Operator
from ..utils.rig_utils import is_edit_mode, is_only_selected_rigs, get_rigs, is_rig
from ..utils.selection import mode, get_active, get_selected
from ..utils.helpers import report


class WSH_OT_detach_bones(Operator):
    """Separates active bone and all its children from the rig, records parent to property"""
    bl_idname = 'wsh.detach_bones'
    bl_label = 'Pop Bones out of Rig'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_edit_mode()
    
    def execute(self, context):
        # Get active bone
        bone = bpy.context.active_bone
        bpy.ops.view3d.snap_cursor_to_active()

        # Store parent information
        if bone.parent and not bone.get("parent_to"):
            bone["parent_to"] = bone.parent.name
        if not bone.get("is_connected"):
            bone["is_connected"] = bone.use_connect
        
        # Select children and separate
        bpy.ops.armature.select_similar(type='CHILDREN')
        bpy.ops.armature.separate()

        # Set origin to cursor
        bpy.context.active_object.select_set(False)
        for obj in bpy.context.selected_objects:
            bpy.context.view_layer.objects.active = obj

        bpy.ops.object.origin_set(type='ORIGIN_CURSOR', center='MEDIAN')

        self.report({'INFO'}, 'Bones detached successfully')
        return {'FINISHED'}


class WSH_OT_attach_bones(Operator):
    """Connects bones to target rig, parenting based on properties"""
    bl_idname = 'wsh.attach_bones'
    bl_label = 'Attach Bones'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_only_selected_rigs()
    
    def execute(self, context):
        # Get rigs
        rigs = get_rigs()
    
        # Get the source's first bone's parent_to property
        source_bone = rigs['source'].data.bones[0]
        
        if not source_bone.get('parent_to'):
            report("Source bone missing parent_to property", "Error", 'ERROR')
            return {'CANCELLED'}
        
        # Get the target bone
        target_bone = rigs['target'].data.bones.get(source_bone['parent_to'])
        if not target_bone:
            report(f"Target bone {source_bone['parent_to']} not found", "Error", 'ERROR')
            return {'CANCELLED'}
        
        # Join armatures and switch to edit mode
        bpy.ops.object.join()
        bpy.ops.object.mode_set(mode='EDIT')
        
        # Connect bones based on stored relationships
        for bone in bpy.context.active_object.data.edit_bones:
            if not bone.parent and bone.get('parent_to'):
                parent_bone = bpy.context.active_object.data.edit_bones.get(bone["parent_to"])
                if parent_bone:
                    bone.parent = parent_bone
                    if bone.get('is_connected'):
                        bone.use_connect = bone["is_connected"]
        
        self.report({'INFO'}, 'Bones attached successfully')
        return {'FINISHED'}


class WSH_OT_copy_bone_shapes(Operator):
    """Copy bone shapes from active to selected bones"""
    bl_idname = 'wsh.copy_bone_shapes'
    bl_label = 'Copy Bone Shapes'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_rig()
    
    def execute(self, context):
        # Ensure we are in Pose Mode
        mode('POSE')
        
        active = get_active()
        selected = get_selected()

        if active and selected:
            # Ensure selected is a list
            if not isinstance(selected, (list, tuple)):
                selected = [selected]

            # Get the active armature
            active_armature = bpy.context.active_object

            # Iterate through the selected bones
            for bone in selected:
                # Check if the bone exists in the active armature's Pose Bones
                if bone.name in active_armature.pose.bones:
                    # Access the Pose Bone
                    selected_pose_bone = active_armature.pose.bones[bone.name]
                    active_pose_bone = active_armature.pose.bones[active.name]

                    # Copy the custom shape from the active Pose Bone to the selected Pose Bone
                    selected_pose_bone.custom_shape = active_pose_bone.custom_shape

            self.report({'INFO'}, f'Copied bone shapes to {len(selected)} bones')
        else:
            self.report({'ERROR'}, "No active or selected bones found.")
            return {'CANCELLED'}

        return {'FINISHED'}
