#!/usr/bin/env python3
"""
Python migration: Trim `events` table to only `date`, `start_time`, `end_time`.
This uses the project's `db_config.DB_CONFIG` for connection info.

Usage:
  cd face_rec
  python3 database/migrations/2025_10_14_trim_events_columns.py

This script will:
  - Optionally run `mysqldump` to back up the `events` table (if mysqldump is found and user agrees)
  - Add temporary columns (event_date_tmp, start_time_tmp, end_time_tmp)
  - Populate them from existing DATETIME columns
  - Drop unwanted columns (event_type, start_time, end_time, start_date, start_time_only, end_date, end_time_only, location, description, max_attendees)
  - Rename temps to final columns `date`, `start_time`, `end_time`

Warning: This is destructive DDL. Backup your data before running.
"""

import os
import sys
import subprocess
import shutil
import time
import mysql.connector
from mysql.connector import Error

# Add project config path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
try:
    from db_config import DB_CONFIG
except Exception as e:
    print("Could not import DB_CONFIG from config/db_config.py:", e)
    sys.exit(1)

BACKUP_FILENAME = f"events_backup_{int(time.time())}.sql"
DRY_RUN = False

LOG_PREFIX = "[migrate-events]"


def run_backup_if_possible():
    """Try to create a mysqldump backup if mysqldump is available and user agrees."""
    mysqldump = shutil.which('mysqldump')
    if not mysqldump:
        print(LOG_PREFIX, "mysqldump not found on PATH; skipping automatic dump. Please back up manually if needed.")
        return False

    answer = input(LOG_PREFIX + " Found mysqldump. Create a backup of `events` table now? [y/N]: ")
    if answer.lower() != 'y':
        print(LOG_PREFIX, "Skipping automatic dump.")
        return False

    # Build dump command
    user = DB_CONFIG.get('user') or DB_CONFIG.get('username')
    password = DB_CONFIG.get('password')
    host = DB_CONFIG.get('host', '127.0.0.1')
    database = DB_CONFIG.get('database')

    cmd = [mysqldump, '-h', host]
    if user:
        cmd += ['-u', user]
    if password:
        # Use env var to avoid password in `ps` - many mysqldump users accept passing via `-pPASSWORD` though
        cmd += [f'-p{password}']
    cmd += [database, 'events']

    try:
        print(LOG_PREFIX, "Running:", ' '.join(cmd))
        with open(BACKUP_FILENAME, 'wb') as out:
            subprocess.check_call(cmd, stdout=out)
        print(LOG_PREFIX, "Backup written to", BACKUP_FILENAME)
        return True
    except subprocess.CalledProcessError as e:
        print(LOG_PREFIX, "mysqldump failed:", e)
        return False


def run_sql(conn, sql, params=None, verbose=True):
    cursor = conn.cursor()
    try:
        if verbose:
            print(LOG_PREFIX, "Executing SQL:")
            print(sql)
        cursor.execute(sql, params or ())
        return cursor
    except Error as e:
        print(LOG_PREFIX, "SQL error:", e)
        raise


