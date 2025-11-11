"""
General helper functions
"""

import bpy


def report(message='', title='Message Box', icon='INFO'):
    """
    Display a popup message to the user
    
    Args:
        message: Message text to display
        title: Title of the popup
        icon: Icon type (INFO, ERROR, WARNING, etc.)
    """
    def draw(self, context):
        self.layout.label(text=str(message))

    bpy.context.window_manager.popup_menu(draw, title=title, icon=icon)


def debug(value):
    """
    Debug helper to display value information
    
    Args:
        value: Value to debug (dict, object, or simple type)
    """
    # Convert value to string based on type
    if isinstance(value, dict):
        # Handle dictionary by converting each key-value pair
        result = ", ".join([f"{k}: {v.name if hasattr(v, 'name') else v}" for k, v in value.items()])
    elif hasattr(value, '__dict__'):
        # Handle objects by converting their properties
        result = ", ".join([f"{k}: {v.name if hasattr(v, 'name') else v}" for k, v in value.__dict__.items()])
    else:
        # Handle simple types
        result = str(value)
    
    report(result, 'Debug')
