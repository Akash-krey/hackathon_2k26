CREATE DATABASE IF NOT EXISTS nexus;
USE nexus;

CREATE TABLE IF NOT EXISTS wind_forecast (
  ts DATETIME NOT NULL PRIMARY KEY,
  wind_speed DECIMAL(7, 3) NOT NULL,
  wind_power_index DECIMAL(6, 2) NOT NULL,
  clean_score DECIMAL(6, 2) NOT NULL,
  INDEX wind_forecast_clean_score_ts_idx (clean_score, ts)
);

CREATE TABLE IF NOT EXISTS leak_alerts (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  leak_node VARCHAR(64) NOT NULL,
  suspect_node VARCHAR(64) NOT NULL,
  leak_area DOUBLE NOT NULL,
  m3_day DOUBLE NOT NULL,
  kwh_day DOUBLE NOT NULL,
  result_json JSON NOT NULL,
  INDEX leak_alerts_created_at_idx (created_at)
);

CREATE TABLE IF NOT EXISTS simulation_snapshots (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  hour TINYINT UNSIGNED NOT NULL,
  wind_speed_mps DECIMAL(8, 3) NOT NULL,
  turbine_kw DECIMAL(10, 3) NOT NULL,
  pump_kw DECIMAL(10, 3) NOT NULL,
  wind_share_percent DECIMAL(6, 2) NOT NULL,
  grid_kw DECIMAL(10, 3) NOT NULL,
  tank_level_percent DECIMAL(6, 2) NOT NULL,
  INDEX simulation_snapshots_created_at_idx (created_at)
);
