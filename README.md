# Rig Toolbox

A collection of rigging tools for Blender 4.5+ to help speed up armature and bone operations.

## Features

### Rig Operations

- **Match Rigs**: Fits the active new rig to the fitted old rig in world space, approximates new-only bones, normalizes object transforms, and recalibrates constraints
- **Detach Bones**: Separates active bone and its children from the rig
- **Attach Bones**: Connects bones to target rig based on stored parent properties

### Constraint Operations

- **Reset Constraints**: Resets StretchTo and Child Of constraint parameters

### Transfer Operations

- **Transfer Rig Children**: Transfers all child objects from source rig to target rig, including armature modifiers

### Reference Skeleton

- **Create Reference Skeleton**: Creates reference bones (REF) from deformation bones (DEF)
- **Match to Reference**: Aligns rig bones to reference skeleton

### Bone Shapes

- **Copy Bone Shapes**: Copies custom bone shapes from active bone to selected bones

### Debug Functions

- **Find Unmatched Bones**: Identifies bones that exist in source but not in target rig

## Installation

### Method 1: Install from ZIP

1. Download or create a ZIP file of the `Rig_toolbox` folder
2. Open Blender 4.5 or later
3. Go to `Edit > Preferences > Add-ons`
4. Click `Install...` button
5. Navigate to the ZIP file and select it
6. Enable the addon by checking the box next to "Rig Toolbox"

### Method 2: Manual Installation

