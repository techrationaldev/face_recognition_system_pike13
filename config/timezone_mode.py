"""
Timezone Mode Selector (TESTING ONLY)
This module can be easily removed for production deployment
"""

import tkinter as tk
from tkinter import ttk, messagebox
import os

# Global variable to store selected timezone mode
SELECTED_TIMEZONE_MODE = None

def select_timezone_mode():
    """
    Show dialog to select timezone mode (LOCAL or SAN DIEGO)
    Returns: 'local' or 'sandiego'
    
    NOTE: This is for TESTING ONLY. Remove this module for production.
    """
    global SELECTED_TIMEZONE_MODE
    
    if SELECTED_TIMEZONE_MODE is not None:
        return SELECTED_TIMEZONE_MODE
    
    result = {'mode': None}
    
    def on_select(mode):
        result['mode'] = mode
        dialog.destroy()
    
    # Create dialog
    dialog = tk.Tk()
    dialog.title("Timezone Mode Selection (TESTING)")
    dialog.geometry("500x300")
    dialog.resizable(False, False)
    dialog.configure(bg='#f0f0f0')
    
    # Center the window
    dialog.update_idletasks()
    x = (dialog.winfo_screenwidth() // 2) - (500 // 2)
    y = (dialog.winfo_screenheight() // 2) - (300 // 2)
    dialog.geometry(f"500x300+{x}+{y}")
    
    # Main frame
    main_frame = tk.Frame(dialog, bg='#f0f0f0', padx=20, pady=20)
    main_frame.pack(fill=tk.BOTH, expand=True)
    
    # Title
    title_label = tk.Label(
        main_frame, 
        text="⚙️ Timezone Mode Selection",
        font=("Arial", 16, "bold"),
        bg='#f0f0f0'
    )
    title_label.pack(pady=(0, 10))
    
    # Subtitle
    subtitle_label = tk.Label(
        main_frame,
        text="(TESTING ONLY - For Development)",
        font=("Arial", 9, "italic"),
        fg="red",
        bg='#f0f0f0'
    )
    subtitle_label.pack(pady=(0, 20))
    
    # Description
    desc_label = tk.Label(
        main_frame,
        text="Select which timezone to use for event fetching:",
        font=("Arial", 10),
        bg='#f0f0f0'
    )
    desc_label.pack(pady=(0, 15))
    
    # Buttons frame
    buttons_frame = tk.Frame(main_frame, bg='#f0f0f0')
    buttons_frame.pack(pady=10, fill=tk.X)
    
    # Local Mode Button
    local_frame = tk.LabelFrame(buttons_frame, text="Local Mode", bg='#f0f0f0', padx=10, pady=10)
    local_frame.pack(side=tk.LEFT, padx=5, fill=tk.BOTH, expand=True)
    
    local_desc = tk.Label(
        local_frame,
        text="Use your computer's\nlocal timezone\n(India IST)",
        justify=tk.CENTER,
        font=("Arial", 9),
        bg='#f0f0f0'
    )
    local_desc.pack(pady=5)
    
    local_btn = tk.Button(
        local_frame,
        text="🌍 Local Mode",
        command=lambda: on_select('local'),
        width=15,
        height=2,
        bg='#4CAF50',
        fg='white',
        font=("Arial", 10, "bold"),
        cursor='hand2',
        relief=tk.RAISED,
        bd=3
    )
    local_btn.pack(pady=5)
    
    # San Diego Mode Button
    sandiego_frame = tk.LabelFrame(buttons_frame, text="San Diego Mode", bg='#f0f0f0', padx=10, pady=10)
    sandiego_frame.pack(side=tk.RIGHT, padx=5, fill=tk.BOTH, expand=True)
    
    sandiego_desc = tk.Label(
        sandiego_frame,
        text="Use client's timezone\n(San Diego PDT)\n✅ Recommended",
        justify=tk.CENTER,
        font=("Arial", 9),
        bg='#f0f0f0'
    )
    sandiego_desc.pack(pady=5)
    
    sandiego_btn = tk.Button(
        sandiego_frame,
        text="🇺🇸 San Diego Mode",
        command=lambda: on_select('sandiego'),
        width=15,
        height=2,
        bg='#2196F3',
        fg='white',
        font=("Arial", 10, "bold"),
        cursor='hand2',
        relief=tk.RAISED,
        bd=3
    )
    sandiego_btn.pack(pady=5)
    
    # Info label
    info_label = tk.Label(
        main_frame,
        text="💡 Tip: Use San Diego mode for accurate event times",
        font=("Arial", 8),
        fg="blue",
        bg='#f0f0f0'
    )
    info_label.pack(pady=(15, 0))
    
    # Make dialog modal
    dialog.transient()
    dialog.grab_set()
    
    # Wait for user selection
    dialog.mainloop()
    
    if result['mode'] is None:
        # User closed dialog without selecting
        messagebox.showwarning(
            "No Selection",
            "No timezone mode selected. Using San Diego mode by default."
        )
        result['mode'] = 'sandiego'
    
    SELECTED_TIMEZONE_MODE = result['mode']
    return result['mode']

def get_timezone_mode():
    """Get the selected timezone mode (cached)"""
    global SELECTED_TIMEZONE_MODE
    if SELECTED_TIMEZONE_MODE is None:
        return select_timezone_mode()
    return SELECTED_TIMEZONE_MODE

def reset_timezone_mode():
    """Reset timezone mode selection (for testing)"""
    global SELECTED_TIMEZONE_MODE
    SELECTED_TIMEZONE_MODE = None

# ============================================================================
# PRODUCTION DEPLOYMENT INSTRUCTIONS
# ============================================================================
"""
TO REMOVE THIS TESTING FEATURE FOR PRODUCTION:

1. Delete this file: config/timezone_mode.py

2. In core/face_checkin.py, remove these lines:
   - from timezone_mode import get_timezone_mode
   - timezone_mode = get_timezone_mode()
   - All if/else blocks checking timezone_mode
   
3. In core/face_checkin.py, keep only San Diego timezone code:
   - USE_CLIENT_TIMEZONE = True (always)
   - Always use get_today_range() from timezone_config
   
4. Remove the timezone mode check from main.py if added

That's it! The feature is completely removed.
"""

if __name__ == "__main__":
    # Test the dialog
    mode = select_timezone_mode()
    print(f"Selected mode: {mode}")
