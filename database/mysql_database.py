"""
MySQL Database Handler for Face Recognition Attendance System with Pike13 Integration
"""

import mysql.connector
from mysql.connector import pooling, Error
import json
import uuid
from datetime import datetime, date
import numpy as np
import pickle
import base64
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'config'))
from db_config import DB_CONFIG, TABLES

class MySQLDatabase:
    def __init__(self):
        """Initialize MySQL database connection pool"""
        try:
            self.pool = mysql.connector.pooling.MySQLConnectionPool(
                pool_name="attendance_pool",
                pool_size=5,
                **DB_CONFIG
            )
            print("MySQL connection pool created successfully")
            self.ensure_tables_exist()
        except Error as e:
            print(f"Error creating connection pool: {e}")
            raise
    
    def get_connection(self):
        """Get a connection from the pool"""
        return self.pool.get_connection()
    
    def ensure_tables_exist(self):
        """Check if tables exist, create them if not"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # Check if students table exists
            cursor.execute("""
                SELECT COUNT(*) FROM information_schema.tables 
                WHERE table_schema = %s AND table_name = %s
            """, (DB_CONFIG['database'], TABLES['students']))
            
            if cursor.fetchone()[0] == 0:
                print("Tables not found. Please run schema.sql to create tables.")
                # You could also execute the schema here if needed
                
        except Error as e:
            print(f"Error checking tables: {e}")
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    # Student Management
    def add_student(self, student_id, name, email=None, grade=None):
        """Add a new student to the database"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = """
                INSERT INTO students (student_id, name, email, grade) 
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE 
                name = VALUES(name), 
                email = VALUES(email), 
                grade = VALUES(grade)
            """
            cursor.execute(query, (student_id, name, email, grade))
            conn.commit()
            return True
            
        except Error as e:
            print(f"Error adding student: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_student(self, student_id):
        """Get student information"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = "SELECT * FROM students WHERE student_id = %s"
            cursor.execute(query, (student_id,))
            return cursor.fetchone()
            
        except Error as e:
            print(f"Error getting student: {e}")
            return None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    # Face Encoding Management
    def save_face_encoding(self, student_name, student_id, face_image_array):
        """Save face encoding to database"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # First ensure student exists in students table
            student_query = """
                INSERT INTO students (student_id, name) 
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE name = VALUES(name)
            """
            cursor.execute(student_query, (str(student_id), student_name))
            
            # Convert numpy array to binary
            face_binary = pickle.dumps(face_image_array)
            
            # Also create a simplified encoding vector for faster comparison
            # This could be a feature vector from a face recognition model
            encoding_vector = json.dumps(face_image_array.flatten()[:128].tolist())
            
            query = """
                INSERT INTO face_encodings (student_id, face_encoding, encoding_vector) 
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE 
                face_encoding = VALUES(face_encoding),
                encoding_vector = VALUES(encoding_vector)
            """
            cursor.execute(query, (str(student_id), face_binary, encoding_vector))
            conn.commit()
            print(f"✓ Face encoding saved for {student_name} (ID: {student_id})")
            return True
            
        except Error as e:
            print(f"Error saving face encoding: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_face_encoding(self, student_id):
        """Get face encoding for a student"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = """
                SELECT fe.*, s.name 
                FROM face_encodings fe
                JOIN students s ON fe.student_id = s.student_id
                WHERE fe.student_id = %s
            """
            cursor.execute(query, (student_id,))
            result = cursor.fetchone()
            
            if result and result['face_encoding']:
                # Convert binary back to numpy array
                result['face_image'] = pickle.loads(result['face_encoding'])
                del result['face_encoding']  # Remove binary data from result
                
            return result
            
        except Error as e:
            print(f"Error getting face encoding: {e}")
            return None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_all_face_encodings(self):
        """Get all face encodings"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = """
                SELECT fe.student_id, fe.face_encoding, s.name 
                FROM face_encodings fe
                JOIN students s ON fe.student_id = s.student_id
            """
            cursor.execute(query)
            results = cursor.fetchall()
            
            encodings = {}
            for row in results:
                if row['face_encoding']:
                    encodings[str(row['student_id'])] = {
                        'id': row['student_id'],
                        'name': row['name'],
                        'face_image': pickle.loads(row['face_encoding'])
                    }
            
            return encodings
            
        except Error as e:
            print(f"Error getting all face encodings: {e}")
            return {}
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_registered_count(self):
        """Get count of registered faces"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = "SELECT COUNT(*) FROM face_encodings"
            cursor.execute(query)
            return cursor.fetchone()[0]
            
        except Error as e:
            print(f"Error getting registered count: {e}")
            return 0
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def is_student_registered(self, student_id):
        """Check if student has registered face"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = "SELECT COUNT(*) FROM face_encodings WHERE student_id = %s"
            cursor.execute(query, (str(student_id),))
            count = cursor.fetchone()[0]
            return count > 0
            
        except Error as e:
            print(f"Error checking if student registered: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    # Event Management
    def create_event(self, event_id, event_name, start_time, end_time, state='active'):
        """Create a new event"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            # Accept either datetime objects or strings; extract date and time parts
            def normalize(dt):
                # Returns (date_obj_or_str, time_obj_or_str, raw)
                if dt is None:
                    return None, None, None
                if isinstance(dt, datetime):
                    return dt.date(), dt.time().replace(microsecond=0), dt
                # If it's a string in ISO format 'YYYY-MM-DDTHH:MM:SS' or 'YYYY-MM-DD HH:MM:SS'
                try:
                    parsed = datetime.fromisoformat(str(dt))
                    return parsed.date(), parsed.time().replace(microsecond=0), parsed
                except Exception:
                    # Fallback: try parsing common 'YYYY-MM-DD HH:MM:SS'
                    try:
                        parsed = datetime.strptime(str(dt), '%Y-%m-%d %H:%M:%S')
                        return parsed.date(), parsed.time().replace(microsecond=0), parsed
                    except Exception:
                        # Last resort: return None and original
                        return None, None, dt

            s_date, s_time_only, s_raw = normalize(start_time)
            e_date, e_time_only, e_raw = normalize(end_time)

            # Insert into trimmed schema: date (DATE), start_time (TIME), end_time (TIME)
            query = """
                INSERT INTO events (event_id, event_name, `date`, start_time, end_time, state)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                  event_name = VALUES(event_name),
                  `date` = VALUES(`date`),
                  start_time = VALUES(start_time),
                  end_time = VALUES(end_time),
                  state = VALUES(state)
            """

            cursor.execute(query, (
                event_id,
                event_name,
                s_date if s_date is not None else (s_raw.date() if hasattr(s_raw, 'date') else None),
                s_time_only if s_time_only is not None else (s_raw.time() if hasattr(s_raw, 'time') else None),
                e_time_only if e_time_only is not None else (e_raw.time() if hasattr(e_raw, 'time') else None),
                state
            ))
            conn.commit()
            return True
            
        except Error as e:
            print(f"Error creating event: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_events(self):
        """Get all events"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            # Query trimmed schema columns
            query = """
                SELECT
                    event_id AS id,
                    event_name AS name,
                    `date`,
                    start_time,
                    end_time,
                    state
                FROM events
                ORDER BY `date` DESC, start_time DESC
            """
            cursor.execute(query)
            results = cursor.fetchall()

            # Normalize types for JSON serialization
            for row in results:
                if 'date' in row and row['date'] is not None:
                    row['date'] = row['date'].isoformat() if hasattr(row['date'], 'isoformat') else str(row['date'])

                if 'start_time' in row and row['start_time'] is not None:
                    if hasattr(row['start_time'], 'strftime'):
                        row['start_time'] = row['start_time'].strftime('%H:%M:%S')
                    else:
                        row['start_time'] = str(row['start_time'])

                if 'end_time' in row and row['end_time'] is not None:
                    if hasattr(row['end_time'], 'strftime'):
                        row['end_time'] = row['end_time'].strftime('%H:%M:%S')
                    else:
                        row['end_time'] = str(row['end_time'])

            return results
            
        except Error as e:
            print(f"Error getting events: {e}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    # Visit/Check-in Management
    def create_visit(self, student_id, student_name, event_id, event_name):
        """Create a visit/check-in record"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            visit_id = str(uuid.uuid4())
            checkin_time = datetime.now()
            
            # Ensure student_id and event_id are strings (they might be integers from face recognition)
            student_id_str = str(student_id)
            event_id_str = str(event_id)
            
            query = """
                INSERT INTO visits (visit_id, student_id, event_id, checkin_time, status) 
                VALUES (%s, %s, %s, %s, 'checked_in')
            """
            cursor.execute(query, (visit_id, student_id_str, event_id_str, checkin_time))
            conn.commit()
            
            return {
                'visit_id': visit_id,
                'student_id': student_id,
                'student_name': student_name,
                'event_id': event_id,
                'event_name': event_name,
                'checkin_time': checkin_time.isoformat(),
                'timestamp': checkin_time.strftime('%Y-%m-%d %H:%M:%S')
            }
            
        except Error as e:
            print(f"Error creating visit: {e}")
            return None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def has_checked_in_today(self, student_id, event_id):
        """Check if student has already checked in today"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = """
                SELECT COUNT(*) FROM visits 
                WHERE student_id = %s 
                AND event_id = %s 
                AND DATE(checkin_time) = CURDATE()
            """
            cursor.execute(query, (student_id, event_id))
            count = cursor.fetchone()[0]
            return count > 0
            
        except Error as e:
            print(f"Error checking today's check-in: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def update_visit_with_pike13_id(self, visit_id, pike13_visit_id):
        """Update visit record with Pike13 visit ID after API call"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = """
                UPDATE visits 
                SET pike13_visit_id = %s 
                WHERE visit_id = %s
            """
            cursor.execute(query, (pike13_visit_id, visit_id))
            conn.commit()
            
            if cursor.rowcount > 0:
                print(f"✓ Visit {visit_id} updated with Pike13 visit ID: {pike13_visit_id}")
                return True
            else:
                print(f"⚠ No visit found with ID: {visit_id}")
                return False
            
        except Error as e:
            print(f"✗ Error updating visit with Pike13 ID: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_visits(self):
        """Get all visits"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = """
                SELECT v.*, s.name as student_name, e.event_name 
                FROM visits v
                JOIN students s ON v.student_id = s.student_id
                JOIN events e ON v.event_id = e.event_id
                ORDER BY v.checkin_time DESC
                LIMIT 100
            """
            cursor.execute(query)
            return cursor.fetchall()
            
        except Error as e:
            print(f"Error getting visits: {e}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_today_attendance(self):
        """Get today's attendance"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = """
                SELECT * FROM today_attendance
            """
            cursor.execute(query)
            return cursor.fetchall()
            
        except Error as e:
            print(f"Error getting today's attendance: {e}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_attendance_stats(self, event_id=None):
        """Get attendance statistics"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            if event_id:
                query = "SELECT * FROM attendance_stats WHERE event_id = %s"
                cursor.execute(query, (event_id,))
                return cursor.fetchone()
            else:
                query = "SELECT * FROM attendance_stats"
                cursor.execute(query)
                return cursor.fetchall()
            
        except Error as e:
            print(f"Error getting attendance stats: {e}")
            return None if event_id else []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def close(self):
        """Close all connections in the pool"""
        # MySQL connection pool doesn't have a close method
        # Connections are automatically returned to the pool
        pass
