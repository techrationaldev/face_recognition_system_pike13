"""
MySQL Database Handler for Face Recognition Attendance System with Pike13 Integration
Based on face_pike database structure
"""

import mysql.connector
from mysql.connector import pooling, Error
import json
import uuid
from datetime import datetime, date, time
import numpy as np
import pickle
import sys
import os
import zlib

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from config.db_config import DB_CONFIG, TABLES


class Database:
    """Unified database manager for face recognition with Pike13 integration"""
    
    def __init__(self):
        """Initialize MySQL database connection pool"""
        try:
            # Increase max_allowed_packet for large face encoding data
            config = DB_CONFIG.copy()
            
            self.pool = mysql.connector.pooling.MySQLConnectionPool(
                pool_name="face_rec_pike_pool",
                pool_size=5,
                **config
            )
            
            # Set max_allowed_packet for all connections
            conn = self.pool.get_connection()
            cursor = conn.cursor()
            cursor.execute("SET GLOBAL max_allowed_packet=67108864")  # 64MB
            cursor.close()
            conn.close()
            
            print("✓ MySQL connection pool created successfully")
            self.ensure_tables_exist()
        except Error as e:
            print(f"✗ Error creating connection pool: {e}")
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
            
            # Check if clients table exists
            cursor.execute("""
                SELECT COUNT(*) FROM information_schema.tables 
                WHERE table_schema = %s AND table_name = %s
            """, (DB_CONFIG['database'], TABLES.get('clients', 'clients')))
            
            if cursor.fetchone()[0] == 0:
                print("⚠ Tables not found. Please run database/schema_pike13.sql to create tables.")
                
        except Error as e:
            print(f"✗ Error checking tables: {e}")
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    # ==================== CLIENT/STUDENT MANAGEMENT ====================
    
    def sync_client_from_pike13(self, pike13_id, name, email=None):
        """
        Sync client from Pike13 to local database
        
        Args:
            pike13_id: Client ID from Pike13
            name: Client name
            email: Client email
        
        Returns:
            True if successful
        """
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = """
                INSERT INTO clients (pike13_id, name, email) 
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE 
                name = VALUES(name), 
                email = VALUES(email), 
                updated_at = CURRENT_TIMESTAMP
            """
            cursor.execute(query, (pike13_id, name, email))
            conn.commit()
            return True
            
        except Error as e:
            print(f"✗ Error syncing client: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_client(self, pike13_id):
        """Get client information by Pike13 ID"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = "SELECT * FROM clients WHERE pike13_id = %s"
            cursor.execute(query, (pike13_id,))
            return cursor.fetchone()
            
        except Error as e:
            print(f"✗ Error getting client: {e}")
            return None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_all_clients(self):
        """Get all clients from database"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = "SELECT * FROM clients ORDER BY name"
            cursor.execute(query)
            return cursor.fetchall()
            
        except Error as e:
            print(f"✗ Error getting all clients: {e}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    # ==================== FACE ENCODING MANAGEMENT ====================
    
    def save_face_encoding(self, pike13_id_or_name, student_id_or_pike13_id, face_encoding_or_image):
        """
        Save face encoding to database (compatible with both old and new formats)
        
        Args:
            pike13_id_or_name: Client name or Pike13 ID
            student_id_or_pike13_id: Pike13 ID (student_id for backwards compatibility)
            face_encoding_or_image: Face encoding array (128-d vector) or image
        
        Returns:
            True if successful
        """
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # Determine if first param is name or pike13_id
            if isinstance(pike13_id_or_name, str):
                name = pike13_id_or_name
                pike13_id = student_id_or_pike13_id
            else:
                pike13_id = pike13_id_or_name
                name = str(student_id_or_pike13_id)
            
            # Ensure client exists
            self.sync_client_from_pike13(pike13_id, name)
            
            # Convert numpy array/image to binary and compress
            encoding_pickled = pickle.dumps(face_encoding_or_image)
            encoding_binary = zlib.compress(encoding_pickled, level=9)  # Maximum compression
            
            print(f"   Encoding size: {len(encoding_pickled)} bytes (compressed to {len(encoding_binary)} bytes)")
            
            query = """
                INSERT INTO face_encodings (pike13_id, face_encoding) 
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE 
                face_encoding = VALUES(face_encoding),
                updated_at = CURRENT_TIMESTAMP
            """
            cursor.execute(query, (pike13_id, encoding_binary))
            conn.commit()
            print(f"✓ Face encoding saved for {name} (Pike13 ID: {pike13_id})")
            return True
            
        except Error as e:
            print(f"✗ Error saving face encoding: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_face_encoding(self, pike13_id):
        """Get face encoding for a client"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = """
                SELECT fe.*, c.name 
                FROM face_encodings fe
                JOIN clients c ON fe.pike13_id = c.pike13_id
                WHERE fe.pike13_id = %s
            """
            cursor.execute(query, (pike13_id,))
            result = cursor.fetchone()
            
            if result and result['face_encoding']:
                # Decompress and convert binary back to numpy array
                try:
                    decompressed = zlib.decompress(result['face_encoding'])
                    result['encoding_array'] = pickle.loads(decompressed)
                except zlib.error:
                    # Fallback for old uncompressed data
                    result['encoding_array'] = pickle.loads(result['face_encoding'])
                result['face_image'] = result['encoding_array']  # Backwards compatibility
                del result['face_encoding']  # Remove binary data from result
                
            return result
            
        except Error as e:
            print(f"✗ Error getting face encoding: {e}")
            return None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_all_face_encodings(self):
        """
        Get all face encodings for recognition
        
        Returns:
            Dictionary mapping pike13_id/student_id to {name, encoding, face_image}
        """
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = """
                SELECT fe.pike13_id, fe.face_encoding, c.name 
                FROM face_encodings fe
                JOIN clients c ON fe.pike13_id = c.pike13_id
            """
            cursor.execute(query)
            results = cursor.fetchall()
            
            encodings = {}
            for row in results:
                if row['face_encoding']:
                    # Decompress and unpickle encoding data
                    try:
                        decompressed = zlib.decompress(row['face_encoding'])
                        encoding_data = pickle.loads(decompressed)
                    except zlib.error:
                        # Fallback for old uncompressed data
                        encoding_data = pickle.loads(row['face_encoding'])
                    
                    encodings[str(row['pike13_id'])] = {
                        'id': row['pike13_id'],  # For backwards compatibility
                        'pike13_id': row['pike13_id'],
                        'name': row['name'],
                        'encoding': encoding_data,
                        'face_image': encoding_data  # Backwards compatibility
                    }
            
            return encodings
            
        except Error as e:
            print(f"✗ Error getting all face encodings: {e}")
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
            print(f"✗ Error getting registered count: {e}")
            return 0
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def is_client_registered(self, pike13_id):
        """Check if client has registered face"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = "SELECT COUNT(*) FROM face_encodings WHERE pike13_id = %s"
            cursor.execute(query, (pike13_id,))
            count = cursor.fetchone()[0]
            return count > 0
            
        except Error as e:
            print(f"✗ Error checking if client registered: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def is_student_registered(self, student_id):
        """Alias for backwards compatibility"""
        return self.is_client_registered(student_id)
    
    # ==================== EVENT MANAGEMENT ====================
    
    def sync_event_from_pike13(self, event_id, event_name, start_time, end_time, created_at=None, updated_at=None, state='active'):
        """Sync event from Pike13 to local database"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # Extract date and time components
            if isinstance(start_time, datetime):
                event_date = start_time.date()
                start_time_only = start_time.time()
            else:
                # Parse ISO string
                start_dt = datetime.fromisoformat(str(start_time).replace('Z', '+00:00'))
                event_date = start_dt.date()
                start_time_only = start_dt.time()
            
            if isinstance(end_time, datetime):
                end_time_only = end_time.time()
            else:
                # Parse ISO string
                end_dt = datetime.fromisoformat(str(end_time).replace('Z', '+00:00'))
                end_time_only = end_dt.time()
            
            # Parse created_at and updated_at if provided
            if created_at and isinstance(created_at, str):
                created_at = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
            if updated_at and isinstance(updated_at, str):
                updated_at = datetime.fromisoformat(updated_at.replace('Z', '+00:00'))
            
            query = """
                INSERT INTO events (event_id, event_name, date, start_time, end_time, state, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                  event_name = VALUES(event_name),
                  date = VALUES(date),
                  start_time = VALUES(start_time),
                  end_time = VALUES(end_time),
                  state = VALUES(state),
                  updated_at = VALUES(updated_at)
            """
            
            cursor.execute(query, (
                event_id,
                event_name,
                event_date,
                start_time_only,
                end_time_only,
                state,
                created_at,
                updated_at
            ))
            conn.commit()
            return True
            
        except Error as e:
            print(f"✗ Error syncing event: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def create_event(self, event_id, event_name, start_time, end_time, state='active'):
        """Alias for backwards compatibility"""
        return self.sync_event_from_pike13(event_id, event_name, start_time, end_time, state=state)
    
    def get_event(self, event_id):
        """Get event by Pike13 event ID"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = "SELECT * FROM events WHERE event_id = %s"
            cursor.execute(query, (event_id,))
            result = cursor.fetchone()
            
            # Format datetime fields for JSON
            if result:
                if result.get('date'):
                    result['date'] = result['date'].isoformat() if hasattr(result['date'], 'isoformat') else str(result['date'])
                if result.get('start_time'):
                    result['start_time'] = str(result['start_time'])
                if result.get('end_time'):
                    result['end_time'] = str(result['end_time'])
                # Add aliases for backwards compatibility
                result['id'] = result['event_id']
                result['name'] = result['event_name']
            
            return result
            
        except Error as e:
            print(f"✗ Error getting event: {e}")
            return None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_events(self, state=None):
        """Get all events, optionally filtered by state"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            if state:
                query = """
                    SELECT 
                        event_id AS id,
                        event_name AS name,
                        date,
                        start_time,
                        end_time,
                        state
                    FROM events 
                    WHERE state = %s 
                    ORDER BY date DESC, start_time DESC
                """
                cursor.execute(query, (state,))
            else:
                query = """
                    SELECT 
                        event_id AS id,
                        event_name AS name,
                        date,
                        start_time,
                        end_time,
                        state
                    FROM events 
                    ORDER BY date DESC, start_time DESC
                """
                cursor.execute(query)
            
            results = cursor.fetchall()
            
            # Format datetime fields for JSON
            for row in results:
                if row.get('date'):
                    row['date'] = row['date'].isoformat() if hasattr(row['date'], 'isoformat') else str(row['date'])
                if row.get('start_time'):
                    if hasattr(row['start_time'], 'strftime'):
                        row['start_time'] = row['start_time'].strftime('%H:%M:%S')
                    else:
                        row['start_time'] = str(row['start_time'])
                if row.get('end_time'):
                    if hasattr(row['end_time'], 'strftime'):
                        row['end_time'] = row['end_time'].strftime('%H:%M:%S')
                    else:
                        row['end_time'] = str(row['end_time'])
            
            return results
            
        except Error as e:
            print(f"✗ Error getting events: {e}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_todays_events(self):
        """Get today's events"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = """
                SELECT * FROM events 
                WHERE date = CURDATE() AND state = 'active'
                ORDER BY start_time
            """
            cursor.execute(query)
            results = cursor.fetchall()
            
            # Format datetime fields
            for row in results:
                if row.get('date'):
                    row['date'] = row['date'].isoformat() if hasattr(row['date'], 'isoformat') else str(row['date'])
                if row.get('start_time'):
                    row['start_time'] = str(row['start_time'])
                if row.get('end_time'):
                    row['end_time'] = str(row['end_time'])
            
            return results
            
        except Error as e:
            print(f"✗ Error getting today's events: {e}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    # ==================== CHECK-IN/VISIT MANAGEMENT ====================
    
    def create_checkin(self, pike13_id, event_id, pike13_visit_id=None):
        """
        Create a check-in record
        
        Args:
            pike13_id: Client Pike13 ID
            event_id: Event ID from Pike13
            pike13_visit_id: Visit ID from Pike13 (optional)
        
        Returns:
            Check-in dictionary with details
        """
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            checkin_id = str(uuid.uuid4())
            checkin_time = datetime.now()
            
            query = """
                INSERT INTO checkins 
                (checkin_id, pike13_id, event_id, pike13_visit_id, checkin_time, status) 
                VALUES (%s, %s, %s, %s, %s, 'completed')
            """
            cursor.execute(query, (checkin_id, pike13_id, event_id, pike13_visit_id, checkin_time))
            conn.commit()
            
            # Get client and event details
            cursor.execute("SELECT name FROM clients WHERE pike13_id = %s", (pike13_id,))
            client = cursor.fetchone()
            
            cursor.execute("SELECT event_name FROM events WHERE event_id = %s", (event_id,))
            event = cursor.fetchone()
            
            return {
                'checkin_id': checkin_id,
                'pike13_id': pike13_id,
                'client_name': client['name'] if client else 'Unknown',
                'event_id': event_id,
                'event_name': event['event_name'] if event else 'Unknown',
                'pike13_visit_id': pike13_visit_id,
                'checkin_time': checkin_time.isoformat(),
                'timestamp': checkin_time.strftime('%Y-%m-%d %H:%M:%S')
            }
            
        except Error as e:
            print(f"✗ Error creating check-in: {e}")
            return None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def create_visit(self, student_id, student_name, event_id, event_name):
        """Alias for backwards compatibility - creates check-in"""
        return self.create_checkin(student_id, event_id)
    
    def update_checkin_with_visit_id(self, checkin_id, pike13_visit_id):
        """Update check-in with Pike13 visit ID after API call"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = """
                UPDATE checkins 
                SET pike13_visit_id = %s 
                WHERE checkin_id = %s
            """
            cursor.execute(query, (pike13_visit_id, checkin_id))
            conn.commit()
            return True
            
        except Error as e:
            print(f"✗ Error updating check-in: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def has_checked_in_today(self, pike13_id, event_id):
        """Check if client has already checked in for this event today"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = """
                SELECT COUNT(*) FROM checkins 
                WHERE pike13_id = %s 
                AND event_id = %s 
                AND DATE(checkin_time) = CURDATE()
            """
            cursor.execute(query, (pike13_id, event_id))
            count = cursor.fetchone()[0]
            return count > 0
            
        except Error as e:
            print(f"✗ Error checking today's check-in: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_todays_checkins(self):
        """Get today's check-ins with client and event details"""
        conn = None
        cursor = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = """
                SELECT 
                    ch.*,
                    c.name as client_name,
                    e.event_name
                FROM checkins ch
                JOIN clients c ON ch.pike13_id = c.pike13_id
                JOIN events e ON ch.event_id = e.event_id
                WHERE DATE(ch.checkin_time) = CURDATE()
                ORDER BY ch.checkin_time DESC
            """
            cursor.execute(query)
            return cursor.fetchall()
            
        except Error as e:
            print(f"✗ Error getting today's check-ins: {e}")
            return []
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def get_visits(self):
        """Alias for backwards compatibility"""
        return self.get_todays_checkins()
    
    def close(self):
        """Close database connections"""
        # Connection pool manages connections automatically
        pass


# Create alias for backwards compatibility
MySQLDatabase = Database
