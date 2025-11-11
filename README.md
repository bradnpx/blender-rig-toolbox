# Rig Toolbox

A collection of rigging tools for Blender 4.5+ to help speed up armature and bone operations.

## Features

### Rig Operations

- **Match Rigs**: Aligns matching bones from source rig to target rig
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

1. Select the source rig (the one you want to copy from)
2. Shift-select the target rig (the one you want to update)
3. Make sure the target rig is the active object
4. Click **Match Rigs** in the Rig Toolbox panel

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

- **1.5.0** (Current)

  - Reorganized into modular structure
  - Updated for Blender 4.5 compatibility
  - Fixed registration bugs
  - Improved error handling
  - Added proper documentation

- **1.4.0** (Original)
  - Initial single-file version

## Author

**Brad Napoliello**

## License

Community supported addon for Blender.

## Support

For issues, questions, or suggestions, please refer to the addon's documentation or contact the author.
