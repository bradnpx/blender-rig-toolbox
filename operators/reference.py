"""
Reference skeleton operators
"""

import bpy
from bpy.types import Operator
from ..utils.rig_utils import is_rig


class WSH_OT_create_reference_skeleton(Operator):
    """Create Reference Skeleton from rig for retargeting/rebuilding"""
    bl_idname = 'wsh.create_reference_skeleton'
    bl_label = 'Create Reference Skeleton'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_rig()
    
    def execute(self, context):
        bpy.ops.object.mode_set(mode='EDIT')
        
        bone_count = 0
        
        # Create reference bones from DEF bones
        for bone in bpy.context.active_object.data.edit_bones:
            if not bone.name.startswith('DEF'):
                continue
            
            # Create new reference bone
            new_bone = bpy.context.active_object.data.edit_bones.new(bone.name.replace('DEF', 'REF'))
            new_bone.head = bone.head
            new_bone.tail = bone.tail
            new_bone.roll = bone.roll
            new_bone.parent = bone.parent
            new_bone.use_connect = bone.use_connect
            new_bone.use_deform = False
            
            bone_count += 1

        self.report({'INFO'}, f'Created {bone_count} reference bones')
        return {'FINISHED'}


class WSH_OT_rig_to_reference(Operator):
    """Match rig to reference skeleton"""
    bl_idname = 'wsh.rig_to_reference'
    bl_label = 'Match Rig to Reference'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_rig()
    
    def execute(self, context):
        bpy.ops.object.mode_set(mode='EDIT')
        bones = bpy.context.active_object.data.edit_bones
        
        matched_count = 0
        
        # Match bones to reference bones
        for ref_bone in bones:
            if not ref_bone.name.startswith('REF'):
                continue
            
            # Get the base name without prefix
            base_name = ref_bone.name.replace('REF', '', 1)
            
            # Find matching bones
            for bone in bones:
                if base_name in bone.name and bone.name != ref_bone.name:
                    bone.head = ref_bone.head
                    bone.tail = ref_bone.tail
                    bone.roll = ref_bone.roll
                    bone.parent = ref_bone.parent
                    bone.use_connect = ref_bone.use_connect
                    matched_count += 1

        self.report({'INFO'}, f'Matched {matched_count} bones to reference')
        return {'FINISHED'}
