#!/bin/sh
# Runs once, as the superuser, when the database volume is first created.
# The application then connects as an ordinary role that is not a superuser.
set -e
psql -v ON_ERROR_STOP=1 --username postgres --dbname postgres \
  -v app_user="$APP_DB_USER" -v app_password="$APP_DB_PASSWORD" -v app_db="$APP_DB_NAME" <<'SQL'
CREATE ROLE :"app_user" LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE :"app_db" OWNER :"app_user";
\connect :"app_db"
CREATE EXTENSION IF NOT EXISTS vector;
SQL
