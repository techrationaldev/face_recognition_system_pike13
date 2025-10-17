import tkinter as tk
from tkinter import messagebox
import json
import os
import sys
import threading
import subprocess

# Add project directories to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'database'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'utils'))

from database import Database
from face_registration import FaceRegistration
from face_checkin import FaceCheckin
import mysql.connector
from db_config import DB_CONFIG
from ui_theme import COLORS, FONTS, ICONS, get_font, create_rounded_button, create_card

def check_and_setup_database():
    """Check if database and tables exist, run auto_setup if needed"""
    try:
        # Try to connect and check for tables
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Check if required tables exist
        cursor.execute("SHOW TABLES")
        tables = [table[0] for table in cursor.fetchall()]
        
        required_tables = ['clients', 'events', 'face_encodings', 'checkins']
        missing_tables = [t for t in required_tables if t not in tables]
        
        cursor.close()
        conn.close()
        
        if missing_tables:
            print(f"\n⚠ Missing tables: {', '.join(missing_tables)}")
            print("🔧 Running auto-setup to create database and sync Pike13 data...\n")
            
            # Run auto_setup.py
            setup_script = os.path.join(os.path.dirname(__file__), 'auto_setup.py')
            result = subprocess.run([sys.executable, setup_script], 
                                  capture_output=False, 
                                  text=True)
            
            if result.returncode != 0:
                print("\n❌ Auto-setup failed. Please check the errors above.")
                return False
            
            print("\n✅ Auto-setup completed successfully!")
            return True
        else:
            print("✓ All required tables exist")
            return True
            
    except mysql.connector.Error as e:
        if e.errno == 1049:  # Database doesn't exist
            print(f"\n⚠ Database doesn't exist")
            print("🔧 Running auto-setup to create database and sync Pike13 data...\n")
            
            # Run auto_setup.py
            setup_script = os.path.join(os.path.dirname(__file__), 'auto_setup.py')
            result = subprocess.run([sys.executable, setup_script], 
                                  capture_output=False, 
                                  text=True)
            
            if result.returncode != 0:
                print("\n❌ Auto-setup failed. Please check the errors above.")
                return False
            
            print("\n✅ Auto-setup completed successfully!")
            return True
        else:
            print(f"❌ Database connection error: {e}")
            return False
    except Exception as e:
        print(f"❌ Error checking database: {e}")
        return False

