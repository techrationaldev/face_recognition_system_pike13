import cv2
import numpy as np
import pickle
import os
import face_recognition
import dlib
from typing import List, Tuple, Optional, Dict
from sklearn.metrics.pairwise import cosine_similarity
import json

class EnhancedFaceDetector:
    """Enhanced face detection and recognition using deep learning models"""
    
    def __init__(self, use_gpu=False):
        """
        Initialize enhanced face detector
        Args:
            use_gpu: Whether to use GPU acceleration (requires dlib compiled with CUDA)
        """
        # Face detection models
        self.use_gpu = use_gpu
        
        # Use face_recognition library (built on dlib)
        self.face_locations_model = "hog" if not use_gpu else "cnn"
        
        # Face encodings storage
        self.known_face_encodings = []
        self.known_face_names = []
        self.known_face_ids = []
        self.known_face_metadata = {}
        
        # Recognition thresholds
        self.recognition_threshold = 0.6  # Lower is stricter (0.6 is typical)
        self.high_confidence_threshold = 0.5  # For auto check-in
        
        # Quality check parameters
        self.min_face_size = (150, 150)  # Minimum face size in pixels
        self.max_blur_threshold = 100.0  # Laplacian variance threshold
        self.min_eye_aspect_ratio = 0.2  # For detecting closed eyes
        
        # Anti-spoofing parameters
        self.enable_liveness_detection = True
        self.liveness_history = {}
        
        # Multiple samples per person
        self.max_samples_per_person = 5
        self.face_samples = {}  # student_id: [encoding1, encoding2, ...]
        
    def detect_faces(self, image: np.ndarray, return_landmarks: bool = False) -> List[Tuple]:
        """
        Detect faces in an image using deep learning
        Args:
            image: Input image (BGR format)
            return_landmarks: Whether to return facial landmarks
        Returns:
            List of face locations [(top, right, bottom, left), ...]
        """
        # Convert BGR to RGB
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # Detect faces
        face_locations = face_recognition.face_locations(
            rgb_image, 
            model=self.face_locations_model
        )
        
        if return_landmarks:
            face_landmarks = face_recognition.face_landmarks(rgb_image, face_locations)
            return face_locations, face_landmarks
        
        return face_locations
    
    def extract_face_encoding(self, image: np.ndarray, face_location: Tuple = None) -> Optional[np.ndarray]:
        """
        Extract 128-dimensional face encoding using deep neural network
        Args:
            image: Input image (BGR format)
            face_location: Pre-detected face location (top, right, bottom, left)
        Returns:
            128-dimensional face encoding or None if no face found
        """
        # Convert BGR to RGB
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # Get face location if not provided
        if face_location is None:
            face_locations = self.detect_faces(image)
            if len(face_locations) == 0:
                return None
            face_location = face_locations[0]
        
        # Extract face encoding
        face_encodings = face_recognition.face_encodings(
            rgb_image, 
            known_face_locations=[face_location]
        )
        
        if len(face_encodings) > 0:
            return face_encodings[0]
        return None
    
    def check_face_quality(self, image: np.ndarray, face_location: Tuple) -> Dict[str, any]:
        """
        Check face quality metrics
        Args:
            image: Input image (BGR format)
            face_location: Face location (top, right, bottom, left)
        Returns:
            Dictionary with quality metrics
        """
        top, right, bottom, left = face_location
        face_roi = image[top:bottom, left:right]
        
        quality_metrics = {
            'size_ok': True,
            'blur_ok': True,
            'eyes_open': True,
            'pose_ok': True,
            'lighting_ok': True,
            'overall_quality': 1.0
        }
        
        # Check face size
        face_width = right - left
        face_height = bottom - top
        if face_width < self.min_face_size[0] or face_height < self.min_face_size[1]:
            quality_metrics['size_ok'] = False
            quality_metrics['overall_quality'] *= 0.5
        
        # Check blur using Laplacian variance
        gray_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)
        blur_score = cv2.Laplacian(gray_face, cv2.CV_64F).var()
        if blur_score < self.max_blur_threshold:
            quality_metrics['blur_ok'] = False
            quality_metrics['overall_quality'] *= 0.7
        
        # Check lighting (histogram spread)
        hist = cv2.calcHist([gray_face], [0], None, [256], [0, 256])
        hist_std = np.std(hist)
        if hist_std < 500:  # Too uniform (bad lighting)
            quality_metrics['lighting_ok'] = False
            quality_metrics['overall_quality'] *= 0.8
        
        # Get face landmarks for eye and pose detection
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        face_landmarks = face_recognition.face_landmarks(rgb_image, [face_location])
        
        if face_landmarks:
            landmarks = face_landmarks[0]
            
            # Check if eyes are open
            if 'left_eye' in landmarks and 'right_eye' in landmarks:
                left_eye = np.array(landmarks['left_eye'])
                right_eye = np.array(landmarks['right_eye'])
                
                # Calculate eye aspect ratio
                left_ear = self._calculate_eye_aspect_ratio(left_eye)
                right_ear = self._calculate_eye_aspect_ratio(right_eye)
                avg_ear = (left_ear + right_ear) / 2.0
                
                if avg_ear < self.min_eye_aspect_ratio:
                    quality_metrics['eyes_open'] = False
                    quality_metrics['overall_quality'] *= 0.6
            
            # Check face pose (frontal vs profile)
            if 'nose_tip' in landmarks and 'nose_bridge' in landmarks:
                nose_tip = np.array(landmarks['nose_tip'][2])  # Middle of nose tip
                nose_bridge = np.array(landmarks['nose_bridge'][0])  # Top of nose
                
                # Calculate nose angle
                nose_vector = nose_tip - nose_bridge
                nose_angle = np.abs(np.arctan2(nose_vector[0], nose_vector[1]))
                
                if nose_angle > 0.5:  # Not frontal
                    quality_metrics['pose_ok'] = False
                    quality_metrics['overall_quality'] *= 0.7
        
        return quality_metrics
    
    def _calculate_eye_aspect_ratio(self, eye_points: np.ndarray) -> float:
        """Calculate eye aspect ratio for blink detection"""
        if len(eye_points) < 6:
            return 0.3  # Default value if not enough points
        
        # Compute distances between vertical eye landmarks
        A = np.linalg.norm(eye_points[1] - eye_points[5])
        B = np.linalg.norm(eye_points[2] - eye_points[4])
        
        # Compute distance between horizontal eye landmarks
        C = np.linalg.norm(eye_points[0] - eye_points[3])
        
        # Compute eye aspect ratio
        ear = (A + B) / (2.0 * C) if C != 0 else 0
        return ear
    
    def detect_liveness(self, frames: List[np.ndarray]) -> bool:
        """
        Simple liveness detection based on motion and blink detection
        Args:
            frames: List of consecutive frames (at least 5)
        Returns:
            True if live face detected, False if potential spoof
        """
        if len(frames) < 5:
            return True  # Not enough frames, assume live
        
        blink_detected = False
        motion_detected = False
        
        # Track eye aspect ratios across frames
        ear_values = []
        face_positions = []
        
        for frame in frames:
            face_locations = self.detect_faces(frame)
            if len(face_locations) > 0:
                face_location = face_locations[0]
                face_positions.append(face_location)
                
                # Get eye aspect ratio
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                face_landmarks = face_recognition.face_landmarks(rgb_frame, [face_location])
                
                if face_landmarks and 'left_eye' in face_landmarks[0]:
                    left_eye = np.array(face_landmarks[0]['left_eye'])
                    right_eye = np.array(face_landmarks[0]['right_eye'])
                    
                    left_ear = self._calculate_eye_aspect_ratio(left_eye)
                    right_ear = self._calculate_eye_aspect_ratio(right_eye)
                    avg_ear = (left_ear + right_ear) / 2.0
                    ear_values.append(avg_ear)
        
        # Check for blink (significant drop in EAR)
        if len(ear_values) >= 3:
            ear_diff = np.diff(ear_values)
            if np.min(ear_diff) < -0.05 and np.max(ear_diff) > 0.05:
                blink_detected = True
        
        # Check for face motion
        if len(face_positions) >= 2:
            position_changes = []
            for i in range(1, len(face_positions)):
                prev = face_positions[i-1]
                curr = face_positions[i]
                
                # Calculate center point movement
                prev_center = ((prev[0] + prev[2]) / 2, (prev[1] + prev[3]) / 2)
                curr_center = ((curr[0] + curr[2]) / 2, (curr[1] + curr[3]) / 2)
                
                distance = np.sqrt((curr_center[0] - prev_center[0])**2 + 
                                 (curr_center[1] - prev_center[1])**2)
                position_changes.append(distance)
            
            # Some motion but not too much (indicates natural movement)
            avg_motion = np.mean(position_changes)
            if 2 < avg_motion < 20:
                motion_detected = True
        
        return blink_detected or motion_detected
    
    def add_known_face(self, student_id: int, student_name: str, 
                      face_image: np.ndarray, metadata: Dict = None) -> bool:
        """
        Add a known face to the recognition database
        Args:
            student_id: Student ID
            student_name: Student name
            face_image: Face image (BGR format)
            metadata: Additional metadata
        Returns:
            True if successfully added, False otherwise
        """
        # Extract face encoding
        encoding = self.extract_face_encoding(face_image)
        if encoding is None:
            return False
        
        # Store multiple samples per person
        if student_id not in self.face_samples:
            self.face_samples[student_id] = []
        
        # Add new sample (limit to max_samples_per_person)
        self.face_samples[student_id].append(encoding)
        if len(self.face_samples[student_id]) > self.max_samples_per_person:
            # Keep only the most recent samples
            self.face_samples[student_id] = self.face_samples[student_id][-self.max_samples_per_person:]
        
        # Update main recognition arrays
        # Use average encoding for recognition
        avg_encoding = np.mean(self.face_samples[student_id], axis=0)
        
        # Check if student already exists
        if student_id in self.known_face_ids:
            idx = self.known_face_ids.index(student_id)
            self.known_face_encodings[idx] = avg_encoding
            self.known_face_names[idx] = student_name
            if metadata:
                self.known_face_metadata[student_id] = metadata
        else:
            self.known_face_encodings.append(avg_encoding)
            self.known_face_names.append(student_name)
            self.known_face_ids.append(student_id)
            if metadata:
                self.known_face_metadata[student_id] = metadata
        
        return True
    
    def recognize_face(self, face_image: np.ndarray, 
                       face_location: Tuple = None) -> Tuple[Optional[int], Optional[str], float]:
        """
        Recognize a face using deep learning
        Args:
            face_image: Face image (BGR format)
            face_location: Pre-detected face location
        Returns:
            (student_id, student_name, confidence) or (None, None, 0.0)
        """
        if len(self.known_face_encodings) == 0:
            return None, None, 0.0
        
        # Extract face encoding
        unknown_encoding = self.extract_face_encoding(face_image, face_location)
        if unknown_encoding is None:
            return None, None, 0.0
        
        # Compare with known faces
        face_distances = face_recognition.face_distance(
            self.known_face_encodings, 
            unknown_encoding
        )
        
        # Find best match
        best_match_index = np.argmin(face_distances)
        best_distance = face_distances[best_match_index]
        
        # Convert distance to confidence (0-100%)
        # Distance of 0 = 100% confidence, distance of 1 = 0% confidence
        confidence = max(0, min(100, (1 - best_distance) * 100))
        
        # Check if match is good enough
        if best_distance < self.recognition_threshold:
            student_id = self.known_face_ids[best_match_index]
            student_name = self.known_face_names[best_match_index]
            return student_id, student_name, confidence
        
        return None, None, confidence
    
    def recognize_with_voting(self, face_image: np.ndarray, 
                            face_location: Tuple = None) -> Tuple[Optional[int], Optional[str], float]:
        """
        Recognize face using voting from multiple samples
        More robust than single-sample recognition
        """
        if len(self.face_samples) == 0:
            return None, None, 0.0
        
        # Extract face encoding
        unknown_encoding = self.extract_face_encoding(face_image, face_location)
        if unknown_encoding is None:
            return None, None, 0.0
        
        # Vote from all samples
        votes = {}
        confidences = {}
        
        for student_id, samples in self.face_samples.items():
            distances = []
            for sample_encoding in samples:
                distance = face_recognition.face_distance([sample_encoding], unknown_encoding)[0]
                distances.append(distance)
            
            # Use minimum distance (best match among samples)
            min_distance = min(distances)
            avg_distance = np.mean(distances)
            
            # Weight by both minimum and average
            weighted_distance = 0.7 * min_distance + 0.3 * avg_distance
            
            if weighted_distance < self.recognition_threshold:
                votes[student_id] = votes.get(student_id, 0) + 1
                confidence = max(0, min(100, (1 - weighted_distance) * 100))
                
                if student_id not in confidences or confidence > confidences[student_id]:
                    confidences[student_id] = confidence
        
        # Get student with most votes
        if votes:
            best_student_id = max(votes, key=votes.get)
            idx = self.known_face_ids.index(best_student_id)
            return best_student_id, self.known_face_names[idx], confidences[best_student_id]
        
        return None, None, 0.0
    
    def save_model(self, filepath: str) -> bool:
        """Save face recognition model and encodings"""
        try:
            model_data = {
                'encodings': self.known_face_encodings,
                'names': self.known_face_names,
                'ids': self.known_face_ids,
                'metadata': self.known_face_metadata,
                'samples': self.face_samples,
                'thresholds': {
                    'recognition': self.recognition_threshold,
                    'high_confidence': self.high_confidence_threshold
                }
            }
            
            with open(filepath, 'wb') as f:
                pickle.dump(model_data, f)
            
            return True
        except Exception as e:
            print(f"Error saving model: {e}")
            return False
    
    def load_model(self, filepath: str) -> bool:
        """Load face recognition model and encodings"""
        if not os.path.exists(filepath):
            return False
        
        try:
            with open(filepath, 'rb') as f:
                model_data = pickle.load(f)
            
            self.known_face_encodings = model_data.get('encodings', [])
            self.known_face_names = model_data.get('names', [])
            self.known_face_ids = model_data.get('ids', [])
            self.known_face_metadata = model_data.get('metadata', {})
            self.face_samples = model_data.get('samples', {})
            
            thresholds = model_data.get('thresholds', {})
            self.recognition_threshold = thresholds.get('recognition', 0.6)
            self.high_confidence_threshold = thresholds.get('high_confidence', 0.5)
            
            return True
        except Exception as e:
            print(f"Error loading model: {e}")
            return False
