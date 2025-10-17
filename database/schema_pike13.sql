-- MySQL/MariaDB Database Schema for Face Recognition with Pike13 Integration
-- Database: face_recognition (updated for Pike13 compatibility)

-- Drop tables if they exist (for fresh setup)
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS checkins;
DROP TABLE IF EXISTS face_encodings;
DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS clients;
-- Keep legacy students table for backwards compatibility if needed
-- DROP TABLE IF EXISTS students;
-- DROP TABLE IF EXISTS visits;
SET FOREIGN_KEY_CHECKS = 1;

-- Create clients table (synced from Pike13)
CREATE TABLE IF NOT EXISTS clients (
    pike13_id INT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_name (name),
    INDEX idx_email (email)
);

-- Create events table (synced from Pike13)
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
);

-- Create face_encodings table (stores face recognition data using face_recognition library)
CREATE TABLE IF NOT EXISTS face_encodings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    pike13_id INT NOT NULL UNIQUE,
    face_encoding LONGBLOB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (pike13_id) REFERENCES clients(pike13_id) ON DELETE CASCADE,
    INDEX idx_pike13_id (pike13_id)
);

-- Create checkins table (stores check-in records)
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
    INDEX idx_status (status),
    UNIQUE KEY unique_checkin (pike13_id, event_id, DATE(checkin_time))
);

-- Create views for easy querying

-- Today's checkins view
CREATE OR REPLACE VIEW todays_checkins AS
SELECT 
    ch.checkin_id,
    ch.pike13_id,
    c.name as client_name,
    ch.event_id,
    e.event_name,
    ch.pike13_visit_id,
    ch.checkin_time,
    ch.status
FROM checkins ch
JOIN clients c ON ch.pike13_id = c.pike13_id
JOIN events e ON ch.event_id = e.event_id
WHERE DATE(ch.checkin_time) = CURDATE()
ORDER BY ch.checkin_time DESC;

-- Today's events view
CREATE OR REPLACE VIEW todays_events AS
SELECT 
    event_id,
    event_name,
    date,
    start_time,
    end_time,
    state,
    CASE
        WHEN CURTIME() < start_time THEN 'upcoming'
        WHEN CURTIME() BETWEEN start_time AND end_time THEN 'active'
        WHEN CURTIME() > end_time THEN 'completed'
    END as time_status
FROM events
WHERE date = CURDATE() AND state = 'active'
ORDER BY start_time;

-- Registered clients view (clients with face encodings)
CREATE OR REPLACE VIEW registered_clients AS
SELECT 
    c.pike13_id,
    c.name,
    c.email,
    c.phone,
    fe.created_at as registered_at
FROM clients c
JOIN face_encodings fe ON c.pike13_id = fe.pike13_id
ORDER BY c.name;

-- Check-in statistics view
CREATE OR REPLACE VIEW checkin_stats AS
SELECT 
    DATE(checkin_time) as date,
    COUNT(*) as total_checkins,
    COUNT(DISTINCT pike13_id) as unique_clients,
    COUNT(DISTINCT event_id) as events_with_checkins
FROM checkins
WHERE status = 'completed'
GROUP BY DATE(checkin_time)
ORDER BY date DESC;