def main():
    print(LOG_PREFIX, "Starting migration to trim events table columns")

    # Optionally backup
    try:
        run_backup_if_possible()
    except Exception as e:
        print(LOG_PREFIX, "Backup step failed (continuing):", e)

    conn = None
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        conn.autocommit = False
        print(LOG_PREFIX, "Connected to DB")

        # 1) Add temp columns if not exists
        try:
            run_sql(conn, "ALTER TABLE events ADD COLUMN IF NOT EXISTS event_date_tmp DATE DEFAULT NULL")
        except Error:
            # Older MySQL may not support IF NOT EXISTS; try without it and ignore duplicate errors
            try:
                run_sql(conn, "ALTER TABLE events ADD COLUMN event_date_tmp DATE DEFAULT NULL")
            except Error as e:
                print(LOG_PREFIX, "Could not add event_date_tmp (might already exist):", e)

        try:
            run_sql(conn, "ALTER TABLE events ADD COLUMN IF NOT EXISTS start_time_tmp TIME DEFAULT NULL")
        except Error:
            try:
                run_sql(conn, "ALTER TABLE events ADD COLUMN start_time_tmp TIME DEFAULT NULL")
            except Error as e:
                print(LOG_PREFIX, "Could not add start_time_tmp (might already exist):", e)

        try:
            run_sql(conn, "ALTER TABLE events ADD COLUMN IF NOT EXISTS end_time_tmp TIME DEFAULT NULL")
        except Error:
            try:
                run_sql(conn, "ALTER TABLE events ADD COLUMN end_time_tmp TIME DEFAULT NULL")
            except Error as e:
                print(LOG_PREFIX, "Could not add end_time_tmp (might already exist):", e)

        conn.commit()

        # 2) Populate temps from existing DATETIME columns
        update_sql = """
            UPDATE events
            SET event_date_tmp = COALESCE(DATE(start_time), event_date_tmp),
                start_time_tmp = COALESCE(TIME(start_time), start_time_tmp),
                end_time_tmp = COALESCE(TIME(end_time), end_time_tmp)
            WHERE (start_time IS NOT NULL OR end_time IS NOT NULL)
        """
        run_sql(conn, update_sql)
        conn.commit()
        print(LOG_PREFIX, "Temporary columns populated from existing datetimes")

        # 3) Drop unwanted columns: event_type, start_time (legacy), end_time (legacy), start_date, start_time_only, end_date, end_time_only, location, description, max_attendees
        # Work around older MySQL lacking DROP COLUMN IF EXISTS by checking information_schema
        cursor = conn.cursor()
        cursor.execute("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME='events'", (DB_CONFIG['database'],))
        existing_columns = set(r[0] for r in cursor.fetchall())

        columns_to_drop = ['event_type', 'start_time', 'end_time', 'start_date', 'start_time_only', 'end_date', 'end_time_only', 'location', 'description', 'max_attendees']
        drop_list = [c for c in columns_to_drop if c in existing_columns]

        if drop_list:
            # Build ALTER statement
            alter_stmt = 'ALTER TABLE events ' + ', '.join(f'DROP COLUMN `{c}`' for c in drop_list)
            print(LOG_PREFIX, "Dropping columns:", drop_list)
            run_sql(conn, alter_stmt)
            conn.commit()
        else:
            print(LOG_PREFIX, "No unwanted columns found to drop")

        # 4) Rename temporary columns to final names (use CHANGE to preserve types)
        # If final names already exist, we will drop the tmp columns instead
        cursor.execute("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME='events'", (DB_CONFIG['database'],))
        existing_columns = set(r[0] for r in cursor.fetchall())

        rename_ops = []
        if 'date' not in existing_columns:
            rename_ops.append("CHANGE COLUMN event_date_tmp `date` DATE DEFAULT NULL")
        else:
            print(LOG_PREFIX, "Target column `date` already exists; dropping event_date_tmp")
            if 'event_date_tmp' in existing_columns:
                run_sql(conn, "ALTER TABLE events DROP COLUMN event_date_tmp")

        if 'start_time' not in existing_columns:
            rename_ops.append("CHANGE COLUMN start_time_tmp `start_time` TIME DEFAULT NULL")
        else:
            print(LOG_PREFIX, "Target column `start_time` already exists; dropping start_time_tmp")
            if 'start_time_tmp' in existing_columns:
                run_sql(conn, "ALTER TABLE events DROP COLUMN start_time_tmp")

        if 'end_time' not in existing_columns:
            rename_ops.append("CHANGE COLUMN end_time_tmp `end_time` TIME DEFAULT NULL")
        else:
            print(LOG_PREFIX, "Target column `end_time` already exists; dropping end_time_tmp")
            if 'end_time_tmp' in existing_columns:
                run_sql(conn, "ALTER TABLE events DROP COLUMN end_time_tmp")

        if rename_ops:
            alter_stmt = 'ALTER TABLE events ' + ', '.join(rename_ops)
            run_sql(conn, alter_stmt)
            conn.commit()
            print(LOG_PREFIX, "Renamed temporary columns to final names")
        else:
            print(LOG_PREFIX, "No rename operations needed")

        print(LOG_PREFIX, "Migration completed successfully")

    except Exception as e:
        print(LOG_PREFIX, "Migration failed:", e)
        if conn:
            print(LOG_PREFIX, "Attempting to rollback transaction")
            try:
                conn.rollback()
            except Exception:
                pass
        print(LOG_PREFIX, "See backup or manual restoration if needed")
        sys.exit(2)
    finally:
        if conn:
            conn.close()


if __name__ == '__main__':
    main()
