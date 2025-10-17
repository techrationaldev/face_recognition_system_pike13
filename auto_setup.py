#!/usr/bin/env python3
"""
Auto Setup Script for Pike13 Face Recognition System
Creates database, tables, and syncs data from Pike13 API
"""

import sys
import os
import mysql.connector
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Add project directories to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'config'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'api'))

from db_config import DB_CONFIG
from pike13_client import Pike13Client

def print_header(text):
    """Print formatted header"""
    print("\n" + "="*70)
    print(f"  {text}")
    print("="*70)

def print_step(step_num, text):
    """Print step number"""
    print(f"\n[{step_num}] {text}")
    print("-"*70)

def create_database():
    """Create database if it doesn't exist"""
    print_step(1, "Creating Database")
    
    try:
        # Connect without database
        conn_config = DB_CONFIG.copy()
        db_name = conn_config.pop('database')
        
        conn = mysql.connector.connect(**conn_config)
        cursor = conn.cursor()
        
        # Create database
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name}")
        print(f"✓ Database '{db_name}' created/verified")
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"✗ Error creating database: {e}")
        return False

def create_tables():
    """Create tables from schema file"""
    print_step(2, "Creating Tables")
    
    try:
        # Connect to database
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        print(f"   Connected to database: {DB_CONFIG['database']} on {DB_CONFIG['host']}")
        
        # Create tables directly (don't rely on SQL file parsing)
        tables_sql = [
            """
            CREATE TABLE IF NOT EXISTS clients (
                pike13_id INT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                email VARCHAR(255),
                phone VARCHAR(20),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_name (name),
                INDEX idx_email (email)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS events (
                event_id INT PRIMARY KEY,
                event_name VARCHAR(255) NOT NULL,
                state ENUM('active', 'cancelled', 'completed') DEFAULT 'active',
                created_at DATETIME DEFAULT NULL,
                updated_at DATETIME DEFAULT NULL,
                date DATE NOT NULL,
                start_time TIME NOT NULL,
                end_time TIME NOT NULL,
                INDEX idx_event_name (event_name),
                INDEX idx_date (date),
                INDEX idx_state (state),
                INDEX idx_start_time (start_time)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS face_encodings (
                id INT AUTO_INCREMENT PRIMARY KEY,
                pike13_id INT NOT NULL UNIQUE,
                face_encoding LONGBLOB NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (pike13_id) REFERENCES clients(pike13_id) ON DELETE CASCADE,
                INDEX idx_pike13_id (pike13_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS checkins (
                checkin_id VARCHAR(36) PRIMARY KEY,
                pike13_id INT NOT NULL,
                event_id INT NOT NULL,
                pike13_visit_id INT DEFAULT NULL,
                checkin_time DATETIME NOT NULL,
                status ENUM('completed', 'pending', 'failed') DEFAULT 'completed',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (pike13_id) REFERENCES clients(pike13_id) ON DELETE CASCADE,
                FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
                INDEX idx_pike13_id (pike13_id),
                INDEX idx_event_id (event_id),
                INDEX idx_checkin_time (checkin_time),
                INDEX idx_status (status)
            )
            """
        ]
        
        table_names = ['clients', 'events', 'face_encodings', 'checkins']
        
        for i, sql in enumerate(tables_sql):
            try:
                cursor.execute(sql)
                conn.commit()
                print(f"   ✓ Created table: {table_names[i]}")
            except mysql.connector.Error as e:
                if e.errno == 1050:  # Table already exists
                    print(f"   ℹ Table '{table_names[i]}' already exists")
                else:
                    print(f"   ✗ Error creating table '{table_names[i]}': {e}")
                    raise
        
        # Verify tables were created
        cursor.execute("SHOW TABLES")
        tables = [table[0] for table in cursor.fetchall()]
        print(f"   Tables in database: {tables}")
        
        required_tables = ['clients', 'events', 'face_encodings', 'checkins']
        missing = [t for t in required_tables if t not in tables]
        
        cursor.close()
        conn.close()
        
        if missing:
            print(f"✗ Missing tables after creation: {missing}")
            return False
        
        print("✓ Tables created successfully")
        print("  - clients")
        print("  - events")
        print("  - face_encodings")
        print("  - checkins")
        return True
        
    except Exception as e:
        print(f"✗ Error creating tables: {e}")
        import traceback
        traceback.print_exc()
        return False

def sync_clients_from_pike13(pike13_client):
    """Sync clients from Pike13 API"""
    print_step(3, "Syncing Clients from Pike13")
    
    try:
        # Get people from Pike13
        print("   Fetching clients from Pike13 API...")
        people = pike13_client.search_people(per_page=100)
        
        if not people:
            print("⚠ No clients found in Pike13")
            return True
        
        print(f"   Found {len(people)} clients in Pike13")
        
        # Connect to database (fresh connection after table creation)
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        print(f"   Connected to database: {DB_CONFIG['database']} on {DB_CONFIG['host']}")
        
        # Verify table exists
        cursor.execute("SHOW TABLES")
        all_tables = [table[0] for table in cursor.fetchall()]
        print(f"   Available tables: {all_tables}")
        
        if 'clients' not in all_tables:
            print("✗ Clients table not found!")
            print("   Please check database permissions and table creation.")
            cursor.close()
            conn.close()
            return False
        
        # Insert/update clients using INSERT ... ON DUPLICATE KEY UPDATE
        inserted = 0
        updated = 0
        
        for person in people:
            pike13_id = person.get('id')
            name = person.get('name', 'Unknown')
            email = person.get('email', '')
            phone = person.get('phone', '')
            
            # Use INSERT ... ON DUPLICATE KEY UPDATE to handle both insert and update
            cursor.execute("""
                INSERT INTO clients (pike13_id, name, email, phone, created_at, updated_at)
                VALUES (%s, %s, %s, %s, NOW(), NOW())
                ON DUPLICATE KEY UPDATE
                    name = VALUES(name),
                    email = VALUES(email),
                    phone = VALUES(phone),
                    updated_at = NOW()
            """, (pike13_id, name, email, phone))
            
            # Check if it was an insert or update
            if cursor.rowcount == 1:
                inserted += 1
            elif cursor.rowcount == 2:
                updated += 1
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"✓ Clients synced successfully")
        print(f"  - {inserted} new clients added")
        print(f"  - {updated} clients updated")
        return True
        
    except Exception as e:
        print(f"✗ Error syncing clients: {e}")
        return False

