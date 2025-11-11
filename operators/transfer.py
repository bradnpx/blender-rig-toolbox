"""
Rig transfer operators
"""

import bpy
from bpy.types import Operator
from ..utils.rig_utils import is_only_selected_rigs, get_rigs, copy_action_constraints


class WSH_OT_reassign_armature_to_objects(Operator):
    """Transfer Rig Children to Active"""
    bl_idname = 'wsh.transfer_rig_children_to_active'
    bl_label = 'Transfer Rig Children'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_only_selected_rigs()
    
    def execute(self, context):
        # Get rigs
        rigs = get_rigs()
        rig_children = rigs['source'].children
        
        # Store object matrices
        obs_matrices = [(o, o.matrix_world.copy()) for o in rig_children]

        # Reparent objects
        for ob, mat in obs_matrices:
            ob.parent = rigs['target']
            ob.matrix_world = mat

        # Change Armature modifiers to new rig
        modifier_count = 0
        for ob in rigs['target'].children:
            for mod in ob.modifiers:
                if mod.type != 'ARMATURE':
                    continue
                if mod.object == rigs['source']:
                    mod.object = rigs['target']
                    modifier_count += 1
        
        # Copy action constraints
        copy_action_constraints(rigs['source'], rigs['target'])

        self.report({'INFO'}, f'Transferred {len(obs_matrices)} objects and updated {modifier_count} modifiers')
        return {'FINISHED'}
