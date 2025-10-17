#!/usr/bin/env python3
"""
Reset MySQL database and migrate data from JSON files
"""

import sys
import os
import json
import pickle
from datetime import datetime

# Add project paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'config'))

from mysql_database import MySQLDatabase
import mysql.connector
from db_config import DB_CONFIG

def reset_database():
    """Reset the database by recreating all tables"""
    print("🔄 Resetting database...")
    
    # Connect directly to MySQL
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    # Read and execute schema
    schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
    with open(schema_path, 'r') as f:
        schema_sql = f.read()
    
    # Execute each statement
    statements = schema_sql.split(';')
    for statement in statements:
        statement = statement.strip()
        if statement:
            try:
                cursor.execute(statement)
                conn.commit()
            except Exception as e:
                print(f"Warning: {e}")
    
    cursor.close()
    conn.close()
    print("✅ Database reset complete")

def migrate_students():
    """Migrate students from JSON file"""
    print("📚 Migrating students...")
    
    # Load student mapping
    data_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'student_mapping_template.json')
    with open(data_path, 'r') as f:
        students = json.load(f)
    
    db = MySQLDatabase()
    
    for student_id, student_name in students.items():
        try:
            db.add_student(int(student_id), student_name)
        except Exception as e:
            print(f"Error adding student {student_id}: {e}")
    
    print(f"✅ Migrated {len(students)} students")

def migrate_events():
    """Migrate events from JSON file"""
    print("📅 Migrating events...")
    
    # Load events
    events_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'events.json')
    if os.path.exists(events_path):
        with open(events_path, 'r') as f:
            events = json.load(f)
    else:
        # Create default events
        events = [
            {
                "id": "259108694",
                "name": "Jr. Warriors White-Yellow",
                "start_time": "2025-10-09 12:00:00",
                "end_time": "2025-10-09 12:30:00",
                "state": "active"
            },
            {
                "id": "260954910",
                "name": "Adult Kickboxing",
                "start_time": "2025-10-09 14:15:00",
                "end_time": "2025-10-09 15:15:00",
                "state": "active"
            },
            {
                "id": "261091504",
                "name": "Warrior Beginner White-Blue",
                "start_time": "2025-10-09 12:30:00",
                "end_time": "2025-10-09 13:15:00",
                "state": "active"
            }
        ]
    
    db = MySQLDatabase()
    
    for event in events:
        try:
            db.create_event(
                int(event['id']),
                event['name'],
                event['start_time'],
                event['end_time'],
                event.get('state', 'active')
            )
        except Exception as e:
            print(f"Error adding event {event['id']}: {e}")
    
    print(f"✅ Migrated {len(events)} events")

def migrate_face_encodings():
    """Migrate face encodings from pickle file"""
    print("👤 Migrating face encodings...")
    
    # Load face encodings
    encodings_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'face_encodings.pkl')
    if os.path.exists(encodings_path):
        with open(encodings_path, 'rb') as f:
            encodings = pickle.load(f)
        
        db = MySQLDatabase()
        
        for student_id, data in encodings.items():
            try:
                if 'face_image' in data:
                    db.save_face_encoding(
                        data['name'],
                        int(student_id),
                        data['face_image']
                    )
            except Exception as e:
                print(f"Error migrating face encoding for {student_id}: {e}")
        
        print(f"✅ Migrated {len(encodings)} face encodings")
    else:
        print("ℹ️  No face encodings file found")

def main():
    """Main migration function"""
    print("🚀 Starting database migration...")
    
    try:
        reset_database()
        migrate_students()
        migrate_events()
        migrate_face_encodings()
        
        print("\n🎉 Migration completed successfully!")
        print("The system is now using MySQL database.")
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
