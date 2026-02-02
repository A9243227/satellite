import psycopg2
import os
from datetime import datetime

class DBManager:
    def __init__(self):
        self.host = os.getenv("DB_HOST", "localhost")
        self.dbname = os.getenv("DB_NAME", "satellite_db")
        self.user = os.getenv("DB_USER", "postgres")
        self.password = os.getenv("DB_PASS", "postgres")
        self.port = os.getenv("DB_PORT", "5432")
        self.conn = None

    def connect(self):
        try:
            self.conn = psycopg2.connect(
                host=self.host,
                database=self.dbname,
                user=self.user,
                password=self.password,
                port=self.port
            )
            print("Connected to PostGIS database.")
        except Exception as e:
            print(f"Database connection failed: {e}")
            print("Running in MOCK mode. SQL statements will be printed only.")
            self.conn = None

    def close(self):
        if self.conn:
            self.conn.close()

    def init_db(self):
        """Creates the necessary table if it doesn't exist."""
        sql = """
        CREATE TABLE IF NOT EXISTS detected_changes (
            id SERIAL PRIMARY KEY,
            change_type VARCHAR(50),
            confidence FLOAT,
            detection_date DATE,
            geom GEOMETRY(Point, 4326),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        if self.conn:
            try:
                with self.conn.cursor() as cur:
                    cur.execute(sql)
                self.conn.commit()
            except Exception as e:
                print(f"Error creating table: {e}")
                self.conn.rollback()
        else:
            print(f"[MOCK DB] Executing: {sql}")

    def save_change(self, lat, lon, change_type, confidence, date_str):
        """
        Saves a detected change to the database.
        """
        sql = """
        INSERT INTO detected_changes (change_type, confidence, detection_date, geom)
        VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326));
        """
        params = (change_type, confidence, date_str, lon, lat)

        if self.conn:
            try:
                with self.conn.cursor() as cur:
                    cur.execute(sql, params)
                self.conn.commit()
                print(f"Saved change at ({lat}, {lon}) to DB.")
            except Exception as e:
                print(f"Error inserting data: {e}")
                self.conn.rollback()
        else:
            print(f"[MOCK DB] Executing: INSERT INTO detected_changes VALUES ({change_type}, {confidence}, {date_str}, POINT({lon} {lat}))")
