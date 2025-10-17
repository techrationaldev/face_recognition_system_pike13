import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import numpy as np
import os
import sys
from PIL import Image, ImageTk
from datetime import datetime, timedelta

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'config'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'utils'))

from face_detector import SimpleFaceDetector
from camera_config import CAMERA_SOURCE, CAMERA_TYPE
from camera_manager import CameraManager
from ui_theme import COLORS, FONTS, ICONS, get_font, create_rounded_button, apply_button_style, create_card

# Timezone configuration - Using LOCAL time
USE_CLIENT_TIMEZONE = False
print(f"✓ Using LOCAL timezone")

# Try to import Pike13 client for API integration
try:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'api'))
    from pike13_client import Pike13Client
    PIKE13_AVAILABLE = True
except ImportError:
    PIKE13_AVAILABLE = False
    print("⚠ Pike13 API client not available - running in local-only mode")

class FaceCheckin:
    def __init__(self, window, db, events_already_refreshed=False):
        try:
            self.window = window
            self.db = db
            self.events_already_refreshed = events_already_refreshed
            
            # Initialize Pike13 client if available
            self.pike13_client = None
            if PIKE13_AVAILABLE:
                try:
                    self.pike13_client = Pike13Client()
                    print("✓ Pike13 API client initialized")
                except Exception as e:
                    print(f"⚠ Pike13 client initialization failed: {e}")
                    print("  Will create local check-ins only")
            
            self.window.title("Auto Check-in")
            self.window.geometry("900x800")
            self.window.configure(bg=COLORS['bg_primary'])
            
            self.selected_event = None
            self.selected_event_id = None
            self.camera_active = False
            self.camera_manager = None
            self.recognition_active = False
            self.face_detector = SimpleFaceDetector()
            self.face_recognizer = None
            self.last_checkin_times = {}
            self.cooldown_minutes = 2
            
            # Auto-checkin specific
            self.checkin_window_before_minutes = 5  # Start checkin 5 min before event
            self.checkin_window_after_minutes = 10   # End checkin 10 min after event start
            self.current_time = datetime.now()
            self.all_events = [] 
            
            # Load all registered face encodings
            self.load_face_encodings()
            
            # Load events from database
            self.load_events()
            
            # Create UI with error handling
            self.create_ui()
            
            # Start auto-checkin timer (check every second)
            self.update_auto_checkin()
            
        except Exception as e:
            print(f"Error initializing FaceCheckin: {e}")
            messagebox.showerror("Initialization Error", f"Failed to initialize check-in window:\n{str(e)}")
            if hasattr(self, 'window'):
                self.window.destroy()
    
    def load_events(self):
        """Refresh today's events from Pike13 API and save to database (only once per session)"""
        self.all_events = []
        
        # Pike13 API is required - no fallback to local database
        if not self.pike13_client:
            error_msg = "❌ Pike13 API client is not available!\n\nPike13 integration is required for this system to function.\nPlease check your .env file and ensure PIKE13_ACCESS_TOKEN is set."
            print(error_msg)
            messagebox.showerror("Pike13 API Required", error_msg)
            raise ValueError("Pike13 API client is required but not available")
        
        try:
            # Get today's date range (midnight to 11:59 PM) in local timezone
            from datetime import datetime
            import mysql.connector
            from db_config import DB_CONFIG
            
            # Use local timezone
            today = datetime.now()
            from_date = today.replace(hour=0, minute=0, second=0, microsecond=0)
            to_date = today.replace(hour=23, minute=59, second=59, microsecond=999999)
            print(f"🌍 Using local timezone (Current: {today.strftime('%I:%M %p')})")
            
            # Display the exact date range being fetched
            date_formatted = from_date.strftime("%A, %B %d, %Y")
            
            # Check if events were already refreshed this session
            if self.events_already_refreshed:
                print(f"📅 Loading events from database (already refreshed this session)")
                print(f"   Date: {date_formatted}")
                
                # Load from database instead of Pike13 (exclude cancelled events - both spellings)
                conn = mysql.connector.connect(**DB_CONFIG)
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                    SELECT event_id, event_name, state, date, start_time, end_time 
                    FROM events 
                    WHERE date = %s 
                      AND LOWER(state) NOT IN ('cancelled', 'canceled')
                    ORDER BY start_time
                """, (from_date.date(),))
                
                db_events = cursor.fetchall()
                cursor.close()
                conn.close()
                
                # Convert database format to internal format
                for evt in db_events:
                    # Handle both time and timedelta objects from database
                    from datetime import timedelta
                    
                    start_time = evt['start_time']
                    end_time = evt['end_time']
                    
                    # Convert timedelta to time if needed
                    if isinstance(start_time, timedelta):
                        total_seconds = int(start_time.total_seconds())
                        hours = total_seconds // 3600
                        minutes = (total_seconds % 3600) // 60
                        seconds = total_seconds % 60
                        start_time = datetime.min.time().replace(hour=hours, minute=minutes, second=seconds)
                    
                    if isinstance(end_time, timedelta):
                        total_seconds = int(end_time.total_seconds())
                        hours = total_seconds // 3600
                        minutes = (total_seconds % 3600) // 60
                        seconds = total_seconds % 60
                        end_time = datetime.min.time().replace(hour=hours, minute=minutes, second=seconds)
                    
                    start_dt = datetime.combine(evt['date'], start_time)
                    end_dt = datetime.combine(evt['date'], end_time)
                    
                    self.all_events.append({
                        'id': evt['event_id'],
                        'name': evt['event_name'],
                        'date': evt['date'].isoformat(),
                        'start_time': start_time.strftime('%H:%M:%S'),
                        'end_time': end_time.strftime('%H:%M:%S'),
                        'state': evt['state'],
                        'start_dt': start_dt,
                        'end_dt': end_dt
                    })
                
                print(f"✓ Loaded {len(self.all_events)} events from database")
                
                # Display events summary
                if self.all_events:
                    print(f"\n📋 Today's Events ({date_formatted}):")
                    for evt in self.all_events:
                        state_indicator = f" ({evt['state']})" if evt['state'] != 'active' else ''
                        print(f"   - {evt['start_time'][:5]} - {evt['name']}{state_indicator}")
                
                return  # Exit early - don't fetch from Pike13
            
            # First time opening - fetch from Pike13 and refresh database
            print(f"📅 Fetching events for: {date_formatted}")
            print(f"   Date Range: {from_date.strftime('%Y-%m-%d %H:%M:%S')} to {to_date.strftime('%Y-%m-%d %H:%M:%S')}")
            print("   Loading events from Pike13 API...")
            
            # Fetch event occurrences from Pike13 (all states, including active and cancelled)
            # This matches event_manager.py get_daily_events_json() pattern
            occurrences = self.pike13_client.get_event_occurrences(
                from_date=from_date,
                to_date=to_date,
                state=None  # Get all states to match dashboard behavior
            )
            
            if occurrences:
                print(f"✓ Fetched {len(occurrences)} events from Pike13 API")
                
                # Clear old events from database and save new ones
                print("   Clearing old events from database...")
                conn = mysql.connector.connect(**DB_CONFIG)
                cursor = conn.cursor()
                cursor.execute("DELETE FROM events")
                conn.commit()
                print("   ✓ Old events cleared")
                
                # Track cancelled events
                total_events = 0
                cancelled_count = 0
                
                # Convert Pike13 API format and save to database
                for occ in occurrences:
                    event_id = occ.get('id')
                    event_name = occ.get('name', 'Unknown Event')
                    start_at = occ.get('start_at', '')
                    end_at = occ.get('end_at', '')
                    state = occ.get('state', 'active')
                    
                    # Parse Pike13 datetime format (ISO 8601 with Z timezone = UTC)
                    try:
                        from datetime import datetime
                        # Pike13 returns UTC times - use as-is (naive datetime)
                        start_dt_utc = datetime.fromisoformat(start_at.replace('Z', '+00:00'))
                        end_dt_utc = datetime.fromisoformat(end_at.replace('Z', '+00:00'))
                        
                        # Remove timezone info to treat as local time
                        start_dt = start_dt_utc.replace(tzinfo=None)
                        end_dt = end_dt_utc.replace(tzinfo=None)
                        
                        event_date = start_dt.date()
                        start_time = start_dt.time()
                        end_time = end_dt.time()
                        
                        total_events += 1
                        
                        # Save ALL events to database (including cancelled for record keeping)
                        cursor.execute("""
                            INSERT INTO events (event_id, event_name, state, date, start_time, end_time, created_at, updated_at)
                            VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
                        """, (event_id, event_name, state, event_date, start_time, end_time))
                        
                        # Only add NON-CANCELLED events to all_events list for check-in
                        # Check both spellings: 'cancelled' (British) and 'canceled' (American)
                        if state.lower() not in ['cancelled', 'canceled']:
                            self.all_events.append({
                                'id': event_id,
                                'name': event_name,
                                'date': start_dt.date().isoformat(),
                                'start_time': start_dt.time().strftime('%H:%M:%S'),
                                'end_time': end_dt.time().strftime('%H:%M:%S'),
                                'state': state,
                                'start_dt': start_dt,  # Keep full datetime for easy comparison
                                'end_dt': end_dt
                            })
                        else:
                            cancelled_count += 1
                            print(f"   ⊘ Skipping cancelled event: {event_name}")
                        
                    except Exception as parse_error:
                        print(f"⚠ Failed to parse event {event_id}: {parse_error}")
                
                # Commit and close database connection
                conn.commit()
                cursor.close()
                conn.close()
                print(f"✓ Saved {total_events} events to database")
                if cancelled_count > 0:
                    print(f"   ({cancelled_count} cancelled events excluded from check-in)")
                
                print(f"✓ Loaded {len(self.all_events)} active events for check-in")
                
                # Display events summary
                if self.all_events:
                    print(f"\n📋 Today's Events ({date_formatted}):")
                    for evt in self.all_events:
                        state_indicator = f" ({evt['state']})" if evt['state'] != 'active' else ''
                        print(f"   - {evt['start_time'][:5]} - {evt['name']}{state_indicator}")
                else:
                    print(f"   No events scheduled for {date_formatted}")
            else:
                print("⚠ No events found from Pike13 API for today")
                
        except Exception as e:
            error_msg = f"❌ Failed to fetch events from Pike13 API!\n\nError: {str(e)}\n\nPlease check:\n1. Your internet connection\n2. Pike13 API credentials in .env file\n3. Pike13 service status"
            print(error_msg)
            messagebox.showerror("Pike13 API Error", error_msg)
            raise Exception(f"Failed to fetch events from Pike13 API: {e}")
        
        print(f"📋 Total: {len(self.all_events)} events loaded for auto-checkin")
    
    def load_face_encodings(self):
        """Load all registered face images"""
        self.known_face_images = []
        self.known_face_ids = []
        self.known_face_names = []
        
        all_encodings = self.db.get_all_face_encodings()
        
        for student_id, data in all_encodings.items():
            if 'face_image' in data:
                # Resize face image to standard size and convert to grayscale
                face_img = data['face_image']
                if len(face_img.shape) == 3:
                    face_img = cv2.cvtColor(face_img, cv2.COLOR_BGR2GRAY)
                face_img = cv2.resize(face_img, (200, 200))
                
                self.known_face_images.append(face_img)
                self.known_face_ids.append(data['id'])
                self.known_face_names.append(data['name'])
        
        print(f"Loaded {len(self.known_face_images)} registered faces")
        
        # Initialize face recognizer if we have faces
        if len(self.known_face_images) > 0:
            self.face_recognizer = self.face_detector.create_recognizer()
            # Train recognizer with known faces
            labels = list(range(len(self.known_face_images)))
            self.face_recognizer.train(self.known_face_images, np.array(labels))
    
    def find_current_event(self):
        """Find the event that is currently in its check-in window"""
        now = datetime.now()
        current_date = now.date()
        current_time = now.time()
        
        for event in self.all_events:
            # Parse event date and start_time
            event_date_str = event.get('date')
            event_start_str = event.get('start_time')
            
            if not event_date_str or not event_start_str:
                continue
            
            try:
                # Parse date (YYYY-MM-DD)
                if isinstance(event_date_str, str):
                    event_date = datetime.strptime(event_date_str, '%Y-%m-%d').date()
                else:
                    event_date = event_date_str
                
                # Only consider today's events
                if event_date != current_date:
                    continue
                
                # Parse start_time (HH:MM:SS)
                if isinstance(event_start_str, str):
                    event_start_time = datetime.strptime(event_start_str, '%H:%M:%S').time()
                else:
                    event_start_time = event_start_str
                
                # Create datetime objects for comparison
                event_start_dt = datetime.combine(event_date, event_start_time)
                checkin_start_dt = event_start_dt - timedelta(minutes=self.checkin_window_before_minutes)
                checkin_end_dt = event_start_dt + timedelta(minutes=self.checkin_window_after_minutes)
                
                # Check if current time is within check-in window
                if checkin_start_dt <= now <= checkin_end_dt:
                    return event, event_start_dt, checkin_start_dt, checkin_end_dt
                    
            except Exception as e:
                print(f"Error parsing event {event.get('id')}: {e}")
                continue
        
        return None, None, None, None
    
    def find_next_event(self):
        """Find the next upcoming event (after current time)"""
        now = datetime.now()
        current_date = now.date()
        
        next_event = None
        next_event_start = None
        
        for event in self.all_events:
            event_date_str = event.get('date')
            event_start_str = event.get('start_time')
            
            if not event_date_str or not event_start_str:
                continue
            
            try:
                # Parse date and time
                if isinstance(event_date_str, str):
                    event_date = datetime.strptime(event_date_str, '%Y-%m-%d').date()
                else:
                    event_date = event_date_str
                
                if isinstance(event_start_str, str):
                    event_start_time = datetime.strptime(event_start_str, '%H:%M:%S').time()
                else:
                    event_start_time = event_start_str
                
                event_start_dt = datetime.combine(event_date, event_start_time)
                checkin_start_dt = event_start_dt - timedelta(minutes=self.checkin_window_before_minutes)
                
                # Find the next event (checkin window starts after now)
                if checkin_start_dt > now:
                    if next_event is None or checkin_start_dt < next_event_start:
                        next_event = event
                        next_event_start = checkin_start_dt
                        
            except Exception as e:
                print(f"Error parsing event {event.get('id')}: {e}")
                continue
        
        return next_event, next_event_start
    
    def update_auto_checkin(self):
        """Update auto-checkin logic every second: update clock, check for current event, manage camera"""
        try:
            # Update clock
            now = datetime.now()
            self.current_time = now
            
            # Update clock display
            time_str = now.strftime('%I:%M:%S %p')
            self.clock_label.config(text=time_str)
            
            # Update date display
            date_str = now.strftime('%A, %B %d, %Y')
            self.date_label.config(text=date_str)
            
            # Find current event
            current_event, event_start, checkin_start, checkin_end = self.find_current_event()
            
            if current_event:
                # There's an active event - show info and start camera if not already started
                event_id = current_event.get('id')
                event_name = current_event.get('name')
                
                # Update selected event
                if self.selected_event_id != event_id:
                    self.selected_event_id = event_id
                    self.selected_event = event_name
                    print(f"Auto-selected event: {event_name} (ID: {event_id})")
                
                # Format start time for display
                start_display = event_start.strftime('%I:%M %p').lstrip('0')
                
                # Calculate time remaining in checkin window
                time_until_end = (checkin_end - now).total_seconds()
                minutes_left = int(time_until_end // 60)
                seconds_left = int(time_until_end % 60)
                
                self.event_name_label.config(
                    text=f"{ICONS['check']} {event_name}",
                    fg=COLORS['accent_success']
                )
                self.event_time_label.config(
                    text=f"Event Start: {start_display}"
                )
                self.event_status_label.config(
                    text=f"{ICONS['scan']} Check-in window closes in {minutes_left}m {seconds_left}s",
                    fg=COLORS['accent_warning']
                )
                
                # Auto-start camera if not already active
                if not self.camera_active:
                    self.auto_start_checkin()
            else:
                # No active event - show next event info and stop camera
                self.selected_event_id = None
                self.selected_event = None
                
                # Find next event
                next_event, next_checkin_start = self.find_next_event()
                
                if next_event:
                    # Show next event countdown
                    time_until_next = (next_checkin_start - now).total_seconds()
                    
                    if time_until_next > 0:
                        hours = int(time_until_next // 3600)
                        minutes = int((time_until_next % 3600) // 60)
                        seconds = int(time_until_next % 60)
                        
                        next_start = next_checkin_start.strftime('%I:%M %p').lstrip('0')
                        
                        self.event_name_label.config(
                            text=f"{ICONS['info']} No active event",
                            fg=COLORS['text_secondary']
                        )
                        self.event_time_label.config(
                            text=f"Next event: {next_event.get('name')}"
                        )
                        
                        if hours > 0:
                            countdown_str = f"Check-in opens in {hours}h {minutes}m {seconds}s (at {next_start})"
                        elif minutes > 0:
                            countdown_str = f"Check-in opens in {minutes}m {seconds}s (at {next_start})"
                        else:
                            countdown_str = f"Check-in opens in {seconds}s (at {next_start})"
                        
                        self.event_status_label.config(
                            text=f"{ICONS['clock']} {countdown_str}",
                            fg=COLORS['text_muted']
                        )
                else:
                    # No upcoming events
                    self.event_name_label.config(
                        text=f"{ICONS['info']} No events scheduled",
                        fg=COLORS['text_secondary']
                    )
                    self.event_time_label.config(text="")
                    self.event_status_label.config(
                        text=f"{ICONS['info']} No events found for today",
                        fg=COLORS['text_muted']
                    )
                
                # Stop camera if active
                if self.camera_active:
                    self.auto_stop_checkin()
            
            # Schedule next update in 1 second
            self.window.after(1000, self.update_auto_checkin)
            
        except Exception as e:
            print(f"Error in update_auto_checkin: {e}")
            # Continue updating even if there's an error
            self.window.after(1000, self.update_auto_checkin)
    
    def auto_start_checkin(self):
        """Auto-start check-in process when event becomes active"""
        if len(self.known_face_images) == 0:
            print("No registered faces available for check-in")
            return
        
        # Initialize camera manager
        print(f"Auto-starting camera for event: {self.selected_event}")
        print(f"Camera Type: {CAMERA_TYPE}")
        print(f"Camera Source: {CAMERA_SOURCE}")
        
        self.camera_manager = CameraManager()
        
        # Show connecting status
        self.status_label.config(
            text=f"{ICONS['scan']} Connecting to camera...", 
            fg=COLORS['accent_info']
        )
        self.window.update()
        
        # Connect to camera
        if not self.camera_manager.connect():
            print(f"Could not connect to camera (Type: {CAMERA_TYPE}, Source: {CAMERA_SOURCE})")
            self.status_label.config(
                text=f"{ICONS['error']} Camera connection failed - check settings",
                fg=COLORS['accent_danger']
            )
            self.camera_manager = None
            return
        
        # Camera connected successfully
        camera_info = self.camera_manager.get_camera_info()
        print(f"✓ Camera connected: {camera_info['width']}x{camera_info['height']}")
        
        self.camera_active = True
        self.recognition_active = True
        self.status_label.config(
            text=f"{ICONS['scan']} Camera active - Show your face to check in", 
            fg=COLORS['accent_success']
        )
        
        self.update_checkin()
    
    def auto_stop_checkin(self):
        """Auto-stop check-in process when event window ends"""
        print(f"Auto-stopping camera (event window ended)")
        self.camera_active = False
        self.recognition_active = False
        
        if self.camera_manager:
            self.camera_manager.release()
            self.camera_manager = None
        
        self.status_label.config(
            text=f"{ICONS['info']} Waiting for next event...",
            fg=COLORS['text_muted']
        )
        
        # Clear camera frame
        self.camera_frame.configure(image='')
    
    def create_ui(self):
        """Create modern auto-checkin UI with clock and event info"""
        # Header with gradient
        header_frame = tk.Frame(self.window, bg=COLORS['bg_secondary'], height=100)
        header_frame.pack(fill=tk.X)
        header_frame.pack_propagate(False)
        
        header_content = tk.Frame(header_frame, bg=COLORS['bg_secondary'])
        header_content.pack(expand=True)
        
        # Title with icon
        title_container = tk.Frame(header_content, bg=COLORS['bg_secondary'])
        title_container.pack()
        
        title_icon = tk.Label(
            title_container,
            text=ICONS['event'] + " ",
            font=('Arial', 24),
            bg=COLORS['bg_secondary'],
            fg=COLORS['accent_success']
        )
        title_icon.pack(side=tk.LEFT)
        
        title_label = tk.Label(
            title_container,
            text="Auto Check-in System",
            font=get_font('heading_lg'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_primary']
        )
        title_label.pack(side=tk.LEFT)
        
        # Main content area
        main_content = tk.Frame(self.window, bg=COLORS['bg_primary'])
        main_content.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # Clock Card
        clock_card = create_card(main_content, bg=COLORS['bg_tertiary'])
        clock_card.pack(fill=tk.X, pady=10)
        
        clock_frame = tk.Frame(clock_card, bg=COLORS['bg_tertiary'])
        clock_frame.pack(padx=15, pady=15)
        
        # Current time display (large clock)
        self.clock_label = tk.Label(
            clock_frame,
            text="00:00:00",
            font=('Digital-7', 48, 'bold'),  # Will fallback to system font if Digital-7 not available
            bg=COLORS['bg_tertiary'],
            fg=COLORS['accent_primary']
        )
        self.clock_label.pack()
        
        # Current date
        self.date_label = tk.Label(
            clock_frame,
            text="Monday, January 1, 2025",
            font=get_font('body_lg'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_secondary']
        )
        self.date_label.pack(pady=(5, 0))
        
        # Event Info Card
        event_card = create_card(main_content, bg=COLORS['bg_tertiary'])
        event_card.pack(fill=tk.X, pady=10)
        
        event_header = tk.Frame(event_card, bg=COLORS['bg_tertiary'])
        event_header.pack(fill=tk.X, padx=15, pady=(15, 10))
        
        event_icon = tk.Label(
            event_header,
            text=ICONS['calendar'],
            font=('Arial', 16),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['accent_info']
        )
        event_icon.pack(side=tk.LEFT, padx=(0, 10))
        
        event_label = tk.Label(
            event_header,
            text="Current Event",
            font=get_font('heading_sm'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_primary']
        )
        event_label.pack(side=tk.LEFT)
        
        # Event info display
        info_frame = tk.Frame(event_card, bg=COLORS['bg_tertiary'])
        info_frame.pack(fill=tk.X, padx=15, pady=(0, 15))
        
        self.event_name_label = tk.Label(
            info_frame,
            text="No active event",
            font=get_font('heading_md'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_primary'],
            wraplength=800,
            justify=tk.LEFT
        )
        self.event_name_label.pack(anchor=tk.W, pady=(0, 5))
        
        self.event_time_label = tk.Label(
            info_frame,
            text="",
            font=get_font('body_lg'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_secondary']
        )
        self.event_time_label.pack(anchor=tk.W, pady=(0, 5))
        
        self.event_status_label = tk.Label(
            info_frame,
            text=f"{ICONS['info']} Waiting for event...",
            font=get_font('body_md'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_muted']
        )
        self.event_status_label.pack(anchor=tk.W)
        
        # Status and Rules
        status_frame = tk.Frame(info_frame, bg=COLORS['bg_tertiary'])
        status_frame.pack(fill=tk.X, pady=(10, 0))
        
        self.status_label = tk.Label(
            status_frame,
            text=f"{ICONS['ready']} Ready - Move close to camera for check-in",
            font=get_font('body_md'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['accent_success']
        )
        self.status_label.pack(anchor=tk.W)
        
        # Info label for face detection rules
        info_text = f"{ICONS['info']} Rules: One person at a time | Face must be close | 2-min cooldown"
        rules_label = tk.Label(
            status_frame,
            text=info_text,
            font=get_font('body_sm'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_muted']
        )
        rules_label.pack(anchor=tk.W, pady=(5, 0))
        
        # Camera View Card
        camera_card = create_card(main_content, bg=COLORS['bg_tertiary'])
        camera_card.pack(fill=tk.BOTH, expand=True, pady=10)
        
        camera_header = tk.Frame(camera_card, bg=COLORS['bg_tertiary'])
        camera_header.pack(fill=tk.X, padx=15, pady=(15, 10))
        
        camera_label = tk.Label(
            camera_header,
            text=f"{ICONS['camera']} Camera Feed",
            font=get_font('heading_sm'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_primary']
        )
        camera_label.pack(side=tk.LEFT)
        
        # Camera frame
        self.camera_frame = tk.Label(
            camera_card,
            bg=COLORS['bg_secondary'],
            width=600,
            height=450,
            relief=tk.SUNKEN,
            bd=2
        )
        self.camera_frame.pack(padx=15, pady=(0, 15))
        
        # Close window handler
        self.window.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def update_checkin(self):
        """Update check-in camera feed with face recognition"""
        if self.camera_active and self.camera_manager:
            ret, frame = self.camera_manager.read_frame()
            if ret:
                # Detect faces in current frame
                faces = self.face_detector.detect_faces(frame)
                
                # Only process the largest face (closest to camera)
                if len(faces) > 0:
                    # Find the largest face by area
                    largest_face = max(faces, key=lambda f: f[2] * f[3])
                    x, y, w, h = largest_face
                    
                    # Only process if face is large enough (close to camera)
                    min_face_size = 150  # Minimum width/height in pixels
                    if w < min_face_size or h < min_face_size:
                        # Face too small, draw yellow rectangle
                        cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 255), 2)
                        cv2.putText(frame, "Move Closer", (x, y-10),
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
                    else:
                        # Extract face region
                        face_roi = frame[y:y+h, x:x+w]
                        
                        # Try to recognize the face if recognizer is trained
                        if self.face_recognizer is not None:
                            try:
                                # Convert to grayscale and resize for recognition
                                gray_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)
                                gray_face = cv2.resize(gray_face, (200, 200))
                                label, confidence = self.face_recognizer.predict(gray_face)
                                
                                # If confidence is good (lower is better for LBPH)
                                if confidence < 100:
                                    student_name = self.known_face_names[label]
                                    student_id = self.known_face_ids[label]
                                    
                                    # Check cooldown period
                                    can_checkin = self.check_cooldown(student_id)
                                    
                                    if not can_checkin:
                                        color = (255, 165, 0)  # Orange for cooldown
                                        remaining = self.get_cooldown_remaining(student_id)
                                        text = f"{student_name} (Wait {remaining}s)"
                                    else:
                                        color = (0, 255, 0)  # Green for recognized
                                        text = f"{student_name} ({confidence:.0f}%)"
                                        
                                        # Auto check-in if confidence is very high
                                        if confidence < 60 and self.recognition_active:
                                            self.perform_checkin(student_id, student_name)
                                else:
                                    color = (0, 0, 255)  # Red for unknown
                                    text = "Unknown"
                            except Exception as e:
                                color = (0, 0, 255)  # Red for error
                                text = "Error"
                                print(f"Recognition error: {e}")
                        else:
                            color = (255, 255, 0)  # Yellow for no recognizer
                            text = "No trained faces"
                        
                        # Draw rectangle and text
                        cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
                        cv2.putText(frame, text, (x, y-10),
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                    
                    # Draw info for other detected faces (smaller, not processed)
                    for (fx, fy, fw, fh) in faces:
                        if (fx, fy, fw, fh) != (x, y, w, h):
                            cv2.rectangle(frame, (fx, fy), (fx+fw, fy+fh), (128, 128, 128), 1)
                            cv2.putText(frame, "Not processed", (fx, fy-10),
                                      cv2.FONT_HERSHEY_SIMPLEX, 0.3, (128, 128, 128), 1)
                
                # Convert to PhotoImage
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame = cv2.resize(frame, (480, 360))
                img = Image.fromarray(frame)
                imgtk = ImageTk.PhotoImage(image=img)
                
                self.camera_frame.imgtk = imgtk
                self.camera_frame.configure(image=imgtk)
            
            self.window.after(10, self.update_checkin)
    
    def check_cooldown(self, student_id):
        """Check if student is in cooldown period"""
        if student_id not in self.last_checkin_times:
            return True
        
        last_checkin = self.last_checkin_times[student_id]
        time_diff = (datetime.now() - last_checkin).total_seconds()
        cooldown_seconds = self.cooldown_minutes * 60
        
        return time_diff >= cooldown_seconds
    
    def get_cooldown_remaining(self, student_id):
        """Get remaining cooldown time in seconds"""
        if student_id not in self.last_checkin_times:
            return 0
        
        last_checkin = self.last_checkin_times[student_id]
        time_diff = (datetime.now() - last_checkin).total_seconds()
        cooldown_seconds = self.cooldown_minutes * 60
        remaining = cooldown_seconds - time_diff
        
        return max(0, int(remaining))
    
    def perform_checkin(self, student_id, student_name):
        """Perform check-in for recognized student"""
        # Temporarily disable recognition to avoid multiple check-ins
        self.recognition_active = False
        
        # Check if already checked in today
        try:
            already_checked = self.db.has_checked_in_today(student_id, self.selected_event_id)
            
            if already_checked:
                self.status_label.config(
                    text=f"{student_name} already checked in for this event today!",
                    fg='#e67e22'
                )
                messagebox.showinfo(
                    "Already Checked In",
                    f"{student_name} has already checked in for this event today."
                )
                # Re-enable recognition after delay
                self.window.after(3000, self.enable_recognition)
                return
        except Exception as e:
            print(f"Error checking if already checked in: {e}")
        
        # Create visit record
        try:
            # 1. Check enrollment eligibility first (Pike13 API)
            pike13_visit_id = None
            pike13_eligible = False
            eligibility_message = ""
            
            if self.pike13_client:
                try:
                    print(f"🔍 Checking enrollment eligibility for {student_name} (ID: {student_id}) at event {self.selected_event_id}")
                    eligibility = self.pike13_client.check_enrollment_eligibility(
                        event_occurrence_id=int(self.selected_event_id),
                        person_id=int(student_id)
                    )
                    
                    if eligibility:
                        can_enroll = eligibility.get('can_enroll', False)
                        restrictions = eligibility.get('restrictions', [])
                        warnings = eligibility.get('warnings', [])
                        
                        print(f"📋 Eligibility result: can_enroll={can_enroll}")
                        if restrictions:
                            print(f"  ⚠ Restrictions: {restrictions}")
                        if warnings:
                            print(f"  ⚠ Warnings: {warnings}")
                        
                        # Check for specific restrictions
                        if not can_enroll:
                            # Handle common restriction scenarios
                            if any('cancelled' in str(r).lower() for r in restrictions):
                                eligibility_message = "⛔ This event has been cancelled"
                                print(f"❌ Cannot check in: Event is cancelled")
                            elif any('full' in str(r).lower() or 'capacity' in str(r).lower() for r in restrictions):
                                eligibility_message = "⛔ Event is at full capacity"
                                print(f"❌ Cannot check in: Event is full")
                            elif any('enrollment' in str(r).lower() for r in restrictions):
                                eligibility_message = "⛔ Client is not enrolled in this event"
                                print(f"❌ Cannot check in: Not enrolled")
                            else:
                                eligibility_message = f"⛔ Check-in not allowed: {', '.join(map(str, restrictions))}"
                                print(f"❌ Cannot check in: {restrictions}")
                            
                            # Show error and exit
                            self.status_label.config(
                                text=eligibility_message,
                                fg='#e74c3c'
                            )
                            messagebox.showerror(
                                "Check-in Not Allowed",
                                f"{eligibility_message}\n\nStudent: {student_name}\nEvent: {self.selected_event}"
                            )
                            self.window.after(3000, self.enable_recognition)
                            return
                        else:
                            pike13_eligible = True
                            if warnings:
                                eligibility_message = f"⚠ Warnings: {', '.join(map(str, warnings))}"
                                print(f"⚠ Proceeding with warnings: {warnings}")
                    else:
                        print(f"⚠ Eligibility check returned no data")
                        eligibility_message = "⚠ Could not verify eligibility"
                        
                except Exception as eligibility_error:
                    print(f"⚠ Eligibility check failed: {eligibility_error}")
                    eligibility_message = "⚠ Could not verify eligibility with Pike13"
                    # Continue with local check-in even if eligibility check fails
            
            # 2. Create local check-in record
            visit = self.db.create_visit(
                student_id,
                student_name,
                self.selected_event_id,
                self.selected_event
            )
            
            if visit:
                visit_id_local = visit.get('visit_id')
                
                # 3. Create Pike13 visit via API (only if eligible)
                if self.pike13_client and pike13_eligible:
                    try:
                        print(f"🔄 Creating Pike13 visit for {student_name} (ID: {student_id}) at event {self.selected_event_id}")
                        pike13_visit = self.pike13_client.create_visit(
                            person_id=int(student_id),
                            event_occurrence_id=int(self.selected_event_id),
                            state='completed',  # Mark as completed/attended
                            notify_client=False  # Don't send email notification
                        )
                        
                        if pike13_visit and 'id' in pike13_visit:
                            pike13_visit_id = pike13_visit['id']
                            print(f"✓ Pike13 visit created successfully! Visit ID: {pike13_visit_id}")
                            
                            # 4. Update local record with Pike13 visit ID
                            # Check if database has method to update visit with Pike13 ID
                            if hasattr(self.db, 'update_visit_with_pike13_id'):
                                self.db.update_visit_with_pike13_id(visit_id_local, pike13_visit_id)
                            elif hasattr(self.db, 'update_checkin_with_visit_id'):
                                self.db.update_checkin_with_visit_id(visit_id_local, pike13_visit_id)
                        else:
                            print(f"⚠ Pike13 visit creation returned no ID")
                    
                    except Exception as pike13_error:
                        print(f"⚠ Pike13 visit creation failed: {pike13_error}")
                        print(f"  Local check-in saved, but not synced to Pike13")
                elif self.pike13_client and not pike13_eligible:
                    print(f"ℹ Skipping Pike13 visit creation - eligibility check failed")
                else:
                    print(f"ℹ Pike13 client not available - local check-in only")
                
                
                # 5. Show success message
                success_msg = f"✓ {student_name} checked in successfully!"
                if pike13_visit_id:
                    success_msg += f"\n📊 Synced to Pike13 (Visit ID: {pike13_visit_id})"
                elif pike13_eligible:
                    success_msg += "\n⚠ Local only (Pike13 sync failed)"
                elif eligibility_message:
                    success_msg += f"\n{eligibility_message}"
                else:
                    success_msg += "\n⚠ Local only (Pike13 not available)"
                
                self.status_label.config(
                    text=success_msg.split('\n')[0],
                    fg='#2ecc71'
                )
                
                # Record check-in time for cooldown
                self.last_checkin_times[student_id] = datetime.now()
                
                # Prepare message box text
                msg_text = f"Student: {student_name}\n"
                msg_text += f"Event: {self.selected_event}\n"
                msg_text += f"Time: {visit['timestamp']}\n"
                msg_text += f"Local Visit ID: {visit_id_local}"
                if pike13_visit_id:
                    msg_text += f"\n✓ Pike13 Visit ID: {pike13_visit_id}"
                elif eligibility_message:
                    msg_text += f"\n{eligibility_message}"
                else:
                    msg_text += "\n⚠ Pike13 sync: Failed"
                
                messagebox.showinfo(
                    "Check-in Successful",
                    msg_text
                )
                
                # Re-enable recognition after delay
                self.window.after(3000, self.enable_recognition)
            else:
                messagebox.showerror("Error", "Failed to create visit record")
                self.recognition_active = True
            
        except Exception as e:
            print(f"ERROR creating visit: {e}")
            messagebox.showerror("Error", f"Failed to check in: {e}")
            self.recognition_active = True
    
    def enable_recognition(self):
        """Re-enable face recognition"""
        self.recognition_active = True
        self.status_label.config(
            text="Camera active - Show your face to check in",
            fg='#2ecc71'
        )
    
    def on_closing(self):
        """Handle window closing"""
        self.auto_stop_checkin()
        self.window.destroy()

