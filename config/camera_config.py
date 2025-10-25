"""
Camera Configuration
Set your camera source here
"""

# ============================================================================
# CAMERA SOURCE CONFIGURATION
# ============================================================================

# Camera type: 'usb' or 'ip_webcam' or 'auto'
# 'auto' will try USB cameras first, then fall back to IP webcam
CAMERA_TYPE = 'auto'  # Recommended: tries USB first, then IP webcam

# USB Camera Configuration
USB_CAMERA_INDEX = 0  # 0 for built-in, 1 for external USB camera

# IP Webcam Configuration
IP_WEBCAM_URL = "http://192.168.1.120:8080/video"  # Change to your phone's IP

# ============================================================================
# CAMERA SOURCE (Auto-selected based on CAMERA_TYPE)
# ============================================================================
if CAMERA_TYPE == 'usb':
    CAMERA_SOURCE = USB_CAMERA_INDEX
else:
    CAMERA_SOURCE = IP_WEBCAM_URL

# ============================================================================
# AVAILABLE CAMERA OPTIONS
# ============================================================================

# Option 1: Built-in/USB Webcam
# - Set CAMERA_TYPE = 'usb'
# - Set USB_CAMERA_INDEX = 0 (built-in) or 1 (external)

# Option 2: IP Webcam (Android App)
# - Set CAMERA_TYPE = 'ip_webcam'
# - Install "IP Webcam" from Play Store
# - Open app and click "Start Server"
# - Note the IP address (e.g., http://192.168.1.105:8080)
# - Set IP_WEBCAM_URL = "http://YOUR_PHONE_IP:8080/video"

# Option 3: DroidCam
# - Set CAMERA_TYPE = 'ip_webcam'
# - Install "DroidCam" from Play Store
# - Set IP_WEBCAM_URL = "http://YOUR_PHONE_IP:4747/video"

# ============================================================================
# PRESET CONFIGURATIONS (Uncomment to use)
# ============================================================================

# Preset 1: Built-in Webcam
# CAMERA_TYPE = 'usb'
# USB_CAMERA_INDEX = 0

# Preset 2: External USB Camera
# CAMERA_TYPE = 'usb'
# USB_CAMERA_INDEX = 1

# Preset 3: IP Webcam (Android)
# CAMERA_TYPE = 'ip_webcam'
# IP_WEBCAM_URL = "http://192.168.1.108:8080/video"

# Preset 4: DroidCam
# CAMERA_TYPE = 'ip_webcam'
# IP_WEBCAM_URL = "http://192.168.1.105:4747/video"

# ============================================================================
# CAMERA SETTINGS
# ============================================================================

# Resolution settings (for USB cameras)
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480

# Connection timeout for IP cameras (seconds)
IP_CAMERA_TIMEOUT = 5

# Retry settings
MAX_RETRY_ATTEMPTS = 3
RETRY_DELAY = 2  # seconds
