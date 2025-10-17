"""
Face Recognition Manager - Unified interface for both basic and enhanced recognition systems
Allows easy switching between implementations
"""

import os
import sys
import json
from typing import Optional, Tuple, Dict, Any
import numpy as np

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

class FaceRecognitionManager:
    """Manager class to handle both basic and enhanced face recognition systems"""
    
    def __init__(self, use_enhanced: bool = True, config: Dict[str, Any] = None):
        """
        Initialize face recognition manager
        
        Args:
            use_enhanced: If True, use enhanced deep learning system. If False, use basic LBPH
            config: Optional configuration dictionary
        """
        self.use_enhanced = use_enhanced
        self.config = config or {}
        self.detector = None
        self.is_initialized = False
        
        # Try to initialize the selected system
        self._initialize_system()
    
    def _initialize_system(self):
        """Initialize the selected face recognition system"""
        if self.use_enhanced:
            try:
                # Try to import enhanced system
                from enhanced_face_detector import EnhancedFaceDetector
                
                use_gpu = self.config.get('use_gpu', False)
                self.detector = EnhancedFaceDetector(use_gpu=use_gpu)
                
                # Apply configuration
                if 'recognition_threshold' in self.config:
                    self.detector.recognition_threshold = self.config['recognition_threshold']
                if 'min_face_size' in self.config:
                    self.detector.min_face_size = self.config['min_face_size']
                if 'enable_liveness' in self.config:
                    self.detector.enable_liveness_detection = self.config['enable_liveness']
                
                self.is_initialized = True
                print("✅ Enhanced face recognition system initialized")
                
            except ImportError as e:
                print(f"⚠️ Enhanced system not available: {e}")
                print("Falling back to basic system...")
                self.use_enhanced = False
                self._initialize_basic_system()
                
        else:
            self._initialize_basic_system()
    
    def _initialize_basic_system(self):
        """Initialize the basic LBPH face recognition system"""
        try:
            from face_detector import SimpleFaceDetector
            
            self.detector = SimpleFaceDetector()
            self.use_enhanced = False
            self.is_initialized = True
            print("✅ Basic face recognition system initialized")
            
        except ImportError as e:
            print(f"❌ Failed to initialize any face recognition system: {e}")
            self.is_initialized = False
    
    def detect_faces(self, image: np.ndarray) -> list:
        """
        Detect faces in an image
        
        Args:
            image: Input image (BGR format)
            
        Returns:
            List of face locations (format depends on system)
        """
        if not self.is_initialized:
            return []
        
        if self.use_enhanced:
            # Enhanced system returns (top, right, bottom, left)
            faces = self.detector.detect_faces(image)
            # Convert to (x, y, w, h) for consistency
            converted = []
            for (top, right, bottom, left) in faces:
                x = left
                y = top
                w = right - left
                h = bottom - top
                converted.append((x, y, w, h))
            return converted
        else:
            # Basic system returns (x, y, w, h)
            return self.detector.detect_faces(image)
    
    def extract_face_encoding(self, image: np.ndarray, face_location: tuple = None) -> Optional[np.ndarray]:
        """
        Extract face encoding/features from an image
        
        Args:
            image: Input image (BGR format)
            face_location: Optional pre-detected face location
            
        Returns:
            Face encoding array or None
        """
        if not self.is_initialized:
            return None
        
        if self.use_enhanced:
            # Convert (x, y, w, h) to (top, right, bottom, left) if needed
            if face_location and len(face_location) == 4:
                x, y, w, h = face_location
                face_location = (y, x + w, y + h, x)
            
            return self.detector.extract_face_encoding(image, face_location)
        else:
            # Basic system - extract face region
            if face_location:
                x, y, w, h = face_location
                face_roi = image[y:y+h, x:x+w]
                return self.detector.extract_face_features(image, face_location)
            return None
    
    def add_known_face(self, student_id: int, student_name: str, 
                      face_image: np.ndarray, metadata: Dict = None) -> bool:
        """
        Add a known face to the recognition database
        
        Args:
            student_id: Student ID
            student_name: Student name
            face_image: Face image or region
            metadata: Optional metadata
            
        Returns:
            Success status
        """
        if not self.is_initialized:
            return False
        
        if self.use_enhanced:
            return self.detector.add_known_face(student_id, student_name, face_image, metadata)
        else:
            # Basic system - need to handle differently
            # Store in face_data format expected by SimpleFaceDetector
            if not hasattr(self.detector, 'face_data'):
                self.detector.face_data = {}
            
            # Convert to grayscale if needed
            import cv2
            if len(face_image.shape) == 3:
                gray_face = cv2.cvtColor(face_image, cv2.COLOR_BGR2GRAY)
            else:
                gray_face = face_image
            
            # Resize to standard size
            gray_face = cv2.resize(gray_face, (200, 200))
            
            self.detector.face_data[student_id] = {
                'face_image': gray_face,
                'name': student_name
            }
            
            # Retrain the model
            return self.detector.train(self.detector.face_data)
    
    def recognize_face(self, face_image: np.ndarray, 
                      face_location: tuple = None) -> Tuple[Optional[int], Optional[str], float]:
        """
        Recognize a face
        
        Args:
            face_image: Face image (BGR format)
            face_location: Optional face location
            
        Returns:
            (student_id, student_name, confidence) or (None, None, 0.0)
        """
        if not self.is_initialized:
            return None, None, 0.0
        
        if self.use_enhanced:
            # Try voting-based recognition first
            if hasattr(self.detector, 'recognize_with_voting'):
                return self.detector.recognize_with_voting(face_image, face_location)
            else:
                return self.detector.recognize_face(face_image, face_location)
        else:
            # Basic system
            # Extract face region if full image provided
            if face_location:
                x, y, w, h = face_location
                face_roi = face_image[y:y+h, x:x+w]
            else:
                face_roi = face_image
            
            # Convert to grayscale
            import cv2
            if len(face_roi.shape) == 3:
                gray_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)
            else:
                gray_face = face_roi
            
            gray_face = cv2.resize(gray_face, (200, 200))
            
            return self.detector.recognize(gray_face)
    
    def check_face_quality(self, image: np.ndarray, face_location: tuple) -> Dict[str, Any]:
        """
        Check face quality metrics
        
        Args:
            image: Input image
            face_location: Face location
            
        Returns:
            Quality metrics dictionary
        """
        if not self.is_initialized:
            return {'overall_quality': 0.0}
        
        if self.use_enhanced:
            # Convert (x, y, w, h) to (top, right, bottom, left)
            if len(face_location) == 4:
                x, y, w, h = face_location
                face_location = (y, x + w, y + h, x)
            
            return self.detector.check_face_quality(image, face_location)
        else:
            # Basic system - simple quality check
            x, y, w, h = face_location
            
            quality = {
                'size_ok': w >= 100 and h >= 100,
                'blur_ok': True,  # Not implemented in basic
                'eyes_open': True,  # Not implemented in basic
                'pose_ok': True,  # Not implemented in basic
                'lighting_ok': True,  # Not implemented in basic
                'overall_quality': 1.0 if (w >= 100 and h >= 100) else 0.5
            }
            
            return quality
    
    def detect_liveness(self, frames: list) -> bool:
        """
        Detect if face is live (not a photo/video)
        
        Args:
            frames: List of consecutive frames
            
        Returns:
            True if live face detected
        """
        if not self.is_initialized:
            return True
        
        if self.use_enhanced and hasattr(self.detector, 'detect_liveness'):
            return self.detector.detect_liveness(frames)
        else:
            # Basic system doesn't have liveness detection
            return True
    
    def save_model(self, filepath: str) -> bool:
        """Save the recognition model"""
        if not self.is_initialized:
            return False
        
        return self.detector.save_model(filepath)
    
    def load_model(self, filepath: str) -> bool:
        """Load a recognition model"""
        if not self.is_initialized:
            return False
        
        return self.detector.load_model(filepath)
    
    def get_system_info(self) -> Dict[str, Any]:
        """Get information about the current system"""
        info = {
            'system_type': 'enhanced' if self.use_enhanced else 'basic',
            'is_initialized': self.is_initialized,
            'capabilities': {
                'deep_learning': self.use_enhanced,
                'quality_checks': self.use_enhanced,
                'liveness_detection': self.use_enhanced,
                'multiple_samples': self.use_enhanced,
                'face_landmarks': self.use_enhanced
            }
        }
        
        if self.use_enhanced and self.is_initialized:
            info['configuration'] = {
                'recognition_threshold': getattr(self.detector, 'recognition_threshold', None),
                'min_face_size': getattr(self.detector, 'min_face_size', None),
                'max_samples_per_person': getattr(self.detector, 'max_samples_per_person', None)
            }
        
        return info
    
    def benchmark_performance(self, test_image: np.ndarray) -> Dict[str, Any]:
        """
        Benchmark the performance of the current system
        
        Args:
            test_image: Test image for benchmarking
            
        Returns:
            Performance metrics
        """
        import time
        
        if not self.is_initialized:
            return {'error': 'System not initialized'}
        
        metrics = {
            'system_type': 'enhanced' if self.use_enhanced else 'basic'
        }
        
        # Test face detection
        start = time.time()
        faces = self.detect_faces(test_image)
        metrics['detection_time_ms'] = (time.time() - start) * 1000
        metrics['faces_detected'] = len(faces)
        
        # Test feature extraction
        if faces:
            start = time.time()
            encoding = self.extract_face_encoding(test_image, faces[0])
            metrics['encoding_time_ms'] = (time.time() - start) * 1000
            metrics['encoding_size'] = encoding.shape[0] if encoding is not None else 0
        
        # Test quality check (enhanced only)
        if self.use_enhanced and faces:
            start = time.time()
            quality = self.check_face_quality(test_image, faces[0])
            metrics['quality_check_time_ms'] = (time.time() - start) * 1000
            metrics['quality_score'] = quality.get('overall_quality', 0)
        
        metrics['total_time_ms'] = sum(
            v for k, v in metrics.items() 
            if k.endswith('_time_ms')
        )
        
        return metrics


# Convenience functions for backward compatibility
def create_face_detector(use_enhanced: bool = True, **kwargs) -> FaceRecognitionManager:
    """
    Create a face detector instance
    
    Args:
        use_enhanced: Whether to use enhanced system
        **kwargs: Additional configuration
        
    Returns:
        FaceRecognitionManager instance
    """
    return FaceRecognitionManager(use_enhanced=use_enhanced, config=kwargs)


def auto_select_best_system() -> FaceRecognitionManager:
    """
    Automatically select the best available system
    
    Returns:
        FaceRecognitionManager with best available system
    """
    # Try enhanced first
    manager = FaceRecognitionManager(use_enhanced=True)
    
    if manager.is_initialized and manager.use_enhanced:
        print("✅ Using enhanced face recognition system")
    else:
        print("ℹ️ Using basic face recognition system")
    
    return manager
