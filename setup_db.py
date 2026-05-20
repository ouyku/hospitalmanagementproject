"""
Run this ONCE to set up the database tables and load the CSV data.
Usage: python3 setup_db.py
"""

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import csv
import os

DB_NAME = "hospital_db"
DB_USER = "oyku"
DB_HOST = "localhost"
DB_PORT = 5432

# Step 1: Create the database if it doesn't exist
print("Connecting to PostgreSQL...")
conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, user=DB_USER, dbname="postgres")
conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
cur = conn.cursor()
cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
if not cur.fetchone():
    cur.execute(f"CREATE DATABASE {DB_NAME}")
    print(f"  Created database '{DB_NAME}'.")
else:
    print(f"  Database '{DB_NAME}' already exists.")
conn.close()

# Step 2: Connect to the hospital database and create tables
conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, user=DB_USER, dbname=DB_NAME)
cur = conn.cursor()

print("Dropping existing tables...")
cur.execute("""
    DROP TABLE IF EXISTS treatments, appointments, patients, doctors, insurance_policies CASCADE
""")
conn.commit()

print("Creating tables...")

# Extra table: Insurance_Policies (no criteria required for extra tables)
cur.execute("""
    CREATE TABLE insurance_policies (
        insurance_number  VARCHAR(20)  PRIMARY KEY,
        insurance_provider VARCHAR(100) NOT NULL,
        coverage_amount   DECIMAL(10,2) DEFAULT 50000.00,
        policy_type       VARCHAR(50)  DEFAULT 'Standard'
    )
""")

# Main Table 1: Patients
# Non-key columns (8): first_name, last_name, gender, date_of_birth,
#                      phone, email, address, insurance_number(FK)
cur.execute("""
    CREATE TABLE patients (
        patient_id       VARCHAR(10)  PRIMARY KEY,
        first_name       VARCHAR(50)  NOT NULL,
        last_name        VARCHAR(50)  NOT NULL,
        gender           VARCHAR(10),
        date_of_birth    DATE,
        phone            VARCHAR(20),
        email            VARCHAR(100),
        address          VARCHAR(200),
        insurance_number VARCHAR(20) REFERENCES insurance_policies(insurance_number)
    )
""")

# Main Table 2: Doctors
# Non-key columns (7): first_name, last_name, specialization, phone,
#                      email, years_experience, hospital_branch
cur.execute("""
    CREATE TABLE doctors (
        doctor_id        VARCHAR(10)  PRIMARY KEY,
        first_name       VARCHAR(50)  NOT NULL,
        last_name        VARCHAR(50)  NOT NULL,
        specialization   VARCHAR(100),
        phone            VARCHAR(20),
        email            VARCHAR(100),
        years_experience INTEGER,
        hospital_branch  VARCHAR(100)
    )
""")

# Main Table 3: Appointments
# Non-key columns (5): appointment_date, appointment_time, reason, status
# + 2 FK columns: patient_id, doctor_id
cur.execute("""
    CREATE TABLE appointments (
        appointment_id   VARCHAR(10)  PRIMARY KEY,
        patient_id       VARCHAR(10)  NOT NULL REFERENCES patients(patient_id),
        doctor_id        VARCHAR(10)  NOT NULL REFERENCES doctors(doctor_id),
        appointment_date DATE,
        appointment_time TIME,
        reason           VARCHAR(100),
        status           VARCHAR(20)
    )
""")

# Main Table 4: Treatments
# Non-key columns (6): treatment_type, description, cost, treatment_date,
#                      duration_minutes + appointment_id(FK)
cur.execute("""
    CREATE TABLE treatments (
        treatment_id     VARCHAR(10)  PRIMARY KEY,
        appointment_id   VARCHAR(10)  NOT NULL REFERENCES appointments(appointment_id),
        treatment_type   VARCHAR(100) NOT NULL,
        description      VARCHAR(200),
        cost             DECIMAL(10,2),
        treatment_date   DATE,
        duration_minutes INTEGER DEFAULT 60
    )
""")

conn.commit()
print("Tables created.")

# Step 3: Load CSV data
DATA_DIR = os.path.join(os.path.dirname(__file__), "Data")

def read_csv(filename):
    path = os.path.join(DATA_DIR, filename)
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))

patients_data     = read_csv("patients.csv")
doctors_data      = read_csv("doctors.csv")
appointments_data = read_csv("appointments.csv")
treatments_data   = read_csv("treatments.csv")

# Load insurance policies (extracted from patients.csv)
print("Loading insurance_policies...")
for row in patients_data:
    ins = row.get("insurance_number", "").strip()
    prov = row.get("insurance_provider", "Unknown").strip()
    if ins:
        cur.execute("""
            INSERT INTO insurance_policies (insurance_number, insurance_provider)
            VALUES (%s, %s) ON CONFLICT DO NOTHING
        """, (ins, prov))
conn.commit()

# Load patients
print("Loading patients...")
for row in patients_data:
    ins = row.get("insurance_number", "").strip() or None
    cur.execute("""
        INSERT INTO patients
            (patient_id, first_name, last_name, gender, date_of_birth,
             phone, email, address, insurance_number)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT DO NOTHING
    """, (
        row["patient_id"], row["first_name"], row["last_name"],
        row.get("gender"), row.get("date_of_birth") or None,
        row.get("contact_number"), row.get("email"),
        row.get("address"), ins
    ))
conn.commit()

# Load doctors
print("Loading doctors...")
for row in doctors_data:
    cur.execute("""
        INSERT INTO doctors
            (doctor_id, first_name, last_name, specialization, phone,
             email, years_experience, hospital_branch)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT DO NOTHING
    """, (
        row["doctor_id"], row["first_name"], row["last_name"],
        row.get("specialization"), row.get("phone_number"),
        row.get("email"), int(row.get("years_experience") or 0),
        row.get("hospital_branch")
    ))
conn.commit()

# Load appointments
print("Loading appointments...")
for row in appointments_data:
    cur.execute("""
        INSERT INTO appointments
            (appointment_id, patient_id, doctor_id, appointment_date,
             appointment_time, reason, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT DO NOTHING
    """, (
        row["appointment_id"], row["patient_id"], row["doctor_id"],
        row.get("appointment_date") or None,
        row.get("appointment_time") or None,
        row.get("reason_for_visit"), row.get("status")
    ))
conn.commit()

# Load treatments
print("Loading treatments...")
for row in treatments_data:
    cur.execute("""
        INSERT INTO treatments
            (treatment_id, appointment_id, treatment_type, description,
             cost, treatment_date)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT DO NOTHING
    """, (
        row["treatment_id"], row["appointment_id"],
        row.get("treatment_type"), row.get("description"),
        float(row.get("cost") or 0),
        row.get("treatment_date") or None
    ))
conn.commit()

cur.close()
conn.close()
print("\nDone! Now run: python3 app.py")
