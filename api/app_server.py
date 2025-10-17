"""
Flask Server for Face Recognition Attendance System
"""

import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'database'))

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from mysql_database import MySQLDatabase
import base64
import numpy as np
import pickle
import json
from datetime import datetime
import io
import cv2

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Initialize database
db = MySQLDatabase()

# Health check endpoint
@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'Face Recognition Attendance System',
        'timestamp': datetime.now().isoformat()
    })

# Student endpoints
@app.route('/api/students', methods=['GET'])
def get_students():
    """Get all students"""
    try:
        conn = db.get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM students ORDER BY name")
        students = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(students)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/students', methods=['POST'])
def add_student():
    """Add a new student"""
    try:
        data = request.json
        success = db.add_student(
            data['student_id'],
            data['name'],
            data.get('email'),
            data.get('grade')
        )
        if success:
            return jsonify({'message': 'Student added successfully'}), 201
        else:
            return jsonify({'error': 'Failed to add student'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500
@app.route('/api/students/<int:student_id>', methods=['GET'])
def get_student(student_id):
    """Get a specific student"""
    try:
        student = db.get_student(student_id)
        if student:
            return jsonify(student)
        else:
            return jsonify({'error': 'Student not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Face encoding endpoints
@app.route('/api/face-encodings', methods=['POST'])
def save_face_encoding():
    """Save face encoding for a student"""
    try:
        data = request.json
        student_id = data['student_id']
        
        # Decode base64 image
        image_data = base64.b64decode(data['face_image'])
        nparr = np.frombuffer(image_data, np.uint8)
        face_image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        success = db.save_face_encoding(student_id, face_image)
        if success:
            return jsonify({'message': 'Face encoding saved successfully'}), 201
        else:
            return jsonify({'error': 'Failed to save face encoding'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/face-encodings/<int:student_id>', methods=['GET'])
def get_face_encoding(student_id):
    """Get face encoding for a student"""
    try:
        encoding = db.get_face_encoding(student_id)
        if encoding:
            # Convert numpy array to base64 for transmission
            if 'face_image' in encoding:
                _, buffer = cv2.imencode('.jpg', encoding['face_image'])
                encoding['face_image'] = base64.b64encode(buffer).decode('utf-8')
            return jsonify(encoding)
        else:
            return jsonify({'error': 'Face encoding not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/face-encodings', methods=['GET'])
def get_all_face_encodings():
    """Get all face encodings"""
    try:
        encodings = db.get_all_face_encodings()
        # Convert numpy arrays to base64
        for student_id, data in encodings.items():
            if 'face_image' in data:
                _, buffer = cv2.imencode('.jpg', data['face_image'])
                data['face_image'] = base64.b64encode(buffer).decode('utf-8')
        return jsonify(encodings)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Event endpoints
@app.route('/api/events', methods=['GET'])
def get_events():
    """Get all events"""
    try:
        events = db.get_events()
        # Convert datetime objects to strings
        for event in events:
            # Trimmed schema returns 'date', 'start_time', 'end_time' as strings (YYYY-MM-DD, HH:MM:SS)
            # Convert start_time/end_time into AM/PM format for UI (e.g., 9:00 AM)
            def to_ampm(t):
                try:
                    if not t:
                        return None
                    if isinstance(t, str):
                        dt = datetime.strptime(t, '%H:%M:%S')
                        return dt.strftime('%I:%M %p').lstrip('0')
                    elif hasattr(t, 'strftime'):
                        return t.strftime('%I:%M %p').lstrip('0')
                except Exception:
                    return str(t)
                return str(t)

            # Ensure `date`, `start_time`, `end_time` fields exist (db returns `date`, `start_time`, `end_time` after migration)
            event.setdefault('date', None)
            event.setdefault('start_time', None)
            event.setdefault('end_time', None)

            # Provide display-friendly AM/PM strings for the UI
            event['start_time_display'] = to_ampm(event.get('start_time'))
            event['end_time_display'] = to_ampm(event.get('end_time'))
        return jsonify(events)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/events', methods=['POST'])
def create_event():
    """Create a new event"""
    try:
        data = request.json
        success = db.create_event(
            data['event_id'],
            data['event_name'],
            datetime.fromisoformat(data['start_time']),
            datetime.fromisoformat(data['end_time']),
            data.get('state', 'active')
        )
        if success:
            return jsonify({'message': 'Event created successfully'}), 201
        else:
            return jsonify({'error': 'Failed to create event'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Check-in endpoints
@app.route('/api/checkin', methods=['POST'])
def checkin():
    """Check in a student to an event"""
    try:
        data = request.json
        
        # Check if already checked in today
        if db.has_checked_in_today(data['student_id'], data['event_id']):
            return jsonify({
                'error': 'Student has already checked in today',
                'already_checked_in': True
            }), 400
        
        visit = db.create_visit(
            data['student_id'],
            data['student_name'],
            data['event_id'],
            data['event_name']
        )
        
        if visit:
            return jsonify(visit), 201
        else:
            return jsonify({'error': 'Failed to create check-in'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/checkin/verify', methods=['POST'])
def verify_checkin():
    """Verify if a student has checked in today"""
    try:
        data = request.json
        has_checked_in = db.has_checked_in_today(
            data['student_id'],
            data['event_id']
        )
        return jsonify({'has_checked_in': has_checked_in})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Attendance endpoints
@app.route('/api/attendance/today', methods=['GET'])
def get_today_attendance():
    """Get today's attendance"""
    try:
        attendance = db.get_today_attendance()
        # Convert datetime objects to strings
        for record in attendance:
            if 'checkin_time' in record:
                record['checkin_time'] = record['checkin_time'].isoformat()
        return jsonify(attendance)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/attendance/stats', methods=['GET'])
def get_attendance_stats():
    """Get attendance statistics"""
    try:
        event_id = request.args.get('event_id', type=int)
        if event_id:
            stats = db.get_attendance_stats(event_id)
            return jsonify(stats) if stats else jsonify({'error': 'Event not found'}), 404
        else:
            stats = db.get_attendance_stats()
            return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/visits', methods=['GET'])
def get_visits():
    """Get all visits"""
    try:
        visits = db.get_visits()
        # Convert datetime objects to strings
        for visit in visits:
            if 'checkin_time' in visit:
                visit['checkin_time'] = visit['checkin_time'].isoformat()
            if 'checkout_time' in visit and visit['checkout_time']:
                visit['checkout_time'] = visit['checkout_time'].isoformat()
        return jsonify(visits)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Statistics endpoint
@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get overall statistics"""
    try:
        conn = db.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Get various statistics
        stats = {}
        
        # Total students
        cursor.execute("SELECT COUNT(*) as count FROM students")
        stats['total_students'] = cursor.fetchone()['count']
        
        # Registered faces
        stats['registered_faces'] = db.get_registered_count()
        
        # Total events
        cursor.execute("SELECT COUNT(*) as count FROM events")
        stats['total_events'] = cursor.fetchone()['count']
        
        # Today's check-ins
        cursor.execute("""
            SELECT COUNT(*) as count 
            FROM visits 
            WHERE DATE(checkin_time) = CURDATE()
        """)
        stats['today_checkins'] = cursor.fetchone()['count']
        
        # Total visits
        cursor.execute("SELECT COUNT(*) as count FROM visits")
        stats['total_visits'] = cursor.fetchone()['count']
        
        cursor.close()
        conn.close()
        
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    print("=" * 50)
    print("Face Recognition Attendance System Server")
    print("=" * 50)
    print("Server running on: http://localhost:5000")
    print("API Documentation:")
    print("  GET  /health - Health check")
    print("  GET  /api/students - Get all students")
    print("  POST /api/students - Add student")
    print("  GET  /api/events - Get all events")
    print("  POST /api/events - Create event")
    print("  POST /api/checkin - Check in student")
    print("  GET  /api/attendance/today - Today's attendance")
    print("  GET  /api/stats - System statistics")
    print("=" * 50)
    
    app.run(debug=True, host='0.0.0.0', port=5000)
