
-- ============================================================
-- 1. CREATE DATABASE
-- ============================================================
CREATE DATABASE IF NOT EXISTS smart_home
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE smart_home;


-- ============================================================
-- 2. DEVICES
-- ============================================================

CREATE TABLE IF NOT EXISTS devices (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    device_type ENUM(
        'relay',
        'fan',
        'camera'
    ) NOT NULL,
    icon VARCHAR(100) DEFAULT 'devices',
    mqtt_topic VARCHAR(255) DEFAULT NULL,
    device_uid VARCHAR(100) DEFAULT NULL,
    device_ip VARCHAR(45) DEFAULT NULL,
    config_topic VARCHAR(255) DEFAULT NULL,
    control_topic VARCHAR(255) DEFAULT NULL,
    profile_version INT NOT NULL DEFAULT 0,
    device_version INT NOT NULL DEFAULT 0,
    is_online TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    UNIQUE KEY uq_devices_device_uid (device_uid)
);


-- ============================================================
-- 3. DEVICE STATES
-- ============================================================

CREATE TABLE IF NOT EXISTS device_states (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    device_id INT UNSIGNED NOT NULL,
    is_on TINYINT(1) NOT NULL DEFAULT 0,
    intensity DECIMAL(5,2) NOT NULL DEFAULT 0,
    temperature DECIMAL(5,2) DEFAULT NULL,
    humidity DECIMAL(5,2) DEFAULT NULL,
    fan_speed INT DEFAULT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_device_states_device
        FOREIGN KEY (device_id)
        REFERENCES devices(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    UNIQUE KEY uq_device_states_device (device_id)
);


-- ============================================================
-- 4. AUTOMATIONS
-- ============================================================
CREATE TABLE IF NOT EXISTS automations (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    device_id INT UNSIGNED NOT NULL,
    enabled TINYINT(1) NOT NULL DEFAULT 0,
    time_on TIME DEFAULT NULL,
    time_off TIME DEFAULT NULL,
    day_on_week VARCHAR(20) NOT NULL DEFAULT '1,2,3,4,5,6,7',
    default_level INT DEFAULT NULL,
    auto_mode VARCHAR(20) DEFAULT NULL,
    temperature_on DECIMAL(4,1) DEFAULT 0,
    temperature_off DECIMAL(4,1) DEFAULT 0,
    relay_channels JSON DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_automations_device
        FOREIGN KEY (device_id)
        REFERENCES devices(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    UNIQUE KEY uq_automations_device (device_id)
);


-- ============================================================
-- 5. MOTION CONFIGS
-- ============================================================

CREATE TABLE IF NOT EXISTS motion_configs (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    device_id INT UNSIGNED NOT NULL,
    motion_enabled TINYINT(1) NOT NULL DEFAULT 1,
    hold_seconds INT UNSIGNED NOT NULL DEFAULT 30,
    cooldown_seconds INT UNSIGNED NOT NULL DEFAULT 30,
    motion_relay JSON DEFAULT NULL,
    motion_sensors JSON DEFAULT NULL,
    CONSTRAINT fk_motion_configs_device
        FOREIGN KEY (device_id)
        REFERENCES devices(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    UNIQUE KEY uq_motion_configs_device (device_id)
);


-- ============================================================
-- 6. USERS
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP
);


-- ============================================================
-- 7. PASSWORD RESET OTPS
-- ============================================================
CREATE TABLE IF NOT EXISTS password_reset_otps (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    otp_hash VARCHAR(255) NOT NULL,
    expires_at DATETIME NOT NULL,
    attempts INT NOT NULL DEFAULT 0,
    verified_at DATETIME DEFAULT NULL,
    used_at DATETIME DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reset_otp_user
        FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE,
    INDEX idx_reset_otp_user (user_id),
    INDEX idx_reset_otp_expiry (expires_at)
);
