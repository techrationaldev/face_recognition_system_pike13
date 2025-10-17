-- MySQL/MariaDB Database Schema for Face Recognition Attendance System
-- Database: attendance_system

-- Drop tables if they exist (for fresh setup)
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS attendance;
DROP TABLE IF EXISTS visits;
DROP TABLE IF EXISTS face_encodings;
DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS students;
SET FOREIGN_KEY_CHECKS = 1;

-- Create students table
CREATE TABLE students (
    student_id INT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(20),
    grade VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_name (name)
);

-- Create events table
CREATE TABLE events (
    event_id INT PRIMARY KEY,
    event_name VARCHAR(255) NOT NULL,
    event_type VARCHAR(100),
    -- Legacy datetime fields (kept for backward compatibility)
    start_time DATETIME NOT NULL,
    end_time DATETIME NOT NULL,
    -- New separate date and time fields for UI columns (stored separately, nullable)
    -- These are populated by the application on INSERT/UPDATE for easier querying and UI display.
    start_date DATE DEFAULT NULL,
    start_time_only TIME DEFAULT NULL,
    end_date DATE DEFAULT NULL,
    end_time_only TIME DEFAULT NULL,
    location VARCHAR(255),
    description TEXT,
    max_attendees INT DEFAULT NULL,
    state ENUM('scheduled', 'active', 'completed', 'cancelled') DEFAULT 'scheduled',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_event_name (event_name),
    INDEX idx_start_time (start_time),
    INDEX idx_state (state)
);

-- Create face_encodings table (stores face data)
CREATE TABLE face_encodings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL UNIQUE,
    face_encoding LONGBLOB NOT NULL,
    encoding_vector JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    INDEX idx_student_id (student_id)
);

-- Create visits table (check-in records)
CREATE TABLE visits (
    visit_id VARCHAR(36) PRIMARY KEY,
    student_id INT NOT NULL,
    event_id INT NOT NULL,
    checkin_time DATETIME NOT NULL,
    checkout_time DATETIME DEFAULT NULL,
    duration_minutes INT DEFAULT NULL,
    status ENUM('checked_in', 'checked_out', 'absent') DEFAULT 'checked_in',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
    INDEX idx_student_event (student_id, event_id),
    INDEX idx_checkin_time (checkin_time),
    INDEX idx_status (status),
    UNIQUE KEY unique_checkin (student_id, event_id, DATE(checkin_time))
);

-- Create attendance summary table (for reporting)
CREATE TABLE attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    event_id INT NOT NULL,
    student_id INT NOT NULL,
    date DATE NOT NULL,
    status ENUM('present', 'absent', 'late', 'excused') NOT NULL,
    check_in_time TIME DEFAULT NULL,
    check_out_time TIME DEFAULT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
    UNIQUE KEY unique_attendance (event_id, student_id, date),
    INDEX idx_date (date),
    INDEX idx_status_summary (status)
);
