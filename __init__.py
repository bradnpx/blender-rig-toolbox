"""
Rig Toolbox - A collection of rigging tools for Blender
"""

bl_info = {
    'name': 'Rig Toolbox',
    'description': 'A collection of homemade tools to improve workflow',
    'author': 'Brad Napoliello',
    'version': (1, 5, 0),
    'blender': (4, 5, 0),
    'location': 'View3D > Sidebar > Rig Toolbox',
    'warning': '',
    'support': 'COMMUNITY',
    'doc_url': '',
    'category': '3D View'
}

import bpy

# Import modules
from . import operators
from . import ui
from . import utils


# Module list for registration
modules = [
    operators,
    ui,
]


def register():
    """Register all addon classes and modules"""
    for module in modules:
        module.register()


def unregister():
    """Unregister all addon classes and modules"""
    for module in reversed(modules):
        module.unregister()


if __name__ == '__main__':
    register()