1. Locate your Blender addons folder:
   - **Windows**: `%APPDATA%\Blender Foundation\Blender\4.5\scripts\addons\`
   - **macOS**: `~/Library/Application Support/Blender/4.5/scripts/addons/`
   - **Linux**: `~/.config/blender/4.5/scripts/addons/`
2. Copy the entire `Rig_toolbox` folder into the addons directory
3. Restart Blender
4. Go to `Edit > Preferences > Add-ons`
5. Search for "Rig Toolbox" and enable it

## Usage

Once installed, you can access the toolbox from the 3D Viewport:

1. Open the 3D Viewport
2. Press `N` to open the sidebar
3. Click on the **Rig Toolbox** tab
4. You'll see all the available tools organized by category

### Typical Workflow

#### Matching Rigs

1. Save a backup of your blend file. Keep the fitted old rig unchanged.
2. On the new rig, clear pose transforms with **Alt-G**, **Alt-R**, and **Alt-S**. Stash/remove any active Action and unmuted NLA tracks before fitting. Rig constraints and pose/custom-property drivers are retained.
3. Select the fitted **old/source** rig, then Shift-select the **new/target** rig. The new rig must be active and exactly two armatures must be selected.
4. Click the existing **Match Rigs** button. It now performs the full fitting operation, including constraint resets; a second Reset Constraints click is unnecessary.
5. Open Blender's **Text Editor** and select the newly created **Rig Toolbox Match Report**. Review anchors, disconnected joints, errors, missing weight-group counterparts, and deformation warnings.
6. Test the character in neutral and representative poses before using **Transfer Rig Children**. Match Rigs leaves the new rig active, with both rigs selected, but never switches mesh modifiers or recalculates weights itself.

The first pass transfers exact-name counterparts' rest heads, tails, and roll axes through world space. Object transforms on the new rig become Location/Rotation zero and Scale one, including delta transforms. Its object parent is removed when necessary. Existing child objects retain their world transforms. The old rig's geometry, visibility, hierarchy, and constraints are not changed.

The second pass fits new-only bones using a snapshot taken **before** any edits. A matched ancestor is preferred as the anchor. Otherwise, the closest eligible matched bone segment is used, excluding opposite-side bones recognized by `.L`/`.R`, `_L`/`_R`, or `LEFT`/`RIGHT` suffixes. Equal-distance ties use the bone name. The bone's original rigid offset, length, and orientation relative to the anchor are preserved; offsets are not scaled to the fitted anchor's new length.

The new rig's bone parenting and rigging logic are retained. Connected edit joints that conflict with the fitted coordinates are disconnected and listed in the report; their bone parent remains unchanged. Old-only bones are reported rather than automatically appended or deleted.

Child Of constraints use Blender's **Set Inverse** operator. Stale Child Of inverses are isolated during calibration, then original influences/mutes are restored. Stretch To constraints use Blender's **Reset Original Length** operator after inverse recalculation. Bone and armature-object constraints are included, even when muted or at zero influence. Influence drivers are temporarily suspended only for calibration and restored afterward. The separate **Reset Constraints** button uses the same implementation at the current pose; establish the intended calibration pose before using it.

Calibration repeats until inverse matrices and stretch reference lengths stabilize, with an eight-pass limit. This handles Child Of targets affected by recalibrated Stretch To constraints. Parented target objects are compensated before and during calibration, not moved afterward. Singular effective Child Of target scales, invalid targets, and non-converging constraint interactions cause rollback. Live drivers on reference lengths, inverse matrices, or constraint mutes, and keyframed calibration parameters/influences, must be disabled before resetting; they are never silently overwritten.

Failures restore the new rig's rest geometry, object parenting/transforms, child transforms, and constraint parameters. The operation also supports Blender Undo. Success reports include world-space position/axis errors and a current evaluated deform-matrix comparison. That comparison is diagnostic: it is not animation retargeting or an exhaustive mesh-deformation proof.

##### Renamed counterparts

Exact names are the default. In **Adjust Last Operation** (F9), supply **Renamed Bones (JSON)** as new-name to fitted-old-name pairs, or call the operator from Blender's Python Console:

```python
bpy.ops.wsh.match_rigs(name_map_json='{"new_arm.L": "old_arm.L"}')
```

Mappings must reference existing bones and be one-to-one. They fit bones only; they do not rename vertex groups or retarget drivers/animation. Update weight-group names before cutover if a deform bone was renamed.

##### Supported inputs and deformation limits

The new armature must be local, editable, visible, and single-user. Linked/override replacement rigs, mirrored or singular object transforms, shear, active new-rig Action/NLA, and driven new-rig object transforms are rejected with an error. Positive nonuniform scale is supported for geometry fitting but generates a deformation-review warning. Object constraints that prevent identity world transforms cause rollback instead of silently moving the fitted rig.

The fitted rig cannot be an object descendant of the new rig. If a child object's world transform changes, compensation requires local editable, unconstrained, unanimated transform channels; otherwise the fit rolls back instead of changing its rigging. Child objects that remain in place need no compensation. Rollback restores raw transform channels rather than decomposing evaluated constrained matrices. The replacement finishes in Pose Position, with identity object transforms, while Blender remains in Object Mode.

Rest-position matching does not replace changed deformation logic in a newer rig. B-Bone settings, envelope parameters, weights, animation, and driver targets are not copied. Review the report and test those features before cutover. **Find Unmatched Bones** now inspects name differences without hiding bones or changing modes/active selection.

#### Detaching and Reattaching Bones

1. Enter Edit Mode on your armature
2. Select the bone you want to detach
3. Click **Detach Bones** - this will separate the bone and its children
4. Make your edits to the separated bones
5. Select both armatures (separated bones and main rig)
6. Click **Attach Bones** to rejoin them

#### Working with Reference Skeletons

1. Select your rig
2. Click **Create Reference Skeleton** to create REF bones from DEF bones
3. Modify your rig as needed
4. Click **Match to Reference** to align bones back to the reference

## Requirements

- Blender 4.5.0 or later

## Version History

- **1.6.0** (Current)
  - Two-pass world-space rest-pose fitting through the existing Match Rigs button
  - Original-offset placement of unmatched helpers and identity object transforms
  - Native constraint calibration, transactional rollback, and Blender reports
  - Fixed source/target role reversal and non-destructive unmatched inspection
  - Headless Blender regression tests and CI

- **1.5.0**

  - Reorganized into modular structure
  - Updated for Blender 4.5 compatibility
  - Fixed registration bugs
  - Improved error handling
  - Added proper documentation

- **1.4.0** (Original)
  - Initial single-file version

## Regression tests

Run from the repository root using Blender, not a system Python interpreter:

```sh
blender --background --factory-startup --python-exit-code 1 --python tests/test_rest_pose.py
```

The suite covers the existing UI operator, transformed rigs and roll, original helper offsets, same-side anchors, connected joints, renamed bones, constraint calibration, state restoration/rollback, and weighted meshes in rest and representative poses. GitHub Actions runs it on Blender 4.5.0 and 5.3.1.

## Author

**Brad Napoliello**

## License

Community supported addon for Blender.

## Support

For issues, questions, or suggestions, please refer to the addon's documentation or contact the author.
