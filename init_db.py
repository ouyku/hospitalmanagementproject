"""
init_db.py — Run this ONCE to create all tables and load CSV data.
Usage: python3 init_db.py

Uses the OS login user by default so it works on any machine.
Override with: DB_USER=yourname python3 init_db.py
"""

import os
import csv
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

# --- Connection settings (no hardcoded username) ---
DB_USER = os.environ.get("DB_USER", os.getlogin())
DB_CONFIG = {
    'dbname':   'hospital_db',
    'user':     DB_USER,
    'password': '',
    'host':     'localhost',
    'port':     '5432'
}

def read_csv(filename):
    """Read a CSV from the Data/ folder and return rows as dicts."""
    path = os.path.join('Data', filename)
    if not os.path.exists(path):
        print(f"  Warning: {path} not found, skipping.")
        return []
    with open(path, mode='r', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def setup_db():
    # First make sure hospital_db exists
    try:
        admin_conn = psycopg2.connect(
            dbname='postgres', user=DB_USER, password='', host='localhost', port='5432'
        )
        admin_conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = admin_conn.cursor()
        cur.execute("SELECT 1 FROM pg_database WHERE datname = 'hospital_db'")
        if not cur.fetchone():
            cur.execute("CREATE DATABASE hospital_db")
            print("Created database 'hospital_db'.")
        admin_conn.close()
    except Exception as e:
        print(f"Could not create database: {e}")
        return

    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        print("Dropping old tables if they exist...")
        cursor.execute("""
            DROP TABLE IF EXISTS treatments, appointments, patients, doctors,
                                 insurance_policies, treatment_catalog CASCADE;
        """)
        conn.commit()

        print("Creating tables...")

        # Extra table: Insurance_Policies
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS insurance_policies (
                insurance_number  VARCHAR PRIMARY KEY,
                insurance_provider VARCHAR
            );
        """)

        # Main Table 1: Patients
        # Non-key columns: first_name, last_name, gender, date_of_birth,
        #                  phone, email, address, insurance_number(FK)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                patient_id       VARCHAR PRIMARY KEY,
                first_name       VARCHAR NOT NULL,
                last_name        VARCHAR NOT NULL,
                gender           VARCHAR,
                date_of_birth    DATE,
                phone            VARCHAR,
                email            VARCHAR,
                address          TEXT,
                insurance_number VARCHAR REFERENCES insurance_policies(insurance_number)
            );
        """)

        # Main Table 2: Doctors
        # Non-key columns: first_name, last_name, specialization,
        #                  phone, email, years_experience, hospital_branch
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS doctors (
                doctor_id        VARCHAR PRIMARY KEY,
                first_name       VARCHAR NOT NULL,
                last_name        VARCHAR NOT NULL,
                specialization   VARCHAR,
                phone            VARCHAR,
                email            VARCHAR,
                years_experience INTEGER,
                hospital_branch  VARCHAR
            );
        """)

        # Main Table 3: Appointments
        # Non-key columns: appointment_date, appointment_time, reason, status
        # + FK columns: patient_id, doctor_id
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                appointment_id   VARCHAR PRIMARY KEY,
                patient_id       VARCHAR NOT NULL REFERENCES patients(patient_id),
                doctor_id        VARCHAR NOT NULL REFERENCES doctors(doctor_id),
                appointment_date DATE,
                appointment_time TIME,
                reason           VARCHAR,
                status           VARCHAR
            );
        """)

        # Extra table: Treatment_Catalog (used for cost/description lookup)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS treatment_catalog (
                treatment_type VARCHAR PRIMARY KEY,
                description    TEXT,
                cost           DECIMAL(10,2)
            );
        """)

        # Main Table 4: Treatments
        # Non-key columns: treatment_type, description, cost, treatment_date,
        #                  duration_minutes + appointment_id(FK)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS treatments (
                treatment_id     VARCHAR PRIMARY KEY,
                appointment_id   VARCHAR NOT NULL REFERENCES appointments(appointment_id),
                treatment_type   VARCHAR,
                description      VARCHAR,
                cost             DECIMAL(10,2),
                treatment_date   DATE,
                duration_minutes INTEGER DEFAULT 60
            );
        """)

        conn.commit()
        print("Tables created.")

        # --- Load CSV data ---
        patients_rows     = read_csv('patients.csv')
        doctors_rows      = read_csv('doctors.csv')
        appointments_rows = read_csv('appointments.csv')
        treatments_rows   = read_csv('treatments.csv')
        billing_rows      = read_csv('billing.csv')

        print("Loading insurance_policies...")
        for row in patients_rows:
            ins = row.get('insurance_number', '').strip()
            if ins:
                cursor.execute(
                    "INSERT INTO insurance_policies VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (ins, row.get('insurance_provider', 'Unknown Provider'))
                )
        conn.commit()

        print("Loading doctors...")
        for row in doctors_rows:
            cursor.execute("""
                INSERT INTO doctors
                    (doctor_id, first_name, last_name, specialization,
                     phone, email, years_experience, hospital_branch)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """, (
                row.get('doctor_id'), row.get('first_name'), row.get('last_name'),
                row.get('specialization'),
                row.get('phone_number') or row.get('phone'),   # handle both CSV variants
                row.get('email'),
                int(row.get('years_experience') or 0),
                row.get('hospital_branch')
            ))
        conn.commit()

        print("Loading patients...")
        for row in patients_rows:
            ins = row.get('insurance_number', '').strip() or None
            cursor.execute("""
                INSERT INTO patients
                    (patient_id, first_name, last_name, gender, date_of_birth,
                     phone, email, address, insurance_number)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """, (
                row.get('patient_id'), row.get('first_name'), row.get('last_name'),
                row.get('gender'),
                row.get('date_of_birth') or None,
                row.get('contact_number') or row.get('phone'),  # handle both CSV variants
                row.get('email'),
                row.get('address'),
                ins
            ))
        conn.commit()

        print("Loading appointments...")
        for row in appointments_rows:
            cursor.execute("""
                INSERT INTO appointments
                    (appointment_id, patient_id, doctor_id, appointment_date,
                     appointment_time, reason, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """, (
                row.get('appointment_id'), row.get('patient_id'), row.get('doctor_id'),
                row.get('appointment_date') or None,
                row.get('appointment_time') or None,
                row.get('reason_for_visit') or row.get('reason'),  # handle both CSV variants
                row.get('status')
            ))
        conn.commit()

        # Build treatment_catalog from treatments.csv and billing.csv
        print("Loading treatment_catalog...")
        for row in treatments_rows:
            ttype = row.get('treatment_type', '').strip()
            if ttype:
                cost = float(row.get('cost') or 0)
                cursor.execute("""
                    INSERT INTO treatment_catalog (treatment_type, description, cost)
                    VALUES (%s, %s, %s) ON CONFLICT DO NOTHING
                """, (ttype, row.get('description', ''), cost))
        for row in billing_rows:
            ttype = row.get('treatment_type', '').strip()
            if ttype:
                cost = float(row.get('cost') or 0)
                cursor.execute("""
                    INSERT INTO treatment_catalog (treatment_type, description, cost)
                    VALUES (%s, %s, %s) ON CONFLICT DO NOTHING
                """, (ttype, row.get('description', ''), cost))
        conn.commit()

        print("Loading treatments...")
        for row in treatments_rows:
            cursor.execute("""
                INSERT INTO treatments
                    (treatment_id, appointment_id, treatment_type, description,
                     cost, treatment_date)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """, (
                row.get('treatment_id'), row.get('appointment_id'),
                row.get('treatment_type'), row.get('description'),
                float(row.get('cost') or 0),
                row.get('treatment_date') or None
            ))
        conn.commit()

        cursor.close()
        conn.close()
        print("\nDone! Run the app with: python3 app.py")

    except psycopg2.OperationalError as e:
        print(f"Could not connect to PostgreSQL: {e}")
        print("Make sure PostgreSQL is running.")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Error: {e}")


if __name__ == '__main__':
    setup_db()
