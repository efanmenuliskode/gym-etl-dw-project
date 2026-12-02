-- Step 1: Create Databases and Schemas
-- Run this script connected to the default 'postgres' database as a superuser.

CREATE DATABASE oltp_db;
CREATE DATABASE staging_db;
CREATE DATABASE dw_db;

-- Connect to staging_db and create schemas:
\c staging_db

CREATE SCHEMA IF NOT EXISTS oltp;
CREATE SCHEMA IF NOT EXISTS dw;