def sync_events_from_pike13(pike13_client):
    """Sync events from Pike13 API - Clears and refreshes all events"""
    print_step(4, "Syncing Events from Pike13")
    
    try:
        # Get events for next 7 days
        print("   Fetching events from Pike13 API (next 7 days)...")
        
        from_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        to_date = from_date + timedelta(days=7)
        
        occurrences = pike13_client.get_event_occurrences(
            from_date=from_date,
            to_date=to_date,
            state=None  # Get all states
        )
        
        if not occurrences:
            print("⚠ No events found in Pike13")
            return True
        
        print(f"   Found {len(occurrences)} events in Pike13")
        
        # Connect to database (fresh connection after table creation)
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        print(f"   Connected to database: {DB_CONFIG['database']} on {DB_CONFIG['host']}")
        
        # Verify table exists
        cursor.execute("SHOW TABLES")
        all_tables = [table[0] for table in cursor.fetchall()]
        print(f"   Available tables: {all_tables}")
        
        if 'events' not in all_tables:
            print("✗ Events table not found!")
            print("   Please check database permissions and table creation.")
            cursor.close()
            conn.close()
            return False
        
        # CLEAR existing events table to avoid duplicates
        print("   Clearing old events data...")
        cursor.execute("DELETE FROM events")
        conn.commit()
        print("   ✓ Old events cleared")
        
        # Insert fresh events data
        inserted = 0
        
        for occ in occurrences:
            event_id = occ.get('id')
            event_name = occ.get('name', 'Unknown Event')
            state = occ.get('state', 'active')
            start_at = occ.get('start_at', '')
            end_at = occ.get('end_at', '')
            
            # Parse datetime
            try:
                start_dt = datetime.fromisoformat(start_at.replace('Z', '+00:00'))
                end_dt = datetime.fromisoformat(end_at.replace('Z', '+00:00'))
                
                event_date = start_dt.date()
                start_time = start_dt.time()
                end_time = end_dt.time()
                
                # Insert fresh event (table was cleared, so all are new inserts)
                cursor.execute("""
                    INSERT INTO events (event_id, event_name, state, date, start_time, end_time, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
                """, (event_id, event_name, state, event_date, start_time, end_time))
                
                inserted += 1
                    
            except Exception as parse_error:
                print(f"⚠ Failed to parse event {event_id}: {parse_error}")
                continue
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"✓ Events synced successfully")
        print(f"  - {inserted} events loaded (fresh data)")
        return True
        
    except Exception as e:
        print(f"✗ Error syncing events: {e}")
        return False

def verify_setup():
    """Verify database setup"""
    print_step(5, "Verifying Setup")
    
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Check tables
        cursor.execute("SHOW TABLES")
        tables = [table[0] for table in cursor.fetchall()]
        
        required_tables = ['clients', 'events', 'face_encodings', 'checkins']
        missing_tables = [t for t in required_tables if t not in tables]
        
        if missing_tables:
            print(f"✗ Missing tables: {', '.join(missing_tables)}")
            return False
        
        print("✓ All required tables exist")
        
        # Count records
        cursor.execute("SELECT COUNT(*) FROM clients")
        client_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM events")
        event_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM face_encodings")
        encoding_count = cursor.fetchone()[0]
        
        print(f"\n📊 Database Statistics:")
        print(f"  - Clients: {client_count}")
        print(f"  - Events: {event_count}")
        print(f"  - Face Encodings: {encoding_count}")
        
        cursor.close()
        conn.close()
        
        return True
        
    except Exception as e:
        print(f"✗ Error verifying setup: {e}")
        return False

def main():
    """Main setup function"""
    print_header("Pike13 Face Recognition System - Auto Setup")
    
    # Load environment variables
    load_dotenv()
    
    # Step 1: Create database
    if not create_database():
        print("\n❌ Setup failed at database creation")
        return False
    
    # Step 2: Create tables
    if not create_tables():
        print("\n❌ Setup failed at table creation")
        return False
    
    # Step 3 & 4: Sync data from Pike13
    try:
        print("\n🔗 Initializing Pike13 API client...")
        pike13_client = Pike13Client()
        print("✓ Pike13 API client initialized")
        
        if not sync_clients_from_pike13(pike13_client):
            print("\n⚠ Warning: Client sync failed, but continuing...")
        
        if not sync_events_from_pike13(pike13_client):
            print("\n⚠ Warning: Event sync failed, but continuing...")
            
    except Exception as e:
        print(f"\n⚠ Pike13 sync skipped: {e}")
        print("  You can sync data later from the application")
    
    # Step 5: Verify setup
    if not verify_setup():
        print("\n❌ Setup verification failed")
        return False
    
    # Success!
    print_header("Setup Complete! 🎉")
    print("\n✅ Your Pike13 Face Recognition System is ready to use!")
    print("\nNext steps:")
    print("  1. Run: python main.py")
    print("  2. Register student faces")
    print("  3. Start checking in students")
    print("\n" + "="*70 + "\n")
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠ Setup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Setup failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
