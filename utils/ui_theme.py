"""
Modern UI Theme for Face Recognition Attendance System
"""

# Color Palette - Modern Dark Theme with Accent Colors
COLORS = {
    # Primary Colors
    'bg_primary': '#1a1d23',      # Main background - Dark charcoal
    'bg_secondary': '#242831',     # Secondary background - Slightly lighter
    'bg_tertiary': '#2d3142',      # Tertiary background - Card backgrounds
    
    # Accent Colors
    'accent_primary': '#4a9eff',   # Bright blue - Primary actions
    'accent_success': '#00d4aa',   # Teal green - Success states
    'accent_warning': '#ffb347',   # Orange - Warnings
    'accent_danger': '#ff6b6b',    # Red - Errors/Stop
    'accent_info': '#9d4edd',      # Purple - Information
    
    # Text Colors
    'text_primary': '#ffffff',      # Primary text - White
    'text_secondary': '#b8bcc8',    # Secondary text - Light gray
    'text_muted': '#6c7293',        # Muted text - Gray
    
    # Status Colors
    'status_online': '#00d4aa',     # Online/Active
    'status_busy': '#ffb347',       # Busy/Warning
    'status_offline': '#6c7293',    # Offline/Inactive
    
    # Border Colors
    'border_light': '#3a3f51',      # Light border
    'border_dark': '#1a1d23',       # Dark border
}

# Font Configuration
FONTS = {
    'heading_xl': ('SF Pro Display', 28, 'bold'),
    'heading_lg': ('SF Pro Display', 22, 'bold'),
    'heading_md': ('SF Pro Display', 18, 'bold'),
    'heading_sm': ('SF Pro Display', 14, 'bold'),
    
    'body_lg': ('SF Pro Text', 14),
    'body_md': ('SF Pro Text', 12),
    'body_sm': ('SF Pro Text', 10),
    
    'button_lg': ('SF Pro Text', 14, 'bold'),
    'button_md': ('SF Pro Text', 12, 'bold'),
    'button_sm': ('SF Pro Text', 10, 'bold'),
    
    'mono': ('SF Mono', 11),
}

# Fallback fonts for cross-platform compatibility
FONT_FALLBACKS = {
    'heading_xl': ('Arial', 28, 'bold'),
    'heading_lg': ('Arial', 22, 'bold'),
    'heading_md': ('Arial', 18, 'bold'),
    'heading_sm': ('Arial', 14, 'bold'),
    
    'body_lg': ('Arial', 14),
    'body_md': ('Arial', 12),
    'body_sm': ('Arial', 10),
    
    'button_lg': ('Arial', 14, 'bold'),
    'button_md': ('Arial', 12, 'bold'),
    'button_sm': ('Arial', 10, 'bold'),
    
    'mono': ('Courier New', 11),
}

# Button Styles
BUTTON_STYLES = {
    'primary': {
        'bg': COLORS['accent_primary'],
        'fg': COLORS['text_primary'],
        'hover_bg': '#5fa8ff',
        'active_bg': '#3a8eef',
        'relief': 'flat',
        'bd': 0,
        'padx': 20,
        'pady': 10,
        'cursor': 'hand2'
    },
    'success': {
        'bg': COLORS['accent_success'],
        'fg': COLORS['text_primary'],
        'hover_bg': '#00e5bb',
        'active_bg': '#00c399',
        'relief': 'flat',
        'bd': 0,
        'padx': 20,
        'pady': 10,
        'cursor': 'hand2'
    },
    'danger': {
        'bg': COLORS['accent_danger'],
        'fg': COLORS['text_primary'],
        'hover_bg': '#ff7c7c',
        'active_bg': '#ff5a5a',
        'relief': 'flat',
        'bd': 0,
        'padx': 20,
        'pady': 10,
        'cursor': 'hand2'
    },
    'info': {
        'bg': COLORS['accent_info'],
        'fg': COLORS['text_primary'],
        'hover_bg': '#ae5fff',
        'active_bg': '#8c3dcc',
        'relief': 'flat',
        'bd': 0,
        'padx': 20,
        'pady': 10,
        'cursor': 'hand2'
    },
    'secondary': {
        'bg': COLORS['bg_tertiary'],
        'fg': COLORS['text_secondary'],
        'hover_bg': '#363a4f',
        'active_bg': '#2d3142',
        'relief': 'flat',
        'bd': 1,
        'padx': 20,
        'pady': 10,
        'cursor': 'hand2'
    }
}

