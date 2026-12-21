-- Runs once, the first time the MySQL volume is created.
-- Only profiles, one family PIN hash and saved zones. No location history.
CREATE TABLE IF NOT EXISTS family_members (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(50) NOT NULL UNIQUE,
  color VARCHAR(7) NOT NULL,
  fcm_token VARCHAR(512) NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Exactly one row (id is always 1): the hashed family PIN.
CREATE TABLE IF NOT EXISTS family_settings (
  id TINYINT PRIMARY KEY,
  pin_hash VARCHAR(255) NOT NULL,
  CHECK (id = 1)
);

CREATE TABLE IF NOT EXISTS geofence_zones (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(50) NOT NULL,
  latitude DOUBLE NOT NULL,
  longitude DOUBLE NOT NULL,
  radius_m INT NOT NULL DEFAULT 150,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT IGNORE INTO family_members (name, color) VALUES
  ('Amma', '#e6194b'),
  ('Pappa', '#3cb44b'),
  ('Chinnu', '#4363d8'),
  ('Adhi', '#f58231');