-- Runs once when the local Postgres volume is first created.
-- app_dev comes from POSTGRES_DB; tests get their own database.
CREATE DATABASE app_test OWNER app;
