"""
Constraint operation operators
"""

import bpy
from bpy.types import Operator
from ..utils.rig_utils import is_active_rig


class WSH_OT_reset_constraints(Operator):
    """Reset StretchTo and Parent constraint parameters"""
    bl_idname = 'wsh.reset_constraints'
    bl_label = 'Reset Constraints'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_active_rig()
    
    def execute(self, context):
        armature_obj = bpy.context.active_object
        bpy.ops.object.mode_set(mode='POSE')

        constraint_count = 0
        
        # Iterate through all the bones in Pose Mode
        for bone in armature_obj.pose.bones:
            # Check for constraints
            for constraint in bone.constraints:
                if constraint.type == 'STRETCH_TO':
                    # Reset the rest length to the bone's current length
                    constraint.rest_length = bone.bone.length
                    constraint_count += 1
                elif constraint.type == 'CHILD_OF':
                    # Reset the inverse matrix for Child Of constraints
                    try:
                        # Store current context
                        old_active = bpy.context.active_pose_bone
                        
                        # Set this bone as active
                        armature_obj.data.bones.active = bone.bone
                        
                        # Set the inverse
                        bpy.ops.constraint.childof_set_inverse(constraint=constraint.name, owner='BONE')
                        constraint_count += 1
                        
                        # Restore previous active bone
                        if old_active:
                            armature_obj.data.bones.active = old_active.bone
                    except Exception as e:
                        print(f"Could not reset constraint {constraint.name} on bone {bone.name}: {e}")

        bpy.ops.object.mode_set(mode='OBJECT')
        
        self.report({'INFO'}, f'Reset {constraint_count} constraints')
        return {'FINISHED'}
