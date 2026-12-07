-- ============================================================================
-- LinisLink (ECO TRACK): A Proposed Waste Management System for Minglanilla, Cebu
-- Pilot Area: Barangay Poblacion Ward 1, Minglanilla, Cebu, Philippines
-- Full MySQL 8 / InnoDB Schema Synchronized with app/models.py
-- ============================================================================

CREATE DATABASE IF NOT EXISTS `ecotrack_db` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `ecotrack_db`;

DROP TABLE IF EXISTS `user_activity_logs`;
DROP TABLE IF EXISTS `sms_notification_logs`;
DROP TABLE IF EXISTS `collection_activities`;
DROP TABLE IF EXISTS `collection_schedules`;
DROP TABLE IF EXISTS `collection_zones`;
DROP TABLE IF EXISTS `announcements`;
DROP TABLE IF EXISTS `notifications`;
DROP TABLE IF EXISTS `report_status_history`;
DROP TABLE IF EXISTS `waste_reports`;
DROP TABLE IF EXISTS `users`;

-- 1. USERS TABLE (4 Roles: admin, officer, personnel, resident)
CREATE TABLE `users` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `full_name` VARCHAR(120) NOT NULL,
    `email` VARCHAR(120) NOT NULL UNIQUE,
    `username` VARCHAR(64) NOT NULL UNIQUE,
    `password_hash` VARCHAR(256) NOT NULL,
    `role` ENUM('admin', 'officer', 'personnel', 'resident') NOT NULL DEFAULT 'resident',
    `phone_number` VARCHAR(20) NULL UNIQUE,
    `barangay` VARCHAR(80) NOT NULL DEFAULT 'Poblacion Ward 1',
    `household_address` VARCHAR(200) NULL,
    `is_phone_verified` TINYINT(1) NOT NULL DEFAULT 0,
    `otp_code` VARCHAR(10) NULL,
    `otp_hash` VARCHAR(256) NULL,
    `otp_expires_at` DATETIME NULL,
    `otp_last_sent_at` DATETIME NULL,
    `otp_failed_attempts` INT NOT NULL DEFAULT 0,
    `assigned_area` VARCHAR(120) NULL,
    `is_guest` TINYINT(1) NOT NULL DEFAULT 0,
    `account_status` ENUM('active', 'suspended') NOT NULL DEFAULT 'active',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_users_role` (`role`),
    INDEX `idx_users_email` (`email`),
    INDEX `idx_users_barangay` (`barangay`),
    INDEX `idx_users_phone` (`phone_number`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. COLLECTION ZONES TABLE (Barangay Poblacion Ward 1 Zones / Puroks / Streets)
CREATE TABLE `collection_zones` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `barangay` VARCHAR(80) NOT NULL DEFAULT 'Poblacion Ward 1',
    `zone_name` VARCHAR(120) NOT NULL UNIQUE,
    `streets_or_landmarks` VARCHAR(255) NULL,
    `assigned_collector_name` VARCHAR(120) NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_zones_barangay` (`barangay`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. WASTE REPORTS TABLE (Full Workflow + Officer Review + Collector Assignment + Resolution)
CREATE TABLE `waste_reports` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `tracking_code` VARCHAR(30) NOT NULL UNIQUE,
    `resident_id` INT NOT NULL,
    `title` VARCHAR(150) NOT NULL,
    `description` TEXT NOT NULL,
    `waste_category` VARCHAR(50) NOT NULL,
    `zone_name` VARCHAR(120) NULL,
    `latitude` DOUBLE NOT NULL,
    `longitude` DOUBLE NOT NULL,
    `location_description` VARCHAR(255) NOT NULL,
    `photo_reference` VARCHAR(255) NULL,
    `current_status` VARCHAR(30) NOT NULL DEFAULT 'Pending Review',
    `reviewed_by_user_id` INT NULL,
    `reviewed_at` DATETIME NULL,
    `rejection_reason` TEXT NULL,
    `assigned_to_user_id` INT NULL,
    `assigned_at` DATETIME NULL,
    `resolved_by_user_id` INT NULL,
    `resolved_timestamp` DATETIME NULL,
    `collection_notes` TEXT NULL,
    `collection_proof_photo` VARCHAR(255) NULL,
    `submission_timestamp` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `last_updated_timestamp` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX `idx_reports_status` (`current_status`),
    INDEX `idx_reports_zone` (`zone_name`),
    INDEX `idx_reports_resident` (`resident_id`),
    INDEX `idx_reports_assigned` (`assigned_to_user_id`),
    INDEX `idx_reports_resolved_by` (`resolved_by_user_id`),
    INDEX `idx_reports_coords` (`latitude`, `longitude`),
    CONSTRAINT `fk_reports_resident` FOREIGN KEY (`resident_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_reports_reviewed_by` FOREIGN KEY (`reviewed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_reports_assigned_to` FOREIGN KEY (`assigned_to_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_reports_resolved_by` FOREIGN KEY (`resolved_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. REPORT STATUS HISTORY TABLE
CREATE TABLE `report_status_history` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `report_id` INT NOT NULL,
    `previous_status` VARCHAR(30) NOT NULL,
    `new_status` VARCHAR(30) NOT NULL,
    `updated_by_user_id` INT NOT NULL,
    `timestamp` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `note` TEXT NULL,
    INDEX `idx_history_report` (`report_id`),
    INDEX `idx_history_user` (`updated_by_user_id`),
    CONSTRAINT `fk_history_report` FOREIGN KEY (`report_id`) REFERENCES `waste_reports` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_history_user` FOREIGN KEY (`updated_by_user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. NOTIFICATIONS TABLE
CREATE TABLE `notifications` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `recipient_user_id` INT NOT NULL,
    `related_report_id` INT NULL,
    `title` VARCHAR(120) NOT NULL,
    `notification_message` TEXT NOT NULL,
    `read_status` TINYINT(1) NOT NULL DEFAULT 0,
    `created_timestamp` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_notifs_recipient` (`recipient_user_id`, `read_status`),
    CONSTRAINT `fk_notifs_user` FOREIGN KEY (`recipient_user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_notifs_report` FOREIGN KEY (`related_report_id`) REFERENCES `waste_reports` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. COLLECTION SCHEDULES TABLE
CREATE TABLE `collection_schedules` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `barangay` VARCHAR(80) NOT NULL DEFAULT 'Poblacion Ward 1',
    `area_name` VARCHAR(120) NOT NULL,
    `waste_type` VARCHAR(60) NOT NULL,
    `collection_day` VARCHAR(80) NOT NULL,
    `collection_time` VARCHAR(60) NULL DEFAULT '07:00 AM',
    `is_weekly` TINYINT(1) NOT NULL DEFAULT 1,
    `recurrence_days` VARCHAR(120) NULL,
    `assigned_personnel` VARCHAR(120) NULL DEFAULT 'Danilo Santos',
    `vehicle_unit` VARCHAR(60) NULL DEFAULT 'Truck MGL-01',
    `status` VARCHAR(40) NOT NULL DEFAULT 'On Schedule',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_sched_barangay` (`barangay`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. COLLECTION ACTIVITIES TABLE (Scheduled / In Progress / Completed / Delayed / Missed runs)
CREATE TABLE `collection_activities` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `schedule_id` INT NULL,
    `barangay` VARCHAR(80) NOT NULL DEFAULT 'Poblacion Ward 1',
    `zone_name` VARCHAR(120) NOT NULL,
    `waste_type` VARCHAR(60) NOT NULL,
    `activity_date` DATE NOT NULL,
    `status` VARCHAR(40) NOT NULL DEFAULT 'Scheduled',
    `collector_user_id` INT NULL,
    `collector_name` VARCHAR(120) NULL,
    `vehicle_unit` VARCHAR(60) NULL,
    `estimated_quantity` VARCHAR(80) NULL,
    `disposal_destination` VARCHAR(140) NULL DEFAULT 'Minglanilla Materials Recovery Facility (MRF)',
    `notes` TEXT NULL,
    `recorded_by_user_id` INT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_act_date_status` (`activity_date`, `status`),
    INDEX `idx_act_zone` (`zone_name`),
    CONSTRAINT `fk_act_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `collection_schedules` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_act_collector` FOREIGN KEY (`collector_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_act_recorder` FOREIGN KEY (`recorded_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. SMS NOTIFICATION LOGS TABLE
CREATE TABLE `sms_notification_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NULL,
    `schedule_id` INT NULL,
    `report_id` INT NULL,
    `target_barangay` VARCHAR(80) NULL,
    `phone_number` VARCHAR(20) NOT NULL,
    `message_type` VARCHAR(30) NOT NULL DEFAULT 'schedule_reminder',
    `message_body` TEXT NOT NULL,
    `delivery_status` VARCHAR(40) NOT NULL DEFAULT 'api_key_missing',
    `semaphore_message_id` VARCHAR(64) NULL,
    `provider_response` TEXT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_sms_user` (`user_id`),
    INDEX `idx_sms_type` (`message_type`),
    CONSTRAINT `fk_sms_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_sms_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `collection_schedules` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_sms_report` FOREIGN KEY (`report_id`) REFERENCES `waste_reports` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. COMMUNITY ANNOUNCEMENTS TABLE
CREATE TABLE `announcements` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `title` VARCHAR(160) NOT NULL,
    `category` VARCHAR(60) NOT NULL DEFAULT 'Community Advisory',
    `content` TEXT NOT NULL,
    `event_date` VARCHAR(80) NULL,
    `location` VARCHAR(140) NULL DEFAULT 'Barangay Poblacion Ward 1, Minglanilla',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. USER ACTIVITY LOGS TABLE (General System & Auth Audit Trail)
CREATE TABLE `user_activity_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NULL,
    `actor_name` VARCHAR(120) NOT NULL DEFAULT 'System',
    `actor_role` VARCHAR(30) NOT NULL DEFAULT 'guest',
    `action` VARCHAR(60) NOT NULL,
    `target_type` VARCHAR(60) NULL,
    `target_id` INT NULL,
    `details` TEXT NULL,
    `ip_address` VARCHAR(64) NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_ual_action` (`action`),
    INDEX `idx_ual_created` (`created_at`),
    CONSTRAINT `fk_ual_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
