"""
Face Registration System with Pike13 Integration
Fetches clients from Pike13 API and allows face encoding registration
"""

import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import numpy as np
import os
import sys
from PIL import Image, ImageTk
import face_recognition

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from config.camera_config import CAMERA_SOURCE, CAMERA_TYPE
from database.mysql_database_pike13 import Database
from api.pike13_client import Pike13Client


class CameraManager:
    """Simple camera manager for USB or IP webcam"""
    
    def __init__(self):
        self.cap = None
        self.camera_type = CAMERA_TYPE
        self.camera_source = CAMERA_SOURCE
    
    def connect(self):
        """Connect to camera"""
        try:
            if self.camera_type == 'usb':
                self.cap = cv2.VideoCapture(self.camera_source)
            elif self.camera_type == 'ip_webcam':
                self.cap = cv2.VideoCapture(self.camera_source + '/video')
            else:
                return False
            
            if not self.cap.isOpened():
                return False
            
            # Set resolution
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            
            return True
        except Exception as e:
            print(f"Camera connection error: {e}")
            return False
    
    def read_frame(self):
        """Read a frame from camera"""
        if self.cap is None:
            return False, None
        return self.cap.read()
    
    def release(self):
        """Release camera"""
        if self.cap:
            self.cap.release()
            self.cap = None


