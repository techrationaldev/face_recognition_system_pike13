"""
MySQL Database Configuration for Pike13 Face Recognition System
"""
import os
from dotenv import load_dotenv

load_dotenv()

# MySQL Database Configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 3306)),
    'user': os.getenv('DB_USER', 'techrational'),
    'password': os.getenv('DB_PASSWORD', 'TechR#001'),
    'database': os.getenv('DB_NAME', 'attendance_system'),
}

# Table names (updated for Pike13 compatibility)
TABLES = {
    'clients': 'clients',  # Pike13 clients/people (replaces students)
    'events': 'events',  # Pike13 events/classes
    'face_encodings': 'face_encodings',
    'checkins': 'checkins',  # Check-in records (replaces visits)
    # Legacy table names for backwards compatibility
    'students': 'clients',
    'visits': 'checkins',
}
