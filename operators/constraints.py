"""Constraint operations using Blender's native calibration buttons."""

from bpy.types import Operator

from ..utils.rig_utils import is_active_rig
from ..utils.constraint_tools import ConstraintResetError, reset_constraints


class WSH_OT_reset_constraints(Operator):
    """Reset all Child Of inverses and Stretch To lengths at the current calibration pose"""
    bl_idname = 'wsh.reset_constraints'
    bl_label = 'Reset Constraints'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_active_rig()

    def execute(self, context):
        try:
            counts = reset_constraints(context, context.active_object)
        except ConstraintResetError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'},
                    f"Reset {counts['child_of']} Child Of and {counts['stretch_to']} Stretch To constraints")
        return {'FINISHED'}
