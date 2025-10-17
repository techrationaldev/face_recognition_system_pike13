"""
Face Recognition Integration Layer
Combines face_rec (attendance) with face_det (detection) and Pike13 integration
"""

import asyncio
import cv2
import numpy as np
import os
import sys
from datetime import datetime
import json
import aiohttp
from typing import Dict, List, Optional, Any

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'database'))

from mysql_database import MySQLDatabase

class Pike13Client:
    """Pike13 API client for external system integration"""

    def __init__(self, base_url: str, api_key: str, api_secret: str):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.api_secret = api_secret
        self.session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json',
                'X-API-Secret': self.api_secret
            }
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def sync_attendance(self, attendance_data: Dict[str, Any]) -> Dict[str, Any]:
        """Sync attendance data with Pike13"""
        if not self.session:
            await self.__aenter__()

        endpoint = f"{self.base_url}/api/attendance/sync"
        payload = {
            'student_id': attendance_data['student_id'],
            'event_id': attendance_data['event_id'],
            'checkin_time': attendance_data['timestamp'],
            'location': attendance_data.get('camera_location', ''),
            'metadata': {
                'confidence': attendance_data.get('confidence', 0),
                'detection_method': attendance_data.get('detection_method', 'face_rec'),
                'camera_id': attendance_data.get('camera_id', '')
            }
        }

        try:
            async with self.session.post(endpoint, json=payload) as response:
                return {
                    'success': response.status == 200,
                    'status_code': response.status,
                    'response': await response.json() if response.content_length else {}
                }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    async def get_student_info(self, student_id: str) -> Dict[str, Any]:
        """Get student information from Pike13"""
        if not self.session:
            await self.__aenter__()

        endpoint = f"{self.base_url}/api/students/{student_id}"

        try:
            async with self.session.get(endpoint) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    return {'error': f'HTTP {response.status}'}
        except Exception as e:
            return {'error': str(e)}

class EnhancedFaceDetector:
    """Enhanced face detector using face_det capabilities"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.detector = None  # Will be initialized with face_det models
        self.recognition_models = None

    async def initialize(self):
        """Initialize face detection models"""
        # Import face_det modules dynamically
        try:
            from face_det.advanced_detection import AdvancedFaceDetector
            from face_det.recognition_models import RecognitionModels

            self.detector = AdvancedFaceDetector()
            self.recognition_models = RecognitionModels()
            print("✓ Enhanced face detector initialized")
        except ImportError:
            print("⚠ face_det not available, using basic detection")
            self.detector = BasicFaceDetector()

    async def detect_faces(self, frame: np.ndarray) -> List[Dict[str, Any]]:
        """Detect faces in frame using enhanced detection"""
        if self.detector:
            return await self.detector.detect_faces(frame)
        else:
            # Fallback to basic detection
            return self.basic_face_detection(frame)

    async def extract_features(self, face_image: np.ndarray) -> np.ndarray:
        """Extract facial features for recognition"""
        if self.recognition_models:
            return await self.recognition_models.extract_features(face_image)
        else:
            # Fallback to basic feature extraction
            return self.basic_feature_extraction(face_image)

    def basic_face_detection(self, frame: np.ndarray) -> List[Dict[str, Any]]:
        """Basic face detection fallback"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        return [{
            'x': x, 'y': y, 'width': w, 'height': h,
            'confidence': 0.8,
            'detection_method': 'basic'
        } for (x, y, w, h) in faces]

    def basic_feature_extraction(self, face_image: np.ndarray) -> np.ndarray:
        """Basic feature extraction fallback"""
        # Simple histogram-based features
        gray = cv2.cvtColor(face_image, cv2.COLOR_BGR2GRAY)
        resized = cv2.resize(gray, (64, 64))
        return resized.flatten().astype(np.float32)