# Card Styles
CARD_STYLE = {
    'bg': COLORS['bg_tertiary'],
    'relief': 'flat',
    'bd': 1,
    'highlightthickness': 0,
    'highlightbackground': COLORS['border_light']
}

# Icons (Unicode)
ICONS = {
    'user': '👤',
    'camera': '📷',
    'check': '✅',
    'cross': '❌',
    'warning': '⚠️',
    'info': 'ℹ️',
    'clock': '🕐',
    'calendar': '📅',
    'search': '🔍',
    'settings': '⚙️',
    'face': '😊',
    'scan': '📸',
    'success': '✨',
    'error': '🚫',
    'processing': '⏳',
    'ready': '🟢',
    'busy': '🟡',
    'stop': '🔴',
    'person': '👨',
    'people': '👥',
    'document': '📄',
    'folder': '📁',
    'stats': '📊',
    'event': '🎯',
    'time': '⏰',
    'cooldown': '⏸️',
    'refresh': '🔄',
    'sync': '🔄',
}

def get_font(font_key):
    """Get font with fallback support"""
    try:
        return FONTS.get(font_key, FONTS['body_md'])
    except:
        return FONT_FALLBACKS.get(font_key, FONT_FALLBACKS['body_md'])

def apply_button_style(button, style='primary'):
    """Apply modern style to a button"""
    style_dict = BUTTON_STYLES.get(style, BUTTON_STYLES['primary'])
    for key, value in style_dict.items():
        if key not in ['hover_bg', 'active_bg']:
            button.configure(**{key: value})
    
    # Add hover effects
    def on_enter(e):
        button.configure(bg=style_dict['hover_bg'])
    
    def on_leave(e):
        button.configure(bg=style_dict['bg'])
    
    button.bind('<Enter>', on_enter)
    button.bind('<Leave>', on_leave)
    
    return button

def create_gradient_frame(parent, color1, color2, steps=10):
    """Create a frame with gradient background (simulated)"""
    import tkinter as tk
    frame = tk.Frame(parent)
    
    # This is a simplified gradient - for true gradient, use Canvas
    frame.configure(bg=color1)
    return frame

def create_rounded_button(parent, text, command, style='primary', **kwargs):
    """Create a modern rounded button"""
    import tkinter as tk
    
    button = tk.Button(
        parent,
        text=text,
        command=command,
        font=get_font('button_md'),
        **kwargs
    )
    
    apply_button_style(button, style)
    return button

def create_card(parent, **kwargs):
    """Create a modern card-style frame"""
    import tkinter as tk
    
    card = tk.Frame(parent, **CARD_STYLE)
    card.configure(**kwargs)
    return card

def create_status_label(parent, text, status='info'):
    """Create a status label with appropriate styling"""
    import tkinter as tk
    
    status_colors = {
        'success': COLORS['accent_success'],
        'warning': COLORS['accent_warning'],
        'danger': COLORS['accent_danger'],
        'info': COLORS['accent_info'],
        'default': COLORS['text_secondary']
    }
    
    label = tk.Label(
        parent,
        text=text,
        font=get_font('body_md'),
        bg=parent.cget('bg') if hasattr(parent, 'cget') else COLORS['bg_primary'],
        fg=status_colors.get(status, status_colors['default'])
    )
    
    return label
