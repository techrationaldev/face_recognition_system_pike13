#!/usr/bin/env python3
"""
Fresh Migration: Load all data from JSON files to MySQL and remove JSON approach
"""

import sys
import os
import json
from datetime import datetime

# Add project paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'config'))

from mysql_database import MySQLDatabase
import mysql.connector
from db_config import DB_CONFIG

def clear_database():
    """Clear all existing data"""
    print("🧹 Clearing existing data...")
    
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    # Clear all tables
    cursor.execute("DELETE FROM visits")
    cursor.execute("DELETE FROM face_encodings")
    cursor.execute("DELETE FROM events")
    cursor.execute("DELETE FROM students")
    
    conn.commit()
    cursor.close()
    conn.close()
    
    print("✅ Database cleared")

def load_students():
    """Load all students from JSON file"""
    print("👥 Loading students...")
    
    # Load student mapping
    data_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'student_mapping_template.json')
    with open(data_path, 'r') as f:
        students = json.load(f)
    
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    success_count = 0
    for student_name, student_id in students.items():
        try:
            cursor.execute(
                "INSERT INTO students (student_id, name) VALUES (%s, %s)",
                (int(student_id), student_name)
            )
            success_count += 1
        except Exception as e:
            print(f"Error adding student {student_name} (ID: {student_id}): {e}")
    
    conn.commit()
    cursor.close()
    conn.close()
    
    print(f"✅ Loaded {success_count} students out of {len(students)} total")

def load_events():
    """Load all events from JSON file"""
    print("📅 Loading events...")
    
    # Load events
    events_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'events.json')
    with open(events_path, 'r') as f:
        events = json.load(f)
    
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    success_count = 0
    for event in events:
        try:
            # Convert time format from "12:00 AM" to "00:00:00"
            start_time = convert_time_format(event['start_time'])
            end_time = convert_time_format(event['end_time'])
            # derive date portion from start_time (assuming input includes date)
            try:
                from datetime import datetime
                parsed = datetime.strptime(start_time, "%Y-%m-%d %H:%M:%S")
                event_date = parsed.date().isoformat()
                start_time_only = parsed.time().strftime('%H:%M:%S')
            except Exception:
                # Fallback: try if start_time only contains time
                event_date = None
                start_time_only = start_time

            # Insert into trimmed schema (date, start_time, end_time)
            cursor.execute(
                "INSERT INTO events (event_id, event_name, `date`, start_time, end_time, state) VALUES (%s, %s, %s, %s, %s, %s)",
                (int(event['id']), event['name'], event_date, start_time_only, end_time, event['state'])
            )
            success_count += 1
        except Exception as e:
            print(f"Error adding event {event['name']} (ID: {event['id']}): {e}")
    
    conn.commit()
    cursor.close()
    conn.close()
    
    print(f"✅ Loaded {success_count} events out of {len(events)} total")

def convert_time_format(time_str):
    """Convert '2025-10-09 12:00 AM' to '2025-10-09 00:00:00'"""
    try:
        # Parse the time string
        dt = datetime.strptime(time_str, "%Y-%m-%d %I:%M %p")
        # Return in MySQL datetime format
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except:
        # If parsing fails, try to fix common issues
        if "12:00 AM" in time_str:
            return time_str.replace("12:00 AM", "00:00:00")
        elif "12:30 AM" in time_str:
            return time_str.replace("12:30 AM", "00:30:00")
        elif "01:15 AM" in time_str:
            return time_str.replace("01:15 AM", "01:15:00")
        elif "02:15 AM" in time_str:
            return time_str.replace("02:15 AM", "02:15:00")
        elif "03:15 AM" in time_str:
            return time_str.replace("03:15 AM", "03:15:00")
        elif "10:45 PM" in time_str:
            return time_str.replace("10:45 PM", "22:45:00")
        elif "11:30 PM" in time_str:
            return time_str.replace("11:30 PM", "23:30:00")
        else:
            # Default fallback
            return time_str.replace("AM", "").replace("PM", "").strip() + ":00"

def remove_json_approach():
    """Remove JSON file dependencies from the system"""
    print("🗑️  Removing JSON file approach...")
    
    # Update main.py to not load student data from JSON
    main_py_path = os.path.join(os.path.dirname(__file__), '..', 'main.py')
    
    # Read current main.py
    with open(main_py_path, 'r') as f:
        content = f.read()
    
    # Replace the load_students method to load from database
    new_load_students = '''    def load_students(self):
        """Load student mapping from database"""
        try:
            # Get all students from database
            conn = mysql.connector.connect(**DB_CONFIG)
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT student_id, name FROM students")
            students_data = cursor.fetchall()
            cursor.close()
            conn.close()
            
            # Convert to the expected format
            self.students = {str(student['student_id']): student['name'] for student in students_data}
            print(f"Loaded {len(self.students)} students from database")
        except Exception as e:
            print(f"Error loading students from database: {e}")
            self.students = {}'''
    
    # Replace the old load_students method
    import re
    pattern = r'def load_students\(self\):.*?self\.students = \{\}'
    content = re.sub(pattern, new_load_students.strip(), content, flags=re.DOTALL)
    
    # Add necessary imports
    if 'import mysql.connector' not in content:
        content = content.replace('from ui_theme import', 'import mysql.connector\nfrom db_config import DB_CONFIG\nfrom ui_theme import')
    
    # Write back to main.py
    with open(main_py_path, 'w') as f:
        f.write(content)
    
    print("✅ Updated main.py to load students from database")

def verify_data():
    """Verify the loaded data"""
    print("🔍 Verifying loaded data...")
    
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    # Count students
    cursor.execute("SELECT COUNT(*) FROM students")
    student_count = cursor.fetchone()[0]
    
    # Count events
    cursor.execute("SELECT COUNT(*) FROM events")
    event_count = cursor.fetchone()[0]
    
    # Sample some data
    cursor.execute("SELECT name FROM students LIMIT 5")
    sample_students = cursor.fetchall()
    
    cursor.execute("SELECT event_name FROM events LIMIT 3")
    sample_events = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    print(f"📊 Database contains:")
    print(f"   - {student_count} students")
    print(f"   - {event_count} events")
    print(f"   - Sample students: {[s[0] for s in sample_students]}")
    print(f"   - Sample events: {[e[0] for e in sample_events]}")

def main():
    """Main migration function"""
    print("🚀 Starting fresh migration...")
    print("This will:")
    print("  1. Clear all existing data")
    print("  2. Load all students from JSON")
    print("  3. Load all events from JSON")
    print("  4. Remove JSON file dependencies")
    print("  5. System will be 100% MySQL-based")
    
    try:
        clear_database()
        load_students()
        load_events()
        remove_json_approach()
        verify_data()
        
        print("\n🎉 Fresh migration completed successfully!")
        print("✅ System is now 100% MySQL-based")
        print("✅ All student and event data loaded")
        print("✅ JSON file approach completely removed")
        print("\nYou can now:")
        print("  - Register faces (will save to MySQL)")
        print("  - Perform check-ins (will save to MySQL)")
        print("  - View data in phpMyAdmin")
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
