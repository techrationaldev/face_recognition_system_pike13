#!/usr/bin/env python3
"""
Script to clear all events and add fresh event data
"""

import sys
from pathlib import Path

# Add the parent directory to the path
sys.path.append(str(Path(__file__).parent.parent))

from database.mysql_database import MySQLDatabase
from datetime import datetime, time

# Today's date for events
today = datetime.now().date()

# Event data to add
events = [
    {
        'id': '260964623',
        'name': 'Chief Instructor 30 Minute 1 on 1',
        'start_time': datetime.combine(today, time(16, 0)),  # 4:00 PM
        'end_time': datetime.combine(today, time(16, 30)),   # 4:30 PM
        'staff': 'Dominic Califano',
        'state': 'active'
    },
    {
        'id': '260276997',
        'name': 'Jr. Warriors White-Yellow',
        'start_time': datetime.combine(today, time(16, 30)),  # 4:30 PM
        'end_time': datetime.combine(today, time(17, 0)),     # 5:00 PM
        'staff': 'Dominic Califano, Nikith Muralikrishnan',
        'state': 'active'
    },
    {
        'id': '261089759',
        'name': 'Jr. Warrior Orange and Up',
        'start_time': datetime.combine(today, time(17, 0)),   # 5:00 PM
        'end_time': datetime.combine(today, time(17, 30)),    # 5:30 PM
        'staff': 'Dominic Califano, Nikith Muralikrishnan',
        'state': 'active'
    },
    {
        'id': '260382728',
        'name': 'Warrior Advanced Blue Stripe-Brown',
        'start_time': datetime.combine(today, time(17, 30)),  # 5:30 PM
        'end_time': datetime.combine(today, time(18, 15)),    # 6:15 PM
        'staff': 'Dominic Califano, Nikith Muralikrishnan',
        'state': 'active'
    },
    {
        'id': '260966242',
        'name': '30 Minute One on One',
        'start_time': datetime.combine(today, time(18, 0)),   # 6:00 PM
        'end_time': datetime.combine(today, time(18, 30)),    # 6:30 PM
        'staff': 'Pranavi Yadlapalli',
        'state': 'canceled'
    },
    {
        'id': '260033702',
        'name': 'Warrior Beginner White-Blue',
        'start_time': datetime.combine(today, time(18, 15)),  # 6:15 PM
        'end_time': datetime.combine(today, time(19, 0)),     # 7:00 PM
        'staff': 'Dominic Califano, Nikith Muralikrishnan',
        'state': 'active'
    },
    {
        'id': '260966520',
        'name': '30 Minute One on One',
        'start_time': datetime.combine(today, time(18, 30)),  # 6:30 PM
        'end_time': datetime.combine(today, time(19, 0)),     # 7:00 PM
        'staff': 'Pranavi Yadlapalli',
        'state': 'active'
    },
    {
        'id': '260029999',
        'name': 'Adult Kickboxing',
        'start_time': datetime.combine(today, time(19, 0)),   # 7:00 PM
        'end_time': datetime.combine(today, time(20, 30)),    # 8:30 PM
        'staff': 'Peter Califano',
        'state': 'active'
    }
]

def refresh_events():
    """Clear all existing events and add new ones"""
    db = MySQLDatabase()
    conn = None
    cursor = None
    
    try:
        print("Clearing all existing events...")
        conn = db.get_connection()
        cursor = conn.cursor()
        
        # Delete all events (this will cascade to visits if foreign key constraints exist)
        cursor.execute("DELETE FROM events")
        conn.commit()
        print(f"✓ Cleared all existing events")
        
        # Add new events
        print("\nAdding new events...")
        for event in events:
            success = db.create_event(
                event_id=event['id'],
                event_name=event['name'],
                start_time=event['start_time'],
                end_time=event['end_time'],
                state=event['state']
            )
            
            if success:
                # Format times for display
                start_display = event['start_time'].strftime('%I:%M %p')
                end_display = event['end_time'].strftime('%I:%M %p')
                status = " (Canceled)" if event['state'] == 'canceled' else ""
                print(f"✓ Added: {event['name']}{status}")
                print(f"  Time: {start_display} - {end_display}")
                print(f"  Staff: {event['staff']}")
            else:
                print(f"✗ Failed to add: {event['name']}")
        
        print("\n" + "="*50)
        print("Database refresh completed successfully!")
        print("="*50)
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
        db.close()

if __name__ == "__main__":
    refresh_events()