class FaceRegistration:
    """Face registration system with Pike13 integration"""
    
    def __init__(self, window, students_dict, db):
        self.window = window
        self.window.title("Face Registration - Pike13 Integration")
        self.window.geometry("1000x900")
        self.window.configure(bg='#2c3e50')
        
        self.db = db
        self.pike13_client = None
        
        # Try to initialize Pike13 client
        try:
            self.pike13_client = Pike13Client()
        except Exception as e:
            print(f"Warning: Pike13 client initialization failed: {e}")
            print("Will operate in standalone mode")
        
        self.camera_manager = None
        
        self.clients = {}  # {pike13_id: {name, email, ...}}
        self.selected_client_id = None
        self.selected_client_name = None
        self.camera_active = False
        
        self.create_ui()
        
        # Load clients from Pike13 if available
        if self.pike13_client:
            self.load_clients_from_pike13()
    
    def create_ui(self):
        """Create user interface"""
        # Title
        title_frame = tk.Frame(self.window, bg='#34495e', height=60)
        title_frame.pack(fill=tk.X, padx=0, pady=0)
        title_frame.pack_propagate(False)
        
        title_label = tk.Label(
            title_frame,
            text="📸 Face Registration System",
            font=('Arial', 20, 'bold'),
            bg='#34495e',
            fg='white'
        )
        title_label.pack(pady=15)
        
        # Main content frame
        content_frame = tk.Frame(self.window, bg='#2c3e50')
        content_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # Left panel - Client selection
        left_panel = tk.Frame(content_frame, bg='#34495e', width=400)
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        # Refresh button
        refresh_frame = tk.Frame(left_panel, bg='#34495e')
        refresh_frame.pack(pady=10, padx=10, fill=tk.X)
        
        self.refresh_btn = tk.Button(
            refresh_frame,
            text="🔄 Refresh from Pike13",
            font=('Arial', 11, 'bold'),
            bg='#3498db',
            fg='white',
            command=self.load_clients_from_pike13,
            relief=tk.FLAT,
            padx=10,
            pady=8,
            state=tk.NORMAL if self.pike13_client else tk.DISABLED
        )
        self.refresh_btn.pack(fill=tk.X)
        
        # Search frame
        search_frame = tk.Frame(left_panel, bg='#34495e')
        search_frame.pack(pady=10, padx=10, fill=tk.X)
        
        search_label = tk.Label(
            search_frame,
            text="🔍 Search Client:",
            font=('Arial', 11, 'bold'),
            bg='#34495e',
            fg='white'
        )
        search_label.pack(anchor=tk.W, pady=(0, 5))
        
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self.filter_clients)
        
        search_entry = tk.Entry(
            search_frame,
            textvariable=self.search_var,
            font=('Arial', 12),
            relief=tk.FLAT,
            bg='white'
        )
        search_entry.pack(fill=tk.X, ipady=5)
        
        # Client list
        list_label = tk.Label(
            left_panel,
            text="📋 Select Client:",
            font=('Arial', 11, 'bold'),
            bg='#34495e',
            fg='white'
        )
        list_label.pack(anchor=tk.W, padx=10, pady=(10, 5))
        
        list_frame = tk.Frame(left_panel, bg='#34495e')
        list_frame.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)
        
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.client_listbox = tk.Listbox(
            list_frame,
            font=('Arial', 10),
            yscrollcommand=scrollbar.set,
            selectmode=tk.SINGLE,
            bg='white',
            relief=tk.FLAT
        )
        self.client_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.client_listbox.yview)
        
        self.client_listbox.bind('<<ListboxSelect>>', self.on_client_select)
        
        # Selected client info
        self.info_label = tk.Label(
            left_panel,
            text="No client selected",
            font=('Arial', 10),
            bg='#34495e',
            fg='#ecf0f1',
            wraplength=380,
            justify=tk.LEFT
        )
        self.info_label.pack(pady=10, padx=10, anchor=tk.W)
        
        # Right panel - Camera and controls
        right_panel = tk.Frame(content_frame, bg='#34495e', width=540)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # Camera frame
        camera_label = tk.Label(
            right_panel,
            text="📷 Camera Feed",
            font=('Arial', 11, 'bold'),
            bg='#34495e',
            fg='white'
        )
        camera_label.pack(pady=10)
        
        self.camera_frame = tk.Label(
            right_panel,
            bg='black',
            width=640,
            height=480
        )
        self.camera_frame.pack(pady=5)
        
        # Control buttons
        button_frame = tk.Frame(right_panel, bg='#34495e')
        button_frame.pack(pady=20)
        
        self.start_camera_btn = tk.Button(
            button_frame,
            text="▶ Start Camera",
            font=('Arial', 11, 'bold'),
            bg='#3498db',
            fg='white',
            width=15,
            command=self.start_camera,
            state=tk.DISABLED,
            relief=tk.FLAT,
            padx=10,
            pady=10
        )
        self.start_camera_btn.grid(row=0, column=0, padx=5, pady=5)
        
        self.capture_btn = tk.Button(
            button_frame,
            text="📸 Capture & Register",
            font=('Arial', 11, 'bold'),
            bg='#2ecc71',
            fg='white',
            width=18,
            command=self.capture_and_register,
            state=tk.DISABLED,
            relief=tk.FLAT,
            padx=10,
            pady=10
        )
        self.capture_btn.grid(row=0, column=1, padx=5, pady=5)
        
        self.stop_camera_btn = tk.Button(
            button_frame,
            text="⏹ Stop Camera",
            font=('Arial', 11, 'bold'),
            bg='#e74c3c',
            fg='white',
            width=15,
            command=self.stop_camera,
            state=tk.DISABLED,
            relief=tk.FLAT,
            padx=10,
            pady=10
        )
        self.stop_camera_btn.grid(row=1, column=0, columnspan=2, padx=5, pady=5)
        
        # Status bar
        self.status_label = tk.Label(
            right_panel,
            text="Ready to register faces",
            font=('Arial', 10),
            bg='#34495e',
            fg='#95a5a6'
        )
        self.status_label.pack(pady=10)
        
        # Window close handler
        self.window.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def load_clients_from_pike13(self):
        """Load clients from Pike13 API and sync to database"""
        if not self.pike13_client:
            messagebox.showwarning("Pike13 Not Available", "Pike13 API client is not configured")
            return
        
        self.status_label.config(text="Loading clients from Pike13...", fg='#f39c12')
        self.window.update()
        
        try:
            # Fetch all people from Pike13 with pagination
            print("Fetching clients from Pike13...")
            people = self.pike13_client.search_people()
            
            print(f"Found {len(people)} people from Pike13")
            
            # Sync to database
            count = 0
            for person in people:
                pike13_id = person.get('id')
                name = person.get('name', 'Unknown')
                email = person.get('email')
                phone = person.get('phone')
                
                if pike13_id and name:
                    # Sync to database
                    self.db.sync_client_from_pike13(pike13_id, name, email, phone)
                    self.clients[pike13_id] = {
                        'name': name,
                        'email': email or '',
                        'phone': phone or ''
                    }
                    count += 1
            
            print(f"✓ Synced {count} clients to database")
            
            # Populate listbox
            self.populate_client_list()
            
            self.status_label.config(
                text=f"✓ Loaded {count} clients from Pike13",
                fg='#2ecc71'
            )
            
            messagebox.showinfo(
                "Success",
                f"Successfully loaded {count} clients from Pike13!"
            )
            
        except Exception as e:
            print(f"Error loading clients: {e}")
            self.status_label.config(text=f"Error: {str(e)}", fg='#e74c3c')
            messagebox.showerror(
                "Error",
                f"Failed to load clients from Pike13:\n{str(e)}"
            )
    
    def populate_client_list(self, filter_text=""):
        """Populate client listbox"""
        self.client_listbox.delete(0, tk.END)
        
        # Sort clients by name
        sorted_clients = sorted(self.clients.items(), key=lambda x: x[1]['name'])
        
        for pike13_id, client_data in sorted_clients:
            name = client_data['name']
            
            if filter_text.lower() in name.lower():
                # Check if already registered
                is_registered = self.db.is_client_registered(pike13_id)
                status = " ✓" if is_registered else ""
                display_text = f"{name} (ID: {pike13_id}){status}"
                self.client_listbox.insert(tk.END, display_text)
    
    def filter_clients(self, *args):
        """Filter clients based on search text"""
        filter_text = self.search_var.get()
        self.populate_client_list(filter_text)
    
    def on_client_select(self, event):
        """Handle client selection"""
        selection = self.client_listbox.curselection()
        if not selection:
            return
        
        selected_text = self.client_listbox.get(selection[0])
        
        # Extract client ID
        parts = selected_text.split(" (ID: ")
        if len(parts) < 2:
            return
        
        self.selected_client_name = parts[0].replace(" ✓", "")
        self.selected_client_id = int(parts[1].split(")")[0])
        
        # Check if already registered
        is_registered = self.db.is_client_registered(self.selected_client_id)
        
        client_info = self.clients.get(self.selected_client_id, {})
        email = client_info.get('email', 'N/A')
        phone = client_info.get('phone', 'N/A')
        
        info_text = f"Selected Client:\n"
        info_text += f"Name: {self.selected_client_name}\n"
        info_text += f"Pike13 ID: {self.selected_client_id}\n"
        info_text += f"Email: {email}\n"
        info_text += f"Phone: {phone}\n"
        
        if is_registered:
            info_text += "\n⚠ Already Registered!"
            self.info_label.config(text=info_text, fg='#e74c3c')
            
            result = messagebox.askyesno(
                "Already Registered",
                f"{self.selected_client_name} has already registered their face.\n\n"
                "Do you want to re-register (update face encoding)?"
            )
            
            if not result:
                self.selected_client_id = None
                self.selected_client_name = None
                self.info_label.config(text="No client selected", fg='#ecf0f1')
                return
        else:
            info_text += "\n✓ Ready to register"
            self.info_label.config(text=info_text, fg='#2ecc71')
        
        self.start_camera_btn.config(state=tk.NORMAL)
        self.status_label.config(
            text=f"Ready to register face for {self.selected_client_name}",
            fg='#3498db'
        )
    
    def start_camera(self):
        """Start camera feed"""
        print(f"Initializing camera...")
        print(f"Camera Type: {CAMERA_TYPE}")
        print(f"Camera Source: {CAMERA_SOURCE}")
        
        self.camera_manager = CameraManager()
        
        if not self.camera_manager.connect():
            error_msg = f"Could not connect to camera.\n\n"
            error_msg += f"Camera Type: {CAMERA_TYPE}\n"
            error_msg += f"Camera Source: {CAMERA_SOURCE}\n\n"
            
            if CAMERA_TYPE == 'ip_webcam':
                error_msg += "Troubleshooting for IP Webcam:\n"
                error_msg += "1. Make sure IP Webcam app is running\n"
                error_msg += "2. Check phone and computer are on same network\n"
                error_msg += "3. Verify IP address in camera_config.py"
            else:
                error_msg += "Troubleshooting for USB Camera:\n"
                error_msg += "1. Check webcam is connected\n"
                error_msg += "2. Close other apps using the camera\n"
                error_msg += "3. Try changing USB_CAMERA_INDEX"
            
            messagebox.showerror("Camera Connection Error", error_msg)
            self.camera_manager = None
            return
        
        print(f"✓ Camera connected successfully")
        self.camera_active = True
        self.start_camera_btn.config(state=tk.DISABLED)
        self.capture_btn.config(state=tk.NORMAL)
        self.stop_camera_btn.config(state=tk.NORMAL)
        self.status_label.config(text="Camera active - Position face in frame", fg='#2ecc71')
        
        self.update_camera()
    
    def update_camera(self):
        """Update camera feed"""
        if self.camera_active and self.camera_manager:
            ret, frame = self.camera_manager.read_frame()
            
            if ret:
                # Detect faces using face_recognition
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                face_locations = face_recognition.face_locations(rgb_frame)
                
                # Draw rectangles around faces
                for (top, right, bottom, left) in face_locations:
                    cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)
                    cv2.putText(frame, "Face Detected", (left, top - 10),
                              cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                
                # Update status
                if len(face_locations) == 0:
                    self.status_label.config(text="No face detected", fg='#e74c3c')
                elif len(face_locations) == 1:
                    self.status_label.config(text="✓ Face detected - Ready to capture", fg='#2ecc71')
                else:
                    self.status_label.config(text="Multiple faces - Only one person allowed", fg='#f39c12')
                
                # Convert to PhotoImage
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame = cv2.resize(frame, (640, 480))
                img = Image.fromarray(frame)
                imgtk = ImageTk.PhotoImage(image=img)
                
                self.camera_frame.imgtk = imgtk
                self.camera_frame.configure(image=imgtk)
            
            self.window.after(10, self.update_camera)
    
    def capture_and_register(self):
        """Capture face and register with Pike13 ID"""
        if not self.camera_manager:
            messagebox.showerror("Error", "Camera not initialized")
            return
        
        if not self.selected_client_id or not self.selected_client_name:
            messagebox.showerror("Error", "No client selected")
            return
        
        ret, frame = self.camera_manager.read_frame()
        if not ret:
            messagebox.showerror("Error", "Could not capture frame")
            return
        
        # Detect faces
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_frame)
        
        if len(face_locations) == 0:
            messagebox.showwarning("No Face Detected", "No face detected in frame. Please try again.")
            return
        
        if len(face_locations) > 1:
            messagebox.showwarning(
                "Multiple Faces",
                "Multiple faces detected. Please ensure only one person is in frame."
            )
            return
        
        # Generate face encoding
        face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
        
        if len(face_encodings) == 0:
            messagebox.showerror("Error", "Could not generate face encoding")
            return
        
        face_encoding = face_encodings[0]
        
        # Save to database
        try:
            self.status_label.config(text="Saving face encoding...", fg='#f39c12')
            self.window.update()
            
            success = self.db.save_face_encoding(
                self.selected_client_name,
                self.selected_client_id,
                face_encoding
            )
            
            if success:
                self.status_label.config(text="✓ Face registered successfully!", fg='#2ecc71')
                
                messagebox.showinfo(
                    "Success",
                    f"Face registered successfully for {self.selected_client_name}!\n"
                    f"Pike13 ID: {self.selected_client_id}"
                )
                
                # Refresh client list to show checkmark
                self.populate_client_list()
                
                # Stop camera
                self.stop_camera()
            else:
                raise Exception("Database save failed")
            
        except Exception as e:
            self.status_label.config(text=f"Error: {str(e)}", fg='#e74c3c')
            messagebox.showerror("Error", f"Failed to register face:\n{str(e)}")
    
    def stop_camera(self):
        """Stop camera feed"""
        self.camera_active = False
        if self.camera_manager:
            self.camera_manager.release()
            self.camera_manager = None
        
        self.start_camera_btn.config(state=tk.NORMAL)
        self.capture_btn.config(state=tk.DISABLED)
        self.stop_camera_btn.config(state=tk.DISABLED)
        
        # Clear camera frame
        self.camera_frame.configure(image='')
        self.status_label.config(text="Camera stopped", fg='#95a5a6')
    
    def on_closing(self):
        """Handle window closing"""
        self.stop_camera()
        self.window.destroy()


def main():
    """Main function to run face registration"""
    root = tk.Tk()
    db = Database()
    app = FaceRegistration(root, {}, db)
    root.mainloop()


if __name__ == "__main__":
    main()