class AttendanceSystem:
    # Class variable to track if events have been refreshed this session
    events_refreshed_this_session = False
    
    def __init__(self, root):
        self.root = root
        self.root.geometry("700x600")
        self.root.configure(bg=COLORS['bg_primary'])
        self.root.title("Face Recognition Attendance System")
        
        # Initialize database
        print("Initializing Database...")
        self.db = Database()
        print(f"Database type: {type(self.db)}")
        print(f"Database module: {self.db.__class__.__module__}")
        
        # Load student data
        self.load_students()
        
        # Create UI
        self.create_ui()
    
    def load_students(self):
        """Load student mapping from database"""
        try:
            # Get all clients from database (Pike13 compatible)
            conn = mysql.connector.connect(**DB_CONFIG)
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT pike13_id, name FROM clients")
            students_data = cursor.fetchall()
            cursor.close()
            conn.close()
            
            # Convert to the expected format
            self.students = {str(student['pike13_id']): student['name'] for student in students_data}
            print(f"Loaded {len(self.students)} clients from database")
        except Exception as e:
            print(f"Error loading clients from database: {e}")
            self.students = {}
    
    def create_ui(self):
        """Create modern user interface"""
        print("Creating UI...")
        
        # Header Frame with gradient effect
        header_frame = tk.Frame(self.root, bg=COLORS['bg_secondary'], height=150)
        header_frame.pack(fill=tk.X, pady=0)
        header_frame.pack_propagate(False)
        
        # App Icon and Title
        title_container = tk.Frame(header_frame, bg=COLORS['bg_secondary'])
        title_container.pack(expand=True)
        
        # Icon
        icon_label = tk.Label(
            title_container,
            text=ICONS['face'] + " " + ICONS['scan'],
            font=('Arial', 36),
            bg=COLORS['bg_secondary'],
            fg=COLORS['accent_primary']
        )
        icon_label.pack(pady=(20, 5))
        
        # Title
        title_label = tk.Label(
            title_container,
            text="Face Recognition Attendance",
            font=get_font('heading_xl'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_primary']
        )
        title_label.pack()
        
        # Subtitle
        subtitle_label = tk.Label(
            title_container,
            text="Smart Attendance Management System",
            font=get_font('body_md'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_secondary']
        )
        subtitle_label.pack(pady=(5, 0))
        
        print("Header created")
        
        # Main Content Area
        content_frame = tk.Frame(self.root, bg=COLORS['bg_primary'])
        content_frame.pack(fill=tk.BOTH, expand=True, padx=50, pady=30)
        
        # Action Cards Container
        cards_container = tk.Frame(content_frame, bg=COLORS['bg_primary'])
        cards_container.pack(expand=True)
        
        # Register Face Card
        register_card = create_card(cards_container, bg=COLORS['bg_tertiary'])
        register_card.pack(side=tk.LEFT, padx=20, pady=10)
        
        register_icon = tk.Label(
            register_card,
            text=ICONS['camera'],
            font=('Arial', 48),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['accent_primary']
        )
        register_icon.pack(pady=(30, 10))
        
        register_title = tk.Label(
            register_card,
            text="Register Face",
            font=get_font('heading_md'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_primary']
        )
        register_title.pack(pady=5)
        
        register_desc = tk.Label(
            register_card,
            text="Add new student\nface to database",
            font=get_font('body_sm'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_muted'],
            justify=tk.CENTER
        )
        register_desc.pack(pady=(5, 20))
        
        register_btn = create_rounded_button(
            register_card,
            text=f"{ICONS['user']} Register",
            command=self.open_registration,
            style='primary',
            width=15
        )
        register_btn.pack(pady=(10, 30))
        print("Register card created")
        
        # Event Check-in Card
        checkin_card = create_card(cards_container, bg=COLORS['bg_tertiary'])
        checkin_card.pack(side=tk.LEFT, padx=20, pady=10)
        
        checkin_icon = tk.Label(
            checkin_card,
            text=ICONS['check'],
            font=('Arial', 48),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['accent_success']
        )
        checkin_icon.pack(pady=(30, 10))
        
        checkin_title = tk.Label(
            checkin_card,
            text="Event Check-in",
            font=get_font('heading_md'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_primary']
        )
        checkin_title.pack(pady=5)
        
        checkin_desc = tk.Label(
            checkin_card,
            text="Mark attendance\nfor events",
            font=get_font('body_sm'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_muted'],
            justify=tk.CENTER
        )
        checkin_desc.pack(pady=(5, 20))
        
        checkin_btn = create_rounded_button(
            checkin_card,
            text=f"{ICONS['event']} Check-in",
            command=self.open_checkin,
            style='success',
            width=15
        )
        checkin_btn.pack(pady=(10, 30))
        print("Check-in card created")
        
        # Stats Footer
        footer_frame = tk.Frame(self.root, bg=COLORS['bg_secondary'], height=60)
        footer_frame.pack(fill=tk.X, side=tk.BOTTOM)
        footer_frame.pack_propagate(False)
        
        stats_container = tk.Frame(footer_frame, bg=COLORS['bg_secondary'])
        stats_container.pack(expand=True)
        
        try:
            registered_count = self.db.get_registered_count()
            print(f"Registered count: {registered_count}")
        except Exception as e:
            print(f"Error getting registered count: {e}")
            registered_count = 0
        
        # Stats with icons
        stats_frame = tk.Frame(stats_container, bg=COLORS['bg_secondary'])
        stats_frame.pack()
        
        # Total Students
        students_label = tk.Label(
            stats_frame,
            text=f"{ICONS['people']} {len(self.students)} Students",
            font=get_font('body_md'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_secondary']
        )
        students_label.pack(side=tk.LEFT, padx=15)
        
        # Separator
        sep_label = tk.Label(
            stats_frame,
            text="|",
            font=get_font('body_md'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_muted']
        )
        sep_label.pack(side=tk.LEFT)
        
        # Registered Faces
        registered_label = tk.Label(
            stats_frame,
            text=f"{ICONS['face']} {registered_count} Registered",
            font=get_font('body_md'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['accent_success'] if registered_count > 0 else COLORS['text_muted']
        )
        registered_label.pack(side=tk.LEFT, padx=15)
        print("UI creation complete!")
    
    def open_registration(self):
        """Open face registration window"""
        reg_window = tk.Toplevel(self.root)
        FaceRegistration(reg_window, self.students, self.db)
    
    def open_checkin(self):
        """Open event check-in window"""
        checkin_window = tk.Toplevel(self.root)
        # Pass the session flag to FaceCheckin
        FaceCheckin(checkin_window, self.db, AttendanceSystem.events_refreshed_this_session)
        # Mark that events have been refreshed for this session
        AttendanceSystem.events_refreshed_this_session = True

if __name__ == "__main__":
    # Check and setup database if needed
    print("="*70)
    print("  Pike13 Face Recognition Attendance System")
    print("="*70)
    
    if not check_and_setup_database():
        print("\n❌ Database setup failed. Please fix the errors and try again.")
        sys.exit(1)
    
    print("\n🚀 Starting application...\n")
    
    root = tk.Tk()
    app = AttendanceSystem(root)
    root.mainloop()