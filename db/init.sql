-- Runs once, the first time the MySQL volume is created.
-- Only profiles and saved zones. No location history, by design.
CREATE TABLE IF NOT EXISTS family_members (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(50) NOT NULL UNIQUE,
  color VARCHAR(7) NOT NULL,
  pin_hash VARCHAR(255) NULL,
  fcm_token VARCHAR(512) NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS geofence_zones (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(50) NOT NULL,
  latitude DOUBLE NOT NULL,
  longitude DOUBLE NOT NULL,
  radius_m INT NOT NULL DEFAULT 150,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);