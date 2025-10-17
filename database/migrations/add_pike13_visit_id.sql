-- Add pike13_visit_id column to visits table for Pike13 integration
-- Run this migration to enable Pike13 visit tracking

USE attendance_system;

-- Add pike13_visit_id column to visits table
ALTER TABLE visits 
ADD COLUMN pike13_visit_id INT DEFAULT NULL AFTER event_id,
ADD INDEX idx_pike13_visit_id (pike13_visit_id);

-- Show the updated table structure
DESCRIBE visits;

SELECT 'Migration completed successfully - pike13_visit_id column added to visits table' AS Status;