class FaceRecognitionIntegrator:
    """Main integration class combining all systems"""

    def __init__(self, db_config: Dict[str, Any], pike13_config: Dict[str, Any]):
        self.db = MySQLDatabase()
        self.face_detector = EnhancedFaceDetector(db_config)
        self.pike13_client = Pike13Client(**pike13_config)
        self.sync_service = AttendanceSyncService(self.db, self.pike13_client)
        self.websocket_manager = WebSocketManager()

        # Configuration
        self.confidence_threshold = 0.8
        self.auto_checkin_enabled = True
        self.pike13_sync_enabled = True

    async def initialize(self):
        """Initialize all components"""
        await self.face_detector.initialize()
        await self.sync_service.start_sync_worker()
        print("✓ Face Recognition Integrator initialized")

    async def process_face_detection(self, frame: np.ndarray, camera_id: str) -> List[Dict[str, Any]]:
        """Process a frame for face detection and recognition"""
        results = []

        try:
            # 1. Detect faces using enhanced detector
            faces = await self.face_detector.detect_faces(frame)

            for face in faces:
                # 2. Extract features
                face_roi = self.extract_face_roi(frame, face)
                features = await self.face_detector.extract_features(face_roi)

                # 3. Match against database
                match = await self.find_best_match(features)

                # 4. Create result object
                result = {
                    'face': face,
                    'features': features,
                    'match': match,
                    'camera_id': camera_id,
                    'timestamp': datetime.now().isoformat(),
                    'detection_method': 'enhanced'
                }

                # 5. Auto check-in if confident enough
                if (match and match['confidence'] >= self.confidence_threshold and
                    self.auto_checkin_enabled):
                    await self.perform_auto_checkin(result)

                results.append(result)

        except Exception as e:
            print(f"Error processing face detection: {e}")
            # Return error result
            results.append({
                'error': str(e),
                'camera_id': camera_id,
                'timestamp': datetime.now().isoformat()
            })

        return results

    def extract_face_roi(self, frame: np.ndarray, face: Dict[str, Any]) -> np.ndarray:
        """Extract face region from frame"""
        x, y, w, h = face['x'], face['y'], face['width'], face['height']
        return frame[y:y+h, x:x+w]

    async def find_best_match(self, features: np.ndarray) -> Optional[Dict[str, Any]]:
        """Find best match in database"""
        try:
            # Get all face encodings
            encodings = self.db.get_all_face_encodings()

            best_match = None
            best_confidence = 0

            for student_id, data in encodings.items():
                if 'face_image' in data:
                    # Calculate similarity (simplified cosine similarity)
                    similarity = self.calculate_similarity(features, data['face_image'])

                    if similarity > best_confidence:
                        best_confidence = similarity
                        best_match = {
                            'student_id': student_id,
                            'student_name': data['name'],
                            'confidence': similarity
                        }

            return best_match if best_confidence > 0.5 else None

        except Exception as e:
            print(f"Error finding match: {e}")
            return None

    def calculate_similarity(self, features1: np.ndarray, features2: np.ndarray) -> float:
        """Calculate similarity between two feature vectors"""
        # Normalize vectors
        features1 = features1 / np.linalg.norm(features1)
        features2 = features2 / np.linalg.norm(features2)

        # Cosine similarity
        return np.dot(features1, features2)

    async def perform_auto_checkin(self, result: Dict[str, Any]):
        """Perform automatic check-in"""
        try:
            match = result['match']
            camera_id = result['camera_id']

            # Get camera location for Pike13
            camera_location = await self.get_camera_location(camera_id)

            # Create attendance record
            attendance_data = {
                'student_id': match['student_id'],
                'student_name': match['student_name'],
                'event_id': self.get_active_event_id(),
                'event_name': self.get_active_event_name(),
                'timestamp': result['timestamp'],
                'camera_id': camera_id,
                'camera_location': camera_location,
                'confidence': match['confidence'],
                'detection_method': result['detection_method']
            }

            # Record in local database
            visit = self.db.create_visit(
                attendance_data['student_id'],
                attendance_data['student_name'],
                attendance_data['event_id'],
                attendance_data['event_name']
            )

            if visit:
                # Queue for Pike13 sync
                if self.pike13_sync_enabled:
                    await self.sync_service.queue_for_sync(attendance_data)

                # Broadcast result via WebSocket
                await self.websocket_manager.broadcast('checkin', {
                    'type': 'checkin',
                    'student_name': match['student_name'],
                    'confidence': match['confidence'],
                    'timestamp': result['timestamp']
                })

        except Exception as e:
            print(f"Error performing auto check-in: {e}")

    async def get_camera_location(self, camera_id: str) -> str:
        """Get camera location for Pike13 sync"""
        # This would query a camera_locations table
        return f"Location_{camera_id}"

    def get_active_event_id(self) -> str:
        """Get currently active event ID"""
        # This would query the active event
        return "275527911"  # Default event

    def get_active_event_name(self) -> str:
        """Get currently active event name"""
        return "30 Minute One on One"  # Default event

