-- Migration: Trim `events` table to only have `date`, `start_time`, `end_time` (keep event_id, event_name, state, created_at, updated_at)
-- Created: 2025-10-14
-- IMPORTANT: Backup your `events` table before running this migration.
-- Example backup:
--   mysqldump -u <user> -p <database> events > events_backup_2025_10_14.sql

-- This migration will:
-- 1) Add temporary date/time columns
-- 2) Populate them from existing DATETIME fields (start_time, end_time)
-- 3) Drop unwanted columns (event_type, legacy datetimes, location, description, end_date, max_attendees, old generated columns)
-- 4) Rename temporary columns to final names: `date`, `start_time`, `end_time`

-- NOTE: DDL statements cannot always be rolled back automatically. Make a backup before proceeding.

-- 1) Add temporary columns
ALTER TABLE events
  ADD COLUMN IF NOT EXISTS event_date_tmp DATE DEFAULT NULL,
  ADD COLUMN IF NOT EXISTS start_time_tmp TIME DEFAULT NULL,
  ADD COLUMN IF NOT EXISTS end_time_tmp TIME DEFAULT NULL;

-- 2) Populate temps from existing datetime columns if present
-- Use COALESCE so the script is tolerant if columns are missing or NULL
UPDATE events
SET
  event_date_tmp = COALESCE(DATE(start_time), DATE(NULL)),
  start_time_tmp = COALESCE(TIME(start_time), TIME(NULL)),
  end_time_tmp = COALESCE(TIME(end_time), TIME(NULL))
WHERE (start_time IS NOT NULL OR end_time IS NOT NULL);

-- Optional check (run manually if you want):
-- SELECT COUNT(*) AS missing FROM events WHERE event_date_tmp IS NULL AND start_time_tmp IS NULL AND end_time_tmp IS NULL;

-- 3) Drop unwanted columns (be tolerant if some don't exist)
-- Note: MySQL older versions don't support DROP COLUMN IF EXISTS; adjust if needed.
ALTER TABLE events
  DROP COLUMN IF EXISTS event_type,
  DROP COLUMN IF EXISTS start_time,
  DROP COLUMN IF EXISTS end_time,
  DROP COLUMN IF EXISTS start_date,
  DROP COLUMN IF EXISTS start_time_only,
  DROP COLUMN IF EXISTS end_date,
  DROP COLUMN IF EXISTS end_time_only,
  DROP COLUMN IF EXISTS location,
  DROP COLUMN IF EXISTS description,
  DROP COLUMN IF EXISTS max_attendees;

-- 4) Rename temporary columns to final names
ALTER TABLE events
  CHANGE COLUMN event_date_tmp `date` DATE DEFAULT NULL,
  CHANGE COLUMN start_time_tmp `start_time` TIME DEFAULT NULL,
  CHANGE COLUMN end_time_tmp `end_time` TIME DEFAULT NULL;

-- 5) Optional: ensure `state` column has desired ENUM type. If you already fixed this, skip.
-- WARNING: altering an enum in-place can cause truncation if values don't match. Use the safe approach described in README or run the separate migration to normalize `state` first.
-- ALTER TABLE events CHANGE COLUMN state state ENUM('scheduled','active','completed','cancelled') NOT NULL DEFAULT 'scheduled';

-- 6) Final description: list columns
-- DESCRIBE events;

-- Rollback notes (manual):
-- If you need to revert, restore from the backup created before running this script.

-- End of migration
