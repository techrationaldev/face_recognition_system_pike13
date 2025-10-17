"""
Camera Manager - Handles USB and IP Webcam connections
"""

import cv2
import time
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'config'))

from camera_config import (
    CAMERA_TYPE, CAMERA_SOURCE, USB_CAMERA_INDEX, IP_WEBCAM_URL,
    CAMERA_WIDTH, CAMERA_HEIGHT, IP_CAMERA_TIMEOUT,
    MAX_RETRY_ATTEMPTS, RETRY_DELAY
)

class CameraManager:
    """Manages camera connections for both USB and IP webcams"""
    
    def __init__(self, camera_source=None):
        """
        Initialize camera manager
        
        Args:
            camera_source: Override default camera source
        """
        self.camera_source = camera_source if camera_source is not None else CAMERA_SOURCE
        self.camera_type = CAMERA_TYPE
        self.cap = None
        self.is_connected = False
        self.retry_count = 0
        
    def connect(self):
        """
        Connect to camera with retry logic and auto-fallback
        Tries USB camera first, then falls back to IP webcam if USB fails
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        print(f"Attempting to connect to camera...")
        print(f"Camera Type: {self.camera_type}")
        print(f"Camera Source: {self.camera_source}")
        
        # Try USB camera first (indices 0, 1, 2)
        print("\n🔍 Trying USB/Built-in cameras first...")
        for usb_index in [0, 1, 2]:
            print(f"   Trying USB camera index {usb_index}...")
            if self._try_usb_camera(usb_index):
                self.is_connected = True
                self.camera_type = 'usb'
                self.camera_source = usb_index
                print(f"✓ Connected to USB camera (index: {usb_index})!")
                return True
        
        print("✗ No USB cameras found")
        
        # Fall back to IP webcam if configured
        if IP_WEBCAM_URL:
            print(f"\n🔍 Falling back to IP Webcam: {IP_WEBCAM_URL}")
            for attempt in range(MAX_RETRY_ATTEMPTS):
                try:
                    if self._connect_ip_camera():
                        self.is_connected = True
                        self.camera_type = 'ip_webcam'
                        self.camera_source = IP_WEBCAM_URL
                        print(f"✓ Connected to IP Webcam!")
                        return True
                    else:
                        print(f"✗ IP Webcam attempt {attempt + 1}/{MAX_RETRY_ATTEMPTS} failed")
                        if attempt < MAX_RETRY_ATTEMPTS - 1:
                            print(f"Retrying in {RETRY_DELAY} seconds...")
                            time.sleep(RETRY_DELAY)
                except Exception as e:
                    print(f"✗ Error on attempt {attempt + 1}: {e}")
                    if attempt < MAX_RETRY_ATTEMPTS - 1:
                        time.sleep(RETRY_DELAY)
        
        print(f"\n✗ Failed to connect to any camera")
        return False
    
    def _try_usb_camera(self, index):
        """Try to connect to USB camera at given index"""
        try:
            cap = cv2.VideoCapture(index)
            if not cap.isOpened():
                cap.release()
                return False
            
            # Test read
            ret, frame = cap.read()
            if not ret or frame is None:
                cap.release()
                return False
            
            # Success - store the capture object
            self.cap = cap
            
            # Set resolution
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
            
            return True
        except Exception as e:
            return False
    
    def _connect_camera(self):
        """Internal method to connect to camera"""
        if self.camera_type == 'usb':
            return self._connect_usb_camera()
        else:
            return self._connect_ip_camera()
    
    def _connect_usb_camera(self):
        """Connect to USB camera"""
        print(f"Connecting to USB camera (index: {self.camera_source})...")
        
        self.cap = cv2.VideoCapture(self.camera_source)
        
        if not self.cap.isOpened():
            return False
        
        # Set resolution
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
        
        # Test read
        ret, frame = self.cap.read()
        if not ret:
            self.cap.release()
            return False
        
        return True
    
    def _connect_ip_camera(self):
        """Connect to IP webcam"""
        print(f"Connecting to IP Webcam: {self.camera_source}")
        
        # For IP cameras, OpenCV might take time to connect
        self.cap = cv2.VideoCapture(self.camera_source)
        
        if not self.cap.isOpened():
            return False
        
        # Give it some time to initialize
        time.sleep(1)
        
        # Test read with timeout
        start_time = time.time()
        while time.time() - start_time < IP_CAMERA_TIMEOUT:
            ret, frame = self.cap.read()
            if ret and frame is not None:
                print(f"✓ IP Webcam stream active (frame size: {frame.shape})")
                return True
            time.sleep(0.1)
        
        self.cap.release()
        return False
    
    def read_frame(self):
        """
        Read a frame from camera
        
        Returns:
            tuple: (success, frame) where success is bool and frame is numpy array
        """
        if not self.is_connected or self.cap is None:
            return False, None
        
        ret, frame = self.cap.read()
        
        if not ret:
            print("Warning: Failed to read frame from camera")
            self.is_connected = False
            return False, None
        
        return True, frame
    
    def release(self):
        """Release camera resources"""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.is_connected = False
        print("Camera released")
    
    def reconnect(self):
        """Attempt to reconnect to camera"""
        print("Attempting to reconnect...")
        self.release()
        return self.connect()
    
    def get_camera_info(self):
        """Get camera information"""
        if not self.is_connected or self.cap is None:
            return {
                'connected': False,
                'type': self.camera_type,
                'source': self.camera_source
            }
        
        info = {
            'connected': True,
            'type': self.camera_type,
            'source': self.camera_source,
            'width': int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            'height': int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            'fps': int(self.cap.get(cv2.CAP_PROP_FPS))
        }
        
        return info
    
    def test_connection(self):
        """
        Test camera connection and display info
        
        Returns:
            bool: True if test successful
        """
        print("\n" + "="*60)
        print("CAMERA CONNECTION TEST")
        print("="*60)
        
        if self.connect():
            info = self.get_camera_info()
            print("\nCamera Information:")
            print(f"  Type: {info['type']}")
            print(f"  Source: {info['source']}")
            print(f"  Resolution: {info['width']}x{info['height']}")
            print(f"  FPS: {info['fps']}")
            
            # Try to read a few frames
            print("\nTesting frame capture...")
            success_count = 0
            for i in range(5):
                ret, frame = self.read_frame()
                if ret:
                    success_count += 1
                    print(f"  Frame {i+1}: ✓ Success (shape: {frame.shape})")
                else:
                    print(f"  Frame {i+1}: ✗ Failed")
                time.sleep(0.1)
            
            print(f"\nTest Result: {success_count}/5 frames captured successfully")
            print("="*60)
            
            self.release()
            return success_count >= 3
        else:
            print("\n✗ Connection test failed")
            print("="*60)
            return False

def get_camera_manager(camera_source=None):
    """
    Factory function to get a camera manager instance
    
    Args:
        camera_source: Optional camera source override
        
    Returns:
        CameraManager: Configured camera manager
    """
    return CameraManager(camera_source)

def test_camera():
    """Test camera connection"""
    manager = get_camera_manager()
    return manager.test_connection()

if __name__ == "__main__":
    # Run camera test
    print("Camera Manager Test")
    print("="*60)
    print(f"Configuration:")
    print(f"  Camera Type: {CAMERA_TYPE}")
    print(f"  Camera Source: {CAMERA_SOURCE}")
    print("="*60)
    
    success = test_camera()
    
    if success:
        print("\n✓ Camera is working correctly!")
        print("\nYou can now use the face recognition system.")
    else:
        print("\n✗ Camera test failed!")
        print("\nTroubleshooting:")
        if CAMERA_TYPE == 'ip_webcam':
            print("  1. Make sure IP Webcam app is running on your phone")
            print("  2. Check that your phone and computer are on the same network")
            print(f"  3. Verify the IP address in camera_config.py: {IP_WEBCAM_URL}")
            print("  4. Try opening the URL in a web browser to test")
        else:
            print("  1. Check that your webcam is connected")
            print("  2. Make sure no other application is using the camera")
            print("  3. Try changing USB_CAMERA_INDEX in camera_config.py")
