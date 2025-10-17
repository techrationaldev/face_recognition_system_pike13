"""
Script to add new events to the attendance system database
Date: October 14, 2025
"""

import sys
import os
from datetime import datetime, date, time

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from database.mysql_database import MySQLDatabase

def add_events():
    """Add the 8 events from October 14, 2025"""
    
    # Initialize database connection
    db = MySQLDatabase()
    
    # Today's date: October 14, 2025
    event_date = date(2025, 10, 14)
    
    # Define the events
    events = [
        {
            'event_id': 260964623,
            'event_name': 'Chief Instructor 30 Minute 1 on 1',
            'start_time': datetime.combine(event_date, time(16, 0)),  # 04:00 PM
            'end_time': datetime.combine(event_date, time(16, 30)),   # 04:30 PM
            'staff': 'Dominic Califano',
            'state': 'active'
        },
        {
            'event_id': 260276997,
            'event_name': 'Jr. Warriors White-Yellow',
            'start_time': datetime.combine(event_date, time(16, 30)),  # 04:30 PM
            'end_time': datetime.combine(event_date, time(17, 0)),     # 05:00 PM
            'staff': 'Dominic Califano, Nikith Muralikrishnan',
            'state': 'active'
        },
        {
            'event_id': 261089759,
            'event_name': 'Jr. Warrior Orange and Up',
            'start_time': datetime.combine(event_date, time(17, 0)),   # 05:00 PM
            'end_time': datetime.combine(event_date, time(17, 30)),    # 05:30 PM
            'staff': 'Dominic Califano, Nikith Muralikrishnan',
            'state': 'active'
        },
        {
            'event_id': 260382728,
            'event_name': 'Warrior Advanced Blue Stripe-Brown',
            'start_time': datetime.combine(event_date, time(17, 30)),  # 05:30 PM
            'end_time': datetime.combine(event_date, time(18, 15)),    # 06:15 PM
            'staff': 'Dominic Califano, Nikith Muralikrishnan',
            'state': 'active'
        },
        {
            'event_id': 260966242,
            'event_name': '30 Minute One on One',
            'start_time': datetime.combine(event_date, time(18, 0)),   # 06:00 PM
            'end_time': datetime.combine(event_date, time(18, 30)),    # 06:30 PM
            'staff': 'Pranavi Yadlapalli',
            'state': 'cancelled'  # This event was canceled
        },
        {
            'event_id': 260033702,
            'event_name': 'Warrior Beginner White-Blue',
            'start_time': datetime.combine(event_date, time(18, 15)),  # 06:15 PM
            'end_time': datetime.combine(event_date, time(19, 0)),     # 07:00 PM
            'staff': 'Dominic Califano, Nikith Muralikrishnan',
            'state': 'active'
        },
        {
            'event_id': 260966520,
            'event_name': '30 Minute One on One',
            'start_time': datetime.combine(event_date, time(18, 30)),  # 06:30 PM
            'end_time': datetime.combine(event_date, time(19, 0)),     # 07:00 PM
            'staff': 'Pranavi Yadlapalli',
            'state': 'cancelled'  # This event was canceled
        },
        {
            'event_id': 260029999,
            'event_name': 'Adult Kickboxing',
            'start_time': datetime.combine(event_date, time(19, 0)),   # 07:00 PM
            'end_time': datetime.combine(event_date, time(20, 30)),    # 08:30 PM
            'staff': 'Peter Califano',
            'state': 'active'
        }
    ]
    
    print("=" * 80)
    print("Adding Events to Database - October 14, 2025")
    print("=" * 80)
    print()
    
    success_count = 0
    error_count = 0
    
    for i, event in enumerate(events, 1):
        try:
            # Use the create_event method from MySQLDatabase
            result = db.create_event(
                event_id=event['event_id'],
                event_name=event['event_name'],
                start_time=event['start_time'],
                end_time=event['end_time'],
                state=event['state']
            )
            
            if result:
                status = "CANCELLED" if event['state'] == 'cancelled' else "ACTIVE"
                print(f"✓ Event {i}/8: {event['event_name']}")
                print(f"  ID: {event['event_id']}")
                print(f"  Time: {event['start_time'].strftime('%I:%M %p')} - {event['end_time'].strftime('%I:%M %p')}")
                print(f"  Staff: {event['staff']}")
                print(f"  Status: {status}")
                print()
                success_count += 1
            else:
                print(f"✗ Failed to add event {i}: {event['event_name']}")
                error_count += 1
                
        except Exception as e:
            print(f"✗ Error adding event {i} ({event['event_name']}): {e}")
            error_count += 1
    
    print("=" * 80)
    print(f"Summary: {success_count} events added successfully, {error_count} errors")
    print("=" * 80)
    
    # Display all events in the database
    print("\nCurrent events in database:")
    print("-" * 80)
    events_in_db = db.get_events()
    
    if events_in_db:
        for event in events_in_db[:10]:  # Show latest 10 events
            status = event.get('state', 'N/A').upper()
            print(f"ID: {event['id']} | {event['name']}")
            print(f"  Time: {event['start_time']} - {event['end_time']}")
            print(f"  Status: {status}")
            print()
    else:
        print("No events found in database")
    
    db.close()

if __name__ == "__main__":
    try:
        add_events()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
