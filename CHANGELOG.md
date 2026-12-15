# Changelog

## Version 1.6.0 - Two-pass rest-pose fitting

- Replace the existing `wsh.match_rigs` implementation with world-space head/tail/roll transfer.
- Normalize the replacement armature's object and delta transforms while preserving child-object world transforms.
- Fit unmatched bones from their original rigid offsets to matched ancestors or same-side nearby segments.
- Preserve the newer rig's parenting, constraints, drivers, properties, and deform weights; report conflicting connected joints and missing counterparts.
- Recalibrate bone and armature-object Child Of and Stretch To constraints through Blender's native operators.
- Restore mutes, influences, driver states, and selection; roll back geometry/transforms/constraints on failure.
- Fix active-object role reversal and remove visibility-dependent unmatched classification.
- Add a Blender Text Editor validation report, selection guidance, regression tests, and compatibility CI.

## Version 1.5.0 - Modular Restructure

### Major Changes

#### Code Organization

- **Restructured into modular architecture**: Split single 730-line file into organized modules
  - `operators/` - All operator classes organized by function
  - `ui/` - Panel and UI components
  - `utils/` - Reusable utility functions
- **Improved maintainability**: Each module has a clear, focused purpose

#### Bug Fixes

- **Fixed missing import**: Added `import bpy` statement (was missing in original)
- **Fixed unregister function**: Changed incorrect `register_class` to `unregister_class`
- **Fixed duplicate bl_idname**: Changed all operator IDs to use `wsh.` prefix for consistency
  - `operator.match_rigs` → `wsh.match_rigs`
  - `operator.detach_bones` → `wsh.detach_bones`
  - etc.

#### Improvements

- **Enhanced error handling**: Better error messages and validation
- **Added documentation**: Comprehensive docstrings for all functions and classes
- **Improved code quality**:
  - Removed unreachable code
  - Fixed logic errors in bone matching
  - Improved constraint reset functionality
- **Better user feedback**: More informative status messages
- **Updated for Blender 4.5**: Changed minimum version from 4.4.1 to 4.5.0

### File Structure

```
Rig_toolbox/
├── __init__.py                      # Main addon registration
├── README.md                        # Installation and usage guide
├── CHANGELOG.md                     # This file
├── operators/
│   ├── __init__.py                  # Operator registration
│   ├── rig_matching.py              # Rig matching operations
│   ├── bone_ops.py                  # Bone detach/attach/copy operations
│   ├── constraints.py               # Constraint reset operations
│   ├── reference.py                 # Reference skeleton operations
│   └── transfer.py                  # Rig transfer operations
├── ui/
│   ├── __init__.py                  # UI registration
│   └── panels.py                    # Sidebar panel definition
└── utils/
    ├── __init__.py                  # Utils registration
    ├── selection.py                 # Selection helper functions
    ├── rig_utils.py                 # Rig-specific utilities
    └── helpers.py                   # General helper functions
```

### Detailed Changes by Module

#### Operators

- **rig_matching.py**

  - `WSH_OT_match_rigs`: Fixed unreachable code, improved feedback
  - `WSH_OT_find_unmatched_bones`: Added proper status reporting

- **bone_ops.py**

  - `WSH_OT_detach_bones`: Improved property handling
  - `WSH_OT_attach_bones`: Better error validation
  - `WSH_OT_copy_bone_shapes`: Enhanced bone shape copying logic

- **constraints.py**

  - `WSH_OT_reset_constraints`: Fixed Child Of constraint reset, improved error handling

- **reference.py**

  - `WSH_OT_create_reference_skeleton`: Added bone counting feedback
  - `WSH_OT_rig_to_reference`: Improved bone matching logic

- **transfer.py**
  - `WSH_OT_reassign_armature_to_objects`: Better feedback on transferred objects

#### UI

- **panels.py**
  - Reorganized panel layout with category headers
  - Added icons for better visual organization
  - Improved button labels

#### Utils

- **selection.py**: Centralized all selection and mode handling
- **rig_utils.py**: All rig-specific validation and operations
- **helpers.py**: General purpose helper functions

### Migration from v1.4.0

If you're upgrading from version 1.4.0:

1. **Uninstall the old version** from Blender preferences
2. **Remove the old file** from your addons folder
3. **Install the new version** using the ZIP file or manual installation
4. **No script changes needed**: All operator names have been updated but functionality remains the same

### Known Issues

None currently identified. Please report any issues you encounter.

### Future Improvements

Potential areas for future development:

- Add support for rotation key conversion
- Implement widget replacement functionality
- Add shapekey transfer capabilities
- Expand driver transfer functionality
