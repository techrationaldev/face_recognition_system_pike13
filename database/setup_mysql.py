#!/usr/bin/env python3
"""
Setup script for MySQL database
Run this to initialize the database with tables and sample data
"""

import mysql.connector
from mysql.connector import Error
import sys
from db_config import DB_CONFIG

def create_database():
    """Create the database if it doesn't exist"""
    try:
        # Connect without specifying database
        config = DB_CONFIG.copy()
        database_name = config.pop('database')
        
        conn = mysql.connector.connect(**config)
        cursor = conn.cursor()
        
        # Create database if not exists
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {database_name} "
                      f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        print(f"✓ Database '{database_name}' ready")
        
        cursor.close()
        conn.close()
        return True
        
    except Error as e:
        print(f"✗ Error creating database: {e}")
        return False

def execute_schema():
    """Execute the schema.sql file"""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Read schema file
        with open('schema.sql', 'r') as f:
            schema = f.read()
        
        # Split by delimiter and execute each statement
        statements = [s.strip() for s in schema.split(';') if s.strip()]
        
        for statement in statements:
            if statement:
                try:
                    cursor.execute(statement)
                    conn.commit()
                except Error as e:
                    if "already exists" in str(e).lower():
                        continue
                    else:
                        print(f"Warning: {e}")
        
        print("✓ Database schema created successfully")
        
        cursor.close()
        conn.close()
        return True
        
    except Error as e:
        print(f"✗ Error executing schema: {e}")
        return False

def test_connection():
    """Test the database connection"""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Test query
        cursor.execute("SELECT VERSION()")
        version = cursor.fetchone()
        print(f"✓ Connected to MySQL {version[0]}")
        
        # Check tables
        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.tables 
            WHERE table_schema = %s
        """, (DB_CONFIG['database'],))
        
        table_count = cursor.fetchone()[0]
        print(f"✓ Found {table_count} tables in database")
        
        cursor.close()
        conn.close()
        return True
        
    except Error as e:
        print(f"✗ Connection test failed: {e}")
        return False

def main():
    """Main setup function"""
    print("=" * 50)
    print("MySQL Database Setup for Face Recognition System")
    print("=" * 50)
    print(f"Database: {DB_CONFIG['database']}")
    print(f"Host: {DB_CONFIG['host']}:{DB_CONFIG['port']}")
    print("=" * 50)
    
    # Step 1: Create database
    print("\n1. Creating database...")
    if not create_database():
        print("Failed to create database. Please check your MySQL configuration.")
        sys.exit(1)
    
    # Step 2: Execute schema
    print("\n2. Creating tables...")
    if not execute_schema():
        print("Failed to create tables. Please check schema.sql file.")
        sys.exit(1)
    
    # Step 3: Test connection
    print("\n3. Testing connection...")
    if not test_connection():
        print("Connection test failed.")
        sys.exit(1)
    
    print("\n" + "=" * 50)
    print("✓ Setup completed successfully!")
    print("=" * 50)
    print("\nNext steps:")
    print("1. Run 'python migrate_to_mysql.py' to import existing data")
    print("2. Run 'python app_server.py' to start the API server")
    print("3. Update your application to use MySQLDatabase instead of Database")

if __name__ == "__main__":
    main()