class AttendanceSyncService:
    """Service for syncing attendance data with Pike13"""

    def __init__(self, db: MySQLDatabase, pike13_client: Pike13Client):
        self.db = db
        self.pike13_client = pike13_client
        self.sync_queue = asyncio.Queue()
        self.is_running = False

    async def start_sync_worker(self):
        """Start background sync worker"""
        if self.is_running:
            return

        self.is_running = True
        asyncio.create_task(self._sync_worker())

    async def _sync_worker(self):
        """Background worker for Pike13 synchronization"""
        while self.is_running:
            try:
                attendance_record = await self.sync_queue.get()

                # Sync with Pike13
                async with self.pike13_client:
                    sync_result = await self.pike13_client.sync_attendance(attendance_record)

                # Update database with sync result
                await self.update_sync_status(attendance_record['visit_id'], sync_result)

                self.sync_queue.task_done()

            except Exception as e:
                print(f"Sync worker error: {e}")
                await asyncio.sleep(1)  # Brief pause before retry

    async def queue_for_sync(self, attendance_record: Dict[str, Any]):
        """Queue attendance record for Pike13 sync"""
        # Add visit_id if not present
        if 'visit_id' not in attendance_record:
            attendance_record['visit_id'] = f"visit_{datetime.now().timestamp()}"

        await self.sync_queue.put(attendance_record)

    async def update_sync_status(self, visit_id: str, sync_result: Dict[str, Any]):
        """Update sync status in database"""
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()

            status = 'synced' if sync_result.get('success') else 'failed'

            cursor.execute("""
                UPDATE visits
                SET pike13_sync_status = %s, pike13_response = %s
                WHERE visit_id = %s
            """, (status, json.dumps(sync_result), visit_id))

            conn.commit()
            cursor.close()
            conn.close()

        except Exception as e:
            print(f"Error updating sync status: {e}")

class WebSocketManager:
    """WebSocket manager for real-time updates"""

    def __init__(self):
        self.connections: Dict[str, List] = {}

    async def add_connection(self, camera_id: str, websocket):
        """Add WebSocket connection"""
        if camera_id not in self.connections:
            self.connections[camera_id] = []
        self.connections[camera_id].append(websocket)

    async def remove_connection(self, camera_id: str, websocket):
        """Remove WebSocket connection"""
        if camera_id in self.connections:
            self.connections[camera_id].remove(websocket)

    async def broadcast(self, camera_id: str, data: Dict[str, Any]):
        """Broadcast data to all connections for camera"""
        if camera_id in self.connections:
            for websocket in self.connections[camera_id]:
                try:
                    await websocket.send_json(data)
                except Exception as e:
                    print(f"WebSocket broadcast error: {e}")

# Global integrator instance
integrator = None

def get_integrator() -> FaceRecognitionIntegrator:
    """Get or create integrator instance"""
    global integrator
    if integrator is None:
        integrator = FaceRecognitionIntegrator(
            db_config={},
            pike13_config={
                'base_url': 'https://your-pike13-instance.com',
                'api_key': 'your_api_key',
                'api_secret': 'your_api_secret'
            }
        )
    return integrator

# Integration functions for external use
async def process_frame(frame: np.ndarray, camera_id: str) -> List[Dict[str, Any]]:
    """Process a single frame"""
    integrator = get_integrator()
    return await integrator.process_face_detection(frame, camera_id)

async def initialize_system():
    """Initialize the integrated system"""
    integrator = get_integrator()
    await integrator.initialize()
    print("✓ Integrated Face Recognition System ready!")

if __name__ == "__main__":
    # Example usage
    async def main():
        await initialize_system()

        # Process a sample frame
        frame = np.zeros((480, 640, 3), dtype=np.uint8)  # Black frame for testing
        results = await process_frame(frame, "camera_1")

        print(f"Processed frame, found {len(results)} faces")

    asyncio.run(main())
