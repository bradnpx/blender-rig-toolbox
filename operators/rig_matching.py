"""Rig fitting and non-destructive counterpart inspection operators."""

import json

import bpy
from bpy.props import FloatProperty, StringProperty
from bpy.types import Operator

from ..utils.rig_utils import is_only_selected_rigs, get_rigs, get_unmatched_joints
from ..utils.rest_pose import RigMatchError, match_rest_pose


class WSH_OT_match_rigs(Operator):
    """Fit the active new rig to the other fitted rig, normalize transforms and reset constraints"""
    bl_idname = 'wsh.match_rigs'
    bl_label = 'Match Rigs'
    bl_options = {'REGISTER', 'UNDO'}

    name_map_json: StringProperty(
        name='Renamed Bones (JSON)', default='',
        description='Optional mapping of new names to old names, e.g. {"new_arm": "old_arm"}',
    )
    tolerance: FloatProperty(
        name='Validation Tolerance', default=1e-5, min=1e-8, max=0.01,
        precision=6, description='Maximum world-space rest-position and axis error',
    )

    @classmethod
    def poll(cls, context):
        return is_only_selected_rigs()

    def execute(self, context):
        rigs = get_rigs()
        try:
            name_map = json.loads(self.name_map_json) if self.name_map_json.strip() else {}
            if not isinstance(name_map, dict) or not all(
                isinstance(key, str) and isinstance(value, str) for key, value in name_map.items()
            ):
                raise RigMatchError('Renamed Bones must be a JSON object of new-name: old-name strings')
            result = match_rest_pose(context, rigs['source'], rigs['target'],
                                     name_map=name_map, tolerance=self.tolerance)
        except (RigMatchError, ValueError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        text = bpy.data.texts.new('Rig Toolbox Match Report')
        text.write(json.dumps(result, indent=2, sort_keys=True))
        counts = result['constraints']
        self.report({'INFO'},
                    f"Matched {result['matched']}, approximated {result['approximated']}; "
                    f"reset {counts['child_of']} Child Of and {counts['stretch_to']} Stretch To")
        if result['warnings']:
            self.report({'WARNING'}, f"Review {len(result['warnings'])} warning(s) in Text Editor: {text.name}")
        return {'FINISHED'}


class WSH_OT_find_unmatched_bones(Operator):
    """Inspect missing counterparts without changing either rig, visibility or active object"""
    bl_idname = 'wsh.find_unmatched_bones'
    bl_label = 'Find Unmatched Bones'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return is_only_selected_rigs()

    def execute(self, context):
        rigs = get_rigs()
        unmatched = get_unmatched_joints(rigs=rigs)
        self.report({'INFO'},
                    f"{len(unmatched['append'])} old-only bones missing on new rig; "
                    f"{len(unmatched['trim'])} new-only bones to approximate")
        return {'FINISHED'}
