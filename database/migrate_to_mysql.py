"""
Migration script to move data from JSON files to MySQL database
"""

import json
import os
import sys
from datetime import datetime
import pickle
import numpy as np

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mysql_database import MySQLDatabase

def migrate_students(db):
    """Migrate students from JSON to MySQL"""
    print("Migrating students...")
    
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
    student_file = os.path.join(data_dir, 'student_mapping_template.json')
    
    if os.path.exists(student_file):
        with open(student_file, 'r') as f:
            students = json.load(f)
        
        for name, student_id in students.items():
            try:
                db.add_student(int(student_id), name)
                print(f"Added student: {name} ({student_id})")
            except Exception as e:
                print(f"Error adding student {name}: {e}")
    
    print("Students migration completed!")

def migrate_events(db):
    """Migrate events from JSON to MySQL"""
    print("Migrating events...")
    
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
    events_file = os.path.join(data_dir, 'events.json')
    
    if os.path.exists(events_file):
        with open(events_file, 'r') as f:
            events = json.load(f)
        
        for event in events:
            try:
                # Handle different field names
                event_id = event.get('id') or event.get('event_id')
                event_name = event.get('name') or event.get('event_name')
                
                # Parse datetime strings - handle different formats
                start_time_str = event.get('start_time')
                end_time_str = event.get('end_time')
                
                if start_time_str:
                    # Try different datetime formats
                    try:
                        start_time = datetime.fromisoformat(start_time_str.replace('Z', '+00:00'))
                    except:
                        try:
                            start_time = datetime.strptime(start_time_str, '%Y-%m-%d %I:%M %p')
                        except:
                            start_time = datetime.strptime(start_time_str, '%Y-%m-%d %H:%M')
                else:
                    start_time = datetime.now()
                
                if end_time_str:
                    try:
                        end_time = datetime.fromisoformat(end_time_str.replace('Z', '+00:00'))
                    except:
                        try:
                            end_time = datetime.strptime(end_time_str, '%Y-%m-%d %I:%M %p')
                        except:
                            end_time = datetime.strptime(end_time_str, '%Y-%m-%d %H:%M')
                else:
                    end_time = start_time
                
                if event_id and event_name:
                    db.create_event(
                        int(event_id),
                        event_name,
                        start_time,
                        end_time,
                        event.get('state', 'active')
                    )
                    print(f"Added event: {event_name} ({event_id})")
                else:
                    print(f"Skipping event with missing data: {event}")
            except Exception as e:
                print(f"Error adding event: {e}")
                print(f"Event data: {event}")
    
    print("Events migration completed!")

def migrate_face_encodings(db):
    """Migrate face encodings from pickle files to MySQL"""
    print("Migrating face encodings...")
    
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
    encodings_file = os.path.join(data_dir, 'face_encodings.pkl')
    
    if os.path.exists(encodings_file):
        try:
            with open(encodings_file, 'rb') as f:
                encodings = pickle.load(f)
            
            for student_id, data in encodings.items():
                if 'face_image' in data:
                    try:
                        # Ensure student exists first
                        db.add_student(int(data['id']), data['name'])
                        
                        # Save face encoding
                        db.save_face_encoding(int(data['id']), data['face_image'])
                        print(f"Added face encoding for: {data['name']} ({data['id']})")
                    except Exception as e:
                        print(f"Error adding face encoding for {data['name']}: {e}")
        except Exception as e:
            print(f"Error loading face encodings: {e}")
    
    print("Face encodings migration completed!")

def migrate_visits(db):
    """Migrate visits from JSON to MySQL"""
    print("Migrating visits...")
    
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
    visits_file = os.path.join(data_dir, 'visits.json')
    
    if os.path.exists(visits_file):
        with open(visits_file, 'r') as f:
            visits = json.load(f)
        
        for visit in visits:
            try:
                # First ensure student and event exist
                db.add_student(visit['student_id'], visit['student_name'])
                
                # Parse datetime - handle different formats
                checkin_time_str = visit.get('checkin_time')
                if checkin_time_str:
                    try:
                        checkin_time = datetime.fromisoformat(checkin_time_str)
                    except:
                        try:
                            checkin_time = datetime.strptime(checkin_time_str, '%Y-%m-%dT%H:%M:%S')
                        except:
                            checkin_time = datetime.strptime(checkin_time_str, '%Y-%m-%d %H:%M:%S')
                else:
                    checkin_time = datetime.now()
                
                # Create event if not exists
                db.create_event(
                    visit['event_id'],
                    visit['event_name'],
                    checkin_time,  # Use checkin time as start time
                    checkin_time,  # Use checkin time as end time
                    'completed'
                )
                
                # Create visit
                db.create_visit(
                    visit['student_id'],
                    visit['student_name'],
                    visit['event_id'],
                    visit['event_name']
                )
                print(f"Added visit: {visit['student_name']} - {visit['event_name']}")
            except Exception as e:
                print(f"Error adding visit: {e}")
                print(f"Visit data: {visit}")
    
    print("Visits migration completed!")

def main():
    """Main migration function"""
    print("=" * 50)
    print("Starting migration to MySQL database...")
    print("=" * 50)
    
    try:
        # Initialize MySQL database
        db = MySQLDatabase()
        
        # Run migrations
        migrate_students(db)
        print()
        
        migrate_events(db)
        print()
        
        migrate_face_encodings(db)
        print()
        
        migrate_visits(db)
        print()
        
        # Get statistics
        print("=" * 50)
        print("Migration Statistics:")
        print(f"Registered faces: {db.get_registered_count()}")
        
        events = db.get_events()
        print(f"Total events: {len(events)}")
        
        visits = db.get_visits()
        print(f"Total visits: {len(visits)}")
        
        print("=" * 50)
        print("Migration completed successfully!")
        
    except Exception as e:
        print(f"Migration failed: {e}")
        print("Please ensure:")
        print("1. MySQL is running on port 3307")
        print("2. Database 'attendance_system' exists")
        print("3. You have run schema.sql to create tables")
        print("4. Update db_config.py with correct credentials")

if __name__ == "__main__":
    main()
