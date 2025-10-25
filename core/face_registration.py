import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import numpy as np
import os
import sys
from PIL import Image, ImageTk

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'config'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'utils'))

from face_detector import SimpleFaceDetector
from camera_config import CAMERA_SOURCE, CAMERA_TYPE
from camera_manager import CameraManager
from ui_theme import COLORS, FONTS, ICONS, get_font, create_rounded_button, apply_button_style

class FaceRegistration:
    def __init__(self, window, students, db):
        self.window = window
        self.students = students
        self.db = db
        
        self.window.title("Register Face")
        self.window.geometry("950x850")
        self.window.configure(bg=COLORS['bg_primary'])
        
        self.selected_student = None
        self.selected_student_id = None
        self.camera_active = False
        self.camera_manager = None
        self.face_detector = SimpleFaceDetector()
        
        self.create_ui()
    
    def create_ui(self):
        """Create registration UI"""
        # Title
        title_label = tk.Label(
            self.window,
            text="Register Student Face",
            font=('Arial', 18, 'bold'),
            bg='#34495e',
            fg='white'
        )
        title_label.pack(pady=10)
        
        # Button frame at the TOP
        button_frame = tk.Frame(self.window, bg='#34495e')
        button_frame.pack(pady=10)
        
        self.start_camera_btn = tk.Button(
            button_frame,
            text="Start Camera",
            font=('Arial', 12, 'bold'),
            bg='#3498db',
            fg='white',
            width=15,
            command=self.start_camera,
            state=tk.DISABLED
        )
        self.start_camera_btn.pack(side=tk.LEFT, padx=5)
        
        self.capture_btn = tk.Button(
            button_frame,
            text="Capture & Register",
            font=('Arial', 12, 'bold'),
            bg='#2ecc71',
            fg='white',
            width=15,
            command=self.capture_and_register,
            state=tk.DISABLED
        )
        self.capture_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_camera_btn = tk.Button(
            button_frame,
            text="Stop Camera",
            font=('Arial', 12, 'bold'),
            bg='#e74c3c',
            fg='white',
            width=15,
            command=self.stop_camera,
            state=tk.DISABLED
        )
        self.stop_camera_btn.pack(side=tk.LEFT, padx=5)
        
        # Search frame
        search_frame = tk.Frame(self.window, bg='#34495e')
        search_frame.pack(pady=10, padx=20, fill=tk.X)
        
        search_label = tk.Label(
            search_frame,
            text="Search Student:",
            font=('Arial', 12),
            bg='#34495e',
            fg='white'
        )
        search_label.pack(side=tk.LEFT, padx=5)
        
        self.search_var = tk.StringVar()
        self.search_var.trace_add('write', lambda *args: self.filter_students())
        
        search_entry = tk.Entry(
            search_frame,
            textvariable=self.search_var,
            font=('Arial', 12),
            width=40
        )
        search_entry.pack(side=tk.LEFT, padx=5)
        
        # Student list frame
        list_frame = tk.Frame(self.window, bg='#34495e')
        list_frame.pack(pady=5, padx=20, fill=tk.BOTH, expand=False)
        
        list_label = tk.Label(
            list_frame,
            text="Select Student:",
            font=('Arial', 12),
            bg='#34495e',
            fg='white'
        )
        list_label.pack(anchor=tk.W)
        
        # Scrollbar and listbox
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.student_listbox = tk.Listbox(
            list_frame,
            font=('Arial', 11),
            height=6,
            yscrollcommand=scrollbar.set
        )
        self.student_listbox.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.student_listbox.yview)
        
        self.student_listbox.bind('<<ListboxSelect>>', self.on_student_select)
        
        # Populate student list
        self.populate_student_list()
        
        # Selected student info
        self.info_label = tk.Label(
            self.window,
            text="No student selected",
            font=('Arial', 11),
            bg='#34495e',
            fg='#ecf0f1'
        )
        self.info_label.pack(pady=10)
        
        # Camera frame
        self.camera_frame = tk.Label(
            self.window,
            bg='black',
            width=480,
            height=360
        )
        self.camera_frame.pack(pady=5)
        
        # Buttons are now at the top, so we don't need them here
        
        # Close window handler
        self.window.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def populate_student_list(self, filter_text=""):
        """Populate student listbox"""
        self.student_listbox.delete(0, tk.END)
        
        # Sort students by name (students format: {student_id: student_name})
        sorted_students = sorted(self.students.items(), key=lambda x: x[1])  # Sort by name (x[1])
        
        for student_id, name in sorted_students:
            if filter_text.lower() in name.lower():
                # Check if already registered
                status = " ✓ Registered" if self.db.is_student_registered(student_id) else ""
                display_text = f"{name} (ID: {student_id}){status}"
                self.student_listbox.insert(tk.END, display_text)
    
    def filter_students(self, *args):
        """Filter students based on search text"""
        filter_text = self.search_var.get()
        self.populate_student_list(filter_text)
    
    def on_student_select(self, event):
        """Handle student selection"""
        selection = self.student_listbox.curselection()
        if selection:
            selected_text = self.student_listbox.get(selection[0])
            # Extract student name and ID
            parts = selected_text.split(" (ID: ")
            self.selected_student = parts[0].replace(" ✓ Registered", "")
            self.selected_student_id = int(parts[1].split(")")[0])
            
            # Check if already registered
            if self.db.is_student_registered(self.selected_student_id):
                self.info_label.config(
                    text=f"Selected: {self.selected_student} - Already Registered!",
                    fg='#e74c3c'
                )
                messagebox.showwarning(
                    "Already Registered",
                    f"{self.selected_student} has already registered their face.\nYou can re-register to update."
                )
            else:
                self.info_label.config(
                    text=f"Selected: {self.selected_student} (ID: {self.selected_student_id})",
                    fg='#2ecc71'
                )
            
            self.start_camera_btn.config(state=tk.NORMAL)
    #i think this mehtod don't do strong face recognition 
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
        
        self.update_camera()
    
    def update_camera(self):
        """Update camera feed"""
        if self.camera_active and self.camera_manager:
            ret, frame = self.camera_manager.read_frame()
            if ret:
                # Detect faces using SimpleFaceDetector
                faces = self.face_detector.detect_faces(frame)
                
                # Draw rectangles around faces
                for (x, y, w, h) in faces:
                    cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                    cv2.putText(frame, "Face Detected", (x, y - 10),
                              cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                
                # Convert to PhotoImage
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame = cv2.resize(frame, (480, 360))
                img = Image.fromarray(frame)
                imgtk = ImageTk.PhotoImage(image=img)
                
                self.camera_frame.imgtk = imgtk
                self.camera_frame.configure(image=imgtk)
            
            self.window.after(10, self.update_camera)
    
    def capture_and_register(self):
        """Capture face and register"""
        if not self.camera_manager:
            messagebox.showerror("Error", "Camera not initialized")
            return
        
        ret, frame = self.camera_manager.read_frame()
        if not ret:
            messagebox.showerror("Error", "Could not capture frame")
            return
        
        # Detect faces
        faces = self.face_detector.detect_faces(frame)
        
        if len(faces) == 0:
            messagebox.showwarning("No Face Detected", "No face detected in frame. Please try again.")
            return
        
        if len(faces) > 1:
            messagebox.showwarning("Multiple Faces", "Multiple faces detected. Please ensure only one person is in frame.")
            return
        
        # Extract face region
        (x, y, w, h) = faces[0]
        face_image = frame[y:y+h, x:x+w]
        
        # Save to database
        try:
            self.db.save_face_encoding(
                self.selected_student,
                self.selected_student_id,
                face_image
            )
            
            messagebox.showinfo(
                "Success",
                f"Face registered successfully for {self.selected_student}!"
            )
            
            # Stop camera and close window
            self.stop_camera()
            self.window.destroy()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to register face: {e}")
    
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
    
    def on_closing(self):
        """Handle window closing"""
        self.stop_camera()
        self.window.destroy()
