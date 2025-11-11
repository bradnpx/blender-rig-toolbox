"""
Operators for Rig Toolbox
"""

import bpy

from . import rig_matching
from . import bone_ops
from . import constraints
from . import reference
from . import transfer


# Collect all operator classes
classes = (
    rig_matching.WSH_OT_match_rigs,
    rig_matching.WSH_OT_find_unmatched_bones,
    bone_ops.WSH_OT_detach_bones,
    bone_ops.WSH_OT_attach_bones,
    bone_ops.WSH_OT_copy_bone_shapes,
    constraints.WSH_OT_reset_constraints,
    reference.WSH_OT_create_reference_skeleton,
    reference.WSH_OT_rig_to_reference,
    transfer.WSH_OT_reassign_armature_to_objects,
)


def register():
    """Register all operator classes"""
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    """Unregister all operator classes"""
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
