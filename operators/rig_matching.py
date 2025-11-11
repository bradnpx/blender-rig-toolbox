"""
Rig matching operators
"""

import bpy
from bpy.types import Operator
from ..utils.rig_utils import is_only_selected_rigs, get_rigs, get_unmatched_joints
from ..utils.helpers import report


class WSH_OT_match_rigs(Operator):
    """Aligns matching bones from source to target"""
    bl_idname = 'wsh.match_rigs'
    bl_label = 'Align New Rig to Old'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_only_selected_rigs()
    
    def execute(self, context):
        # Get rigs
        rigs = get_rigs()
        
        # Make sure both armatures are in Edit Mode
        bpy.context.view_layer.objects.active = rigs['target']
        bpy.ops.object.mode_set(mode='EDIT')
        
        bpy.context.view_layer.objects.active = rigs['source']
        bpy.ops.object.mode_set(mode='EDIT')

        # Iterate through bones in target rig
        for bone_target in rigs['target'].data.edit_bones:
            # Check if the corresponding bone exists in source rig
            bone_source = rigs['source'].data.edit_bones.get(bone_target.name)
            
            if bone_source:
                # Match head, tail, and roll
                bone_target.head = bone_source.head
                bone_target.tail = bone_source.tail
                bone_target.roll = bone_source.roll

        # Check for unmatched bones
        unmatched = get_unmatched_joints(True)
        if len(unmatched['append']) > 0 or len(unmatched['trim']) > 0:
            message = f"{len(unmatched['append'])} to append, {len(unmatched['trim'])} to trim"
            report(message)
        
        if len(unmatched['trim']) == 0:
            bpy.ops.object.mode_set(mode='OBJECT')
        
        self.report({'INFO'}, 'Rigs matched successfully')
        return {'FINISHED'}


class WSH_OT_find_unmatched_bones(Operator):
    """Find additional unmatched bones on source"""
    bl_idname = 'wsh.find_unmatched_bones'
    bl_label = 'Find Unmatched Bones'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_only_selected_rigs()
    
    def execute(self, context):
        # Find unmatched bones
        unmatched = get_unmatched_joints(True)
        
        message = f"Found {len(unmatched['append'])} bones to append, {len(unmatched['trim'])} to trim"
        self.report({'INFO'}, message)
        
        return {'FINISHED'}
