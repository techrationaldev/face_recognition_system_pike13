import cv2
import numpy as np
import pickle
import os
import sys

# Import face module from opencv-contrib
try:
    from cv2 import face as cv2_face
except ImportError:
    print("ERROR: cv2.face module not available. Please install opencv-contrib-python")
    print("Run: pip3 uninstall opencv-python opencv-contrib-python")
    print("Then: pip3 install opencv-contrib-python")
    sys.exit(1)

class SimpleFaceDetector:
    """Simple face detection and recognition using OpenCV"""
    
    def __init__(self):
        # Load Haar Cascade for face detection
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        
        # Initialize LBPH face recognizer
        self.recognizer = cv2_face.LBPHFaceRecognizer_create()
        self.trained = False
        self.label_map = {}  # Maps label IDs to student info
    
    def create_recognizer(self):
        """Create and return a new LBPH face recognizer"""
        return cv2_face.LBPHFaceRecognizer_create()
        
    def detect_faces(self, image):
        """Detect faces in an image"""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(30, 30)
        )
        return faces
    
    def extract_face_features(self, image, face_rect):
        """Extract face region for training/recognition"""
        x, y, w, h = face_rect
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        face = gray[y:y+h, x:x+w]
        face = cv2.resize(face, (200, 200))
        return face
    
    def train(self, face_data):
        """
        Train the recognizer with face data
        face_data: dict with student_id as key and dict containing 'face_image' and 'info'
        """
        if not face_data:
            return False
        
        faces = []
        labels = []
        self.label_map = {}
        
        for idx, (student_id, data) in enumerate(face_data.items()):
            faces.append(data['face_image'])
            labels.append(idx)
            self.label_map[idx] = {
                'student_id': student_id,
                'name': data['name']
            }
        
        self.recognizer.train(faces, np.array(labels))
        self.trained = True
        return True
    
    def recognize(self, face_image):
        """
        Recognize a face
        Returns: (student_id, name, confidence) or (None, None, 0)
        """
        if not self.trained:
            return None, None, 0
        
        label, confidence = self.recognizer.predict(face_image)
        
        # Lower confidence value means better match (distance)
        # Threshold: accept if confidence < 70
        if confidence < 70:
            student_info = self.label_map.get(label)
            if student_info:
                # Convert confidence to percentage (inverse)
                confidence_pct = max(0, 100 - confidence)
                return student_info['student_id'], student_info['name'], confidence_pct
        
        return None, None, 0
    
    def save_model(self, filepath):
        """Save trained model and label map"""
        if not self.trained:
            return False
        
        # Save recognizer model
        model_file = filepath.replace('.pkl', '_model.yml')
        self.recognizer.save(model_file)
        
        # Save label map
        with open(filepath, 'wb') as f:
            pickle.dump(self.label_map, f)
        
        return True
    
    def load_model(self, filepath):
        """Load trained model and label map"""
        model_file = filepath.replace('.pkl', '_model.yml')
        
        if not os.path.exists(model_file) or not os.path.exists(filepath):
            return False
        
        try:
            self.recognizer.read(model_file)
            with open(filepath, 'rb') as f:
                self.label_map = pickle.load(f)
            self.trained = True
            return True
        except Exception as e:
            print(f"Error loading model: {e}")
            return False
