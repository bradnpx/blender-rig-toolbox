"""
Panel definitions for Rig Toolbox
"""

import bpy
from bpy.types import Panel


class WSH_PT_sidebar(Panel):
    """Display Rig Toolbox panel in 3D View sidebar"""
    bl_label = 'Rig Tools'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Rig Toolbox'

    def draw(self, context):
        layout = self.layout
        col = layout.column(align=True)
        
        # Main rig operations
        col.label(text='Rig Operations:', icon='ARMATURE_DATA')
        col.label(text='Match: active = new, other = fitted')
        col.operator('wsh.match_rigs', text='Match Rigs')
        col.operator('wsh.detach_bones', text='Detach Bones')
        col.operator('wsh.attach_bones', text='Attach Bones')
        
        col.separator()
        
        # Constraint operations
        col.label(text='Constraints:', icon='CONSTRAINT')
        col.operator('wsh.reset_constraints', text='Reset Constraints')
        
        col.separator()
        
        # Transfer operations
        col.label(text='Transfer:', icon='LINKED')
        col.operator('wsh.transfer_rig_children_to_active', text='Transfer Rig Children')
        
        col.separator()
        
        # Reference skeleton operations
        col.label(text='Reference Skeleton:', icon='BONE_DATA')
        col.operator('wsh.create_reference_skeleton', text='Create Reference Skeleton')
        col.operator('wsh.rig_to_reference', text='Match to Reference')
        
        col.separator()
        
        # Bone shape operations
        col.label(text='Bone Shapes:', icon='MESH_CUBE')
        col.operator('wsh.copy_bone_shapes', text='Copy Bone Shapes')
        
        col.separator()
        
        # Debug functions
        col.label(text='Debug Functions:', icon='PREFERENCES')
        col.operator('wsh.find_unmatched_bones', text='Find Unmatched Bones')
