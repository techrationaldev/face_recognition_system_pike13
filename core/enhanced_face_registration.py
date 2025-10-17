import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import numpy as np
import os
import sys
from PIL import Image, ImageTk
from datetime import datetime
import threading
import queue

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'config'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'utils'))

from enhanced_face_detector import EnhancedFaceDetector
from camera_config import CAMERA_SOURCE, CAMERA_TYPE
from camera_manager import CameraManager
from ui_theme import COLORS, FONTS, ICONS, get_font, create_rounded_button, apply_button_style

class EnhancedFaceRegistration:
    def __init__(self, window, students, db):
        self.window = window
        self.students = students
        self.db = db
        
        self.window.title("Enhanced Face Registration")
        self.window.geometry("1100x900")
        self.window.configure(bg=COLORS['bg_primary'])
        
        self.selected_student = None
        self.selected_student_id = None
        self.camera_active = False
        self.camera_manager = None
        
        # Enhanced face detector
        self.face_detector = EnhancedFaceDetector(use_gpu=False)
        
        # Multiple face samples collection
        self.collected_samples = []
        self.max_samples = 5
        self.min_samples = 3
        
        # Quality check settings
        self.enforce_quality = True
        self.min_quality_score = 0.7
        
        # Liveness detection
        self.liveness_frames = []
        self.liveness_check_enabled = True
        
        # UI elements
        self.quality_indicators = {}
        self.sample_frames = []
        
        self.create_ui()
    
    def create_ui(self):
        """Create enhanced registration UI"""
        # Title
        title_frame = tk.Frame(self.window, bg='#2c3e50')
        title_frame.pack(fill=tk.X)
        
        title_label = tk.Label(
            title_frame,
            text="🔒 Enhanced Face Registration System",
            font=('Arial', 20, 'bold'),
            bg='#2c3e50',
            fg='white'
        )
        title_label.pack(pady=15)
        
        # Main container
        main_container = tk.Frame(self.window, bg=COLORS['bg_primary'])
        main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # Left panel - Student selection and info
        left_panel = tk.Frame(main_container, bg=COLORS['bg_secondary'], relief=tk.RAISED, bd=1)
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, padx=(0, 10))
        
        # Search frame
        search_frame = tk.Frame(left_panel, bg=COLORS['bg_secondary'])
        search_frame.pack(pady=10, padx=10, fill=tk.X)
        
        search_label = tk.Label(
            search_frame,
            text="🔍 Search Student:",
            font=('Arial', 12, 'bold'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_primary']
        )
        search_label.pack(anchor=tk.W)
        
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self.filter_students)
        
        search_entry = tk.Entry(
            search_frame,
            textvariable=self.search_var,
            font=('Arial', 11),
            width=30
        )
        search_entry.pack(fill=tk.X, pady=5)
        
        # Student list
        list_frame = tk.Frame(left_panel, bg=COLORS['bg_secondary'])
        list_frame.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)
        
        list_label = tk.Label(
            list_frame,
            text="📋 Select Student:",
            font=('Arial', 12, 'bold'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_primary']
        )
        list_label.pack(anchor=tk.W)
        
        # Scrollbar and listbox
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.student_listbox = tk.Listbox(
            list_frame,
            font=('Arial', 11),
            height=10,
            yscrollcommand=scrollbar.set,
            bg='white',
            selectbackground='#3498db',
            selectforeground='white'
        )
        self.student_listbox.pack(fill=tk.BOTH, expand=True, pady=5)
        scrollbar.config(command=self.student_listbox.yview)
        
        self.student_listbox.bind('<<ListboxSelect>>', self.on_student_select)
        
        # Populate student list
        self.populate_student_list()
        
        # Selected student info
        info_frame = tk.Frame(left_panel, bg=COLORS['bg_tertiary'], relief=tk.SUNKEN, bd=1)
        info_frame.pack(pady=10, padx=10, fill=tk.X)
        
        self.info_label = tk.Label(
            info_frame,
            text="ℹ️ No student selected",
            font=('Arial', 11, 'bold'),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_secondary']
        )
        self.info_label.pack(pady=10)
        
        # Registration status
        self.status_label = tk.Label(
            info_frame,
            text="",
            font=('Arial', 10),
            bg=COLORS['bg_tertiary'],
            fg=COLORS['text_secondary']
        )
        self.status_label.pack(pady=5)
        
        # Right panel - Camera and quality checks
        right_panel = tk.Frame(main_container, bg=COLORS['bg_secondary'], relief=tk.RAISED, bd=1)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # Control buttons
        button_frame = tk.Frame(right_panel, bg=COLORS['bg_secondary'])
        button_frame.pack(pady=10)
        
        self.start_camera_btn = tk.Button(
            button_frame,
            text="📷 Start Camera",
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
            text="📸 Capture Sample",
            font=('Arial', 12, 'bold'),
            bg='#27ae60',
            fg='white',
            width=15,
            command=self.capture_sample,
            state=tk.DISABLED
        )
        self.capture_btn.pack(side=tk.LEFT, padx=5)
        
        self.register_btn = tk.Button(
            button_frame,
            text="✅ Register Face",
            font=('Arial', 12, 'bold'),
            bg='#2ecc71',
            fg='white',
            width=15,
            command=self.register_face,
            state=tk.DISABLED
        )
        self.register_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_camera_btn = tk.Button(
            button_frame,
            text="⏹️ Stop Camera",
            font=('Arial', 12, 'bold'),
            bg='#e74c3c',
            fg='white',
            width=15,
            command=self.stop_camera,
            state=tk.DISABLED
        )
        self.stop_camera_btn.pack(side=tk.LEFT, padx=5)
        
        # Quality indicators frame
        quality_frame = tk.LabelFrame(
            right_panel,
            text="📊 Face Quality Checks",
            font=('Arial', 12, 'bold'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_primary']
        )
        quality_frame.pack(pady=10, padx=10, fill=tk.X)
        
        # Create quality indicators
        quality_items = [
            ('size', '📏 Face Size'),
            ('blur', '🔍 Image Clarity'),
            ('eyes', '👁️ Eyes Open'),
            ('pose', '🎯 Face Position'),
            ('lighting', '💡 Lighting'),
            ('liveness', '🔴 Liveness')
        ]
        
        for key, label in quality_items:
            indicator_frame = tk.Frame(quality_frame, bg=COLORS['bg_secondary'])
            indicator_frame.pack(fill=tk.X, padx=10, pady=2)
            
            label_widget = tk.Label(
                indicator_frame,
                text=label,
                font=('Arial', 10),
                bg=COLORS['bg_secondary'],
                fg=COLORS['text_primary'],
                width=15,
                anchor=tk.W
            )
            label_widget.pack(side=tk.LEFT)
            
            status_widget = tk.Label(
                indicator_frame,
                text="⏸️ Waiting",
                font=('Arial', 10),
                bg=COLORS['bg_secondary'],
                fg='gray',
                width=15
            )
            status_widget.pack(side=tk.LEFT, padx=10)
            
            self.quality_indicators[key] = status_widget
        
        # Camera frame
        camera_container = tk.Frame(right_panel, bg=COLORS['bg_secondary'])
        camera_container.pack(pady=10, padx=10, fill=tk.BOTH, expand=True)
        
        self.camera_frame = tk.Label(
            camera_container,
            bg='black',
            width=640,
            height=480,
            relief=tk.SUNKEN,
            bd=2
        )
        self.camera_frame.pack()
        
        # Sample collection frame
        samples_frame = tk.LabelFrame(
            right_panel,
            text=f"📸 Collected Samples (Min: {self.min_samples}, Max: {self.max_samples})",
            font=('Arial', 11, 'bold'),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_primary']
        )
        samples_frame.pack(pady=10, padx=10, fill=tk.X)
        
        self.samples_container = tk.Frame(samples_frame, bg=COLORS['bg_secondary'])
        self.samples_container.pack(pady=10)
        
        # Progress label
        self.progress_label = tk.Label(
            right_panel,
            text=f"Samples: 0/{self.min_samples} minimum",
            font=('Arial', 11),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_primary']
        )
        self.progress_label.pack(pady=5)
        
        # Instructions
        instructions_text = (
            "📝 Instructions:\n"
            "1. Select a student from the list\n"
            "2. Start the camera and ensure good lighting\n"
            "3. Look directly at the camera\n"
            "4. Capture multiple samples with slight variations\n"
            "5. Blink naturally for liveness detection\n"
            "6. Register when minimum samples collected"
        )
        
        instructions_label = tk.Label(
            right_panel,
            text=instructions_text,
            font=('Arial', 10),
            bg=COLORS['bg_secondary'],
            fg=COLORS['text_secondary'],
            justify=tk.LEFT
        )
        instructions_label.pack(pady=10, padx=10, anchor=tk.W)
        
        # Close window handler
        self.window.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def populate_student_list(self, filter_text=""):
        """Populate student listbox"""
        self.student_listbox.delete(0, tk.END)
        
        # Sort students by name
        sorted_students = sorted(self.students.items(), key=lambda x: x[1])
        
        for student_id, name in sorted_students:
            if filter_text.lower() in name.lower():
                # Check if already registered
                status = " ✅" if self.db.is_student_registered(student_id) else " ⭕"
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
            parts = selected_text.replace(" ✅", "").replace(" ⭕", "").split(" (ID: ")
            self.selected_student = parts[0]
            self.selected_student_id = int(parts[1].split(")")[0])
            
            # Reset samples
            self.collected_samples = []
            self.update_sample_display()
            
            # Check if already registered
            if self.db.is_student_registered(self.selected_student_id):
                self.info_label.config(
                    text=f"⚠️ {self.selected_student} - Already Registered",
                    fg='#e67e22'
                )
                self.status_label.config(
                    text="You can re-register to update face data",
                    fg='#e67e22'
                )
            else:
                self.info_label.config(
                    text=f"✅ Selected: {self.selected_student}",
                    fg='#27ae60'
                )
                self.status_label.config(
                    text=f"ID: {self.selected_student_id}",
                    fg=COLORS['text_secondary']
                )
            
            self.start_camera_btn.config(state=tk.NORMAL)
    
    def start_camera(self):
        """Start camera feed with quality checks"""
        print(f"Initializing enhanced camera system...")
        
        self.camera_manager = CameraManager()
        
        if not self.camera_manager.connect():
            messagebox.showerror("Camera Error", "Could not connect to camera")
            self.camera_manager = None
            return
        
        print(f"✓ Camera connected successfully")
        self.camera_active = True
        self.liveness_frames = []
        
        self.start_camera_btn.config(state=tk.DISABLED)
        self.capture_btn.config(state=tk.NORMAL)
        self.stop_camera_btn.config(state=tk.NORMAL)
        
        self.update_camera()
    
    def update_camera(self):
        """Update camera feed with enhanced face detection and quality checks"""
        if self.camera_active and self.camera_manager:
            ret, frame = self.camera_manager.read_frame()
            if ret:
                # Store frame for liveness detection
                if len(self.liveness_frames) >= 10:
                    self.liveness_frames.pop(0)
                self.liveness_frames.append(frame.copy())
                
                # Detect faces with landmarks
                face_locations = self.face_detector.detect_faces(frame)
                
                # Process each detected face
                for face_location in face_locations:
                    top, right, bottom, left = face_location
                    
                    # Check face quality
                    quality_metrics = self.face_detector.check_face_quality(frame, face_location)
                    
                    # Update quality indicators
                    self.update_quality_indicators(quality_metrics)
                    
                    # Determine rectangle color based on quality
                    if quality_metrics['overall_quality'] >= self.min_quality_score:
                        color = (0, 255, 0)  # Green - good quality
                        quality_text = f"Quality: {quality_metrics['overall_quality']:.0%}"
                    else:
                        color = (0, 165, 255)  # Orange - poor quality
                        issues = []
                        if not quality_metrics['size_ok']:
                            issues.append("Too far")
                        if not quality_metrics['blur_ok']:
                            issues.append("Blurry")
                        if not quality_metrics['eyes_open']:
                            issues.append("Eyes closed")
                        if not quality_metrics['pose_ok']:
                            issues.append("Turn face")
                        if not quality_metrics['lighting_ok']:
                            issues.append("Poor lighting")
                        quality_text = ", ".join(issues) if issues else "Low quality"
                    
                    # Draw rectangle and quality info
                    cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
                    
                    # Draw quality text background
                    text_size = cv2.getTextSize(quality_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)[0]
                    cv2.rectangle(frame, (left, top - 25), (left + text_size[0] + 10, top), color, -1)
                    cv2.putText(frame, quality_text, (left + 5, top - 8),
                              cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
                    
                    # Check liveness if enough frames
                    if self.liveness_check_enabled and len(self.liveness_frames) >= 5:
                        is_live = self.face_detector.detect_liveness(self.liveness_frames[-5:])
                        self.update_liveness_indicator(is_live)
                
                # Convert to PhotoImage
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame = cv2.resize(frame, (640, 480))
                img = Image.fromarray(frame)
                imgtk = ImageTk.PhotoImage(image=img)
                
                self.camera_frame.imgtk = imgtk
                self.camera_frame.configure(image=imgtk)
            
            self.window.after(30, self.update_camera)
    
    def update_quality_indicators(self, metrics):
        """Update quality indicator UI"""
        indicators = {
            'size': ('size_ok', '✅ Good', '❌ Too Small'),
            'blur': ('blur_ok', '✅ Clear', '❌ Blurry'),
            'eyes': ('eyes_open', '✅ Open', '❌ Closed'),
            'pose': ('pose_ok', '✅ Frontal', '❌ Turn Face'),
            'lighting': ('lighting_ok', '✅ Good', '❌ Poor')
        }
        
        for key, (metric_key, good_text, bad_text) in indicators.items():
            if key in self.quality_indicators:
                if metrics[metric_key]:
                    self.quality_indicators[key].config(text=good_text, fg='green')
                else:
                    self.quality_indicators[key].config(text=bad_text, fg='red')
    
    def update_liveness_indicator(self, is_live):
        """Update liveness detection indicator"""
        if 'liveness' in self.quality_indicators:
            if is_live:
                self.quality_indicators['liveness'].config(
                    text='✅ Live Face', 
                    fg='green'
                )
            else:
                self.quality_indicators['liveness'].config(
                    text='⚠️ Check Failed', 
                    fg='orange'
                )
    
    def capture_sample(self):
        """Capture a face sample with quality checks"""
        if not self.camera_manager:
            messagebox.showerror("Error", "Camera not initialized")
            return
        
        ret, frame = self.camera_manager.read_frame()
        if not ret:
            messagebox.showerror("Error", "Could not capture frame")
            return
        
        # Detect faces
        face_locations = self.face_detector.detect_faces(frame)
        
        if len(face_locations) == 0:
            messagebox.showwarning("No Face", "No face detected. Please try again.")
            return
        
        if len(face_locations) > 1:
            messagebox.showwarning("Multiple Faces", "Multiple faces detected. Please ensure only one person is in frame.")
            return
        
        face_location = face_locations[0]
        
        # Check quality
        quality_metrics = self.face_detector.check_face_quality(frame, face_location)
        
        if self.enforce_quality and quality_metrics['overall_quality'] < self.min_quality_score:
            issues = []
            if not quality_metrics['size_ok']:
                issues.append("Move closer to camera")
            if not quality_metrics['blur_ok']:
                issues.append("Hold still for clear image")
            if not quality_metrics['eyes_open']:
                issues.append("Keep eyes open")
            if not quality_metrics['pose_ok']:
                issues.append("Look directly at camera")
            if not quality_metrics['lighting_ok']:
                issues.append("Improve lighting")
            
            message = "Face quality too low:\n" + "\n".join(f"• {issue}" for issue in issues)
            messagebox.showwarning("Quality Check Failed", message)
            return
        
        # Check liveness
        if self.liveness_check_enabled and len(self.liveness_frames) >= 5:
            is_live = self.face_detector.detect_liveness(self.liveness_frames[-5:])
            if not is_live:
                response = messagebox.askyesno(
                    "Liveness Check",
                    "Liveness detection uncertain.\nPlease blink and move slightly.\n\nContinue anyway?"
                )
                if not response:
                    return
        
        # Extract face region
        top, right, bottom, left = face_location
        face_image = frame[top:bottom, left:right]
        
        # Add to collected samples
        self.collected_samples.append({
            'image': face_image,
            'frame': frame,
            'location': face_location,
            'quality': quality_metrics['overall_quality'],
            'timestamp': datetime.now()
        })
        
        # Limit samples
        if len(self.collected_samples) > self.max_samples:
            self.collected_samples.pop(0)
        
        # Update display
        self.update_sample_display()
        
        # Enable register button if enough samples
        if len(self.collected_samples) >= self.min_samples:
            self.register_btn.config(state=tk.NORMAL)
            messagebox.showinfo(
                "Sample Captured",
                f"Sample {len(self.collected_samples)} captured successfully!\n"
                f"You can register now or capture more samples for better accuracy."
            )
        else:
            remaining = self.min_samples - len(self.collected_samples)
            messagebox.showinfo(
                "Sample Captured",
                f"Sample {len(self.collected_samples)} captured!\n"
                f"Please capture {remaining} more sample(s)."
            )
    
    def update_sample_display(self):
        """Update the display of collected samples"""
        # Clear existing sample frames
        for widget in self.samples_container.winfo_children():
            widget.destroy()
        
        # Display collected samples
        for i, sample in enumerate(self.collected_samples):
            sample_frame = tk.Frame(self.samples_container, bg='white', relief=tk.RAISED, bd=1)
            sample_frame.pack(side=tk.LEFT, padx=5)
            
            # Resize and display face image
            face_img = cv2.cvtColor(sample['image'], cv2.COLOR_BGR2RGB)
            face_img = cv2.resize(face_img, (80, 80))
            img = Image.fromarray(face_img)
            imgtk = ImageTk.PhotoImage(image=img)
            
            img_label = tk.Label(sample_frame, image=imgtk)
            img_label.image = imgtk  # Keep reference
            img_label.pack(padx=2, pady=2)
            
            # Quality label
            quality_label = tk.Label(
                sample_frame,
                text=f"{sample['quality']:.0%}",
                font=('Arial', 9),
                bg='white'
            )
            quality_label.pack()
        
        # Update progress label
        self.progress_label.config(
            text=f"Samples: {len(self.collected_samples)}/{self.min_samples} minimum"
        )
    
    def register_face(self):
        """Register face with multiple samples"""
        if len(self.collected_samples) < self.min_samples:
            messagebox.showwarning(
                "Insufficient Samples",
                f"Please capture at least {self.min_samples} samples."
            )
            return
        
        try:
            # Add each sample to the face detector
            for sample in self.collected_samples:
                success = self.face_detector.add_known_face(
                    self.selected_student_id,
                    self.selected_student,
                    sample['frame'],
                    metadata={
                        'quality': sample['quality'],
                        'timestamp': sample['timestamp'].isoformat()
                    }
                )
                
                if not success:
                    print(f"Warning: Failed to add sample to detector")
            
            # Save the best quality sample to database
            best_sample = max(self.collected_samples, key=lambda x: x['quality'])
            
            # Save to database
            self.db.save_face_encoding(
                self.selected_student,
                self.selected_student_id,
                best_sample['image']
            )
            
            # Save the enhanced model
            model_path = os.path.join(
                os.path.dirname(__file__), 
                '..', 
                'models',
                'enhanced_face_model.pkl'
            )
            
            os.makedirs(os.path.dirname(model_path), exist_ok=True)
            self.face_detector.save_model(model_path)
            
            messagebox.showinfo(
                "Registration Successful",
                f"✅ Face registered successfully for {self.selected_student}!\n\n"
                f"• Samples collected: {len(self.collected_samples)}\n"
                f"• Best quality: {best_sample['quality']:.0%}\n"
                f"• Enhanced model saved"
            )
            
            # Stop camera and close window
            self.stop_camera()
            self.window.destroy()
            
        except Exception as e:
            messagebox.showerror("Registration Error", f"Failed to register face: {e}")
    
    def stop_camera(self):
        """Stop camera feed"""
        self.camera_active = False
        if self.camera_manager:
            self.camera_manager.release()
            self.camera_manager = None
        
        self.start_camera_btn.config(state=tk.NORMAL if self.selected_student else tk.DISABLED)
        self.capture_btn.config(state=tk.DISABLED)
        self.stop_camera_btn.config(state=tk.DISABLED)
        
        # Clear camera frame
        self.camera_frame.configure(image='')
        
        # Reset quality indicators
        for indicator in self.quality_indicators.values():
            indicator.config(text="⏸️ Waiting", fg='gray')
    
    def on_closing(self):
        """Handle window closing"""
        self.stop_camera()
        self.window.destroy()
