"""
init_db.py — Run this ONCE to create all tables and load CSV data.
Usage: python3 init_db.py

Uses the OS login user by default so it works on any machine.
Override with: DB_USER=yourname python3 init_db.py
"""

import os
import csv
import psycopg2

DB_CONFIG = {
    'dbname': 'hospital_db',
    'user': 'andacbilgili',
    'password': '',
    'host': 'localhost',
    'port': '5432'
}

def setup_db():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Create Tables exactly matching app.py schema
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Insurance_Policies (
            insurance_number VARCHAR PRIMARY KEY,
            insurance_provider VARCHAR
        );

        CREATE TABLE IF NOT EXISTS Patients (
            patient_id VARCHAR PRIMARY KEY,
            first_name VARCHAR,
            last_name VARCHAR,
            gender VARCHAR,
            date_of_birth DATE,
            phone VARCHAR,
            email VARCHAR,
            address TEXT,
            insurance_number VARCHAR REFERENCES Insurance_Policies(insurance_number)
        );

        CREATE TABLE IF NOT EXISTS Doctors (
            doctor_id VARCHAR PRIMARY KEY,
            first_name VARCHAR,
            last_name VARCHAR,
            specialization VARCHAR,
            phone VARCHAR,
            email VARCHAR,
            years_experience INTEGER,
            hospital_branch VARCHAR
        );

        CREATE TABLE IF NOT EXISTS Appointments (
            appointment_id VARCHAR PRIMARY KEY,
            patient_id VARCHAR REFERENCES Patients(patient_id),
            doctor_id VARCHAR REFERENCES Doctors(doctor_id),
            appointment_date DATE,
            appointment_time TIME,
            reason TEXT,
            status VARCHAR
        );

        CREATE TABLE IF NOT EXISTS Treatment_Catalog (
            treatment_type VARCHAR PRIMARY KEY,
            description TEXT,
            cost DECIMAL
        );

        CREATE TABLE IF NOT EXISTS Treatments (
            treatment_id VARCHAR PRIMARY KEY,
            appointment_id VARCHAR REFERENCES Appointments(appointment_id),
            treatment_type VARCHAR REFERENCES Treatment_Catalog(treatment_type),
            description TEXT,
            cost DECIMAL,
            treatment_date DATE,
            duration_minutes INTEGER
        );
        """)

        # Function to safely read CSVs (using 'Data' directory)
        def read_csv(filename):
            path = os.path.join('Data', filename)
            if not os.path.exists(path):
                print(f"Warning: {path} not found.")
                return []
            with open(path, mode='r', encoding='utf-8') as f:
                return list(csv.DictReader(f))

        # Read Data
        patients = read_csv('patients.csv')
        doctors = read_csv('doctors.csv')
        appointments = read_csv('appointments.csv')
        treatments = read_csv('treatments.csv')
        billing = read_csv('billing.csv')

        # Insert Doctors
        for row in doctors:
            cursor.execute('''
                INSERT INTO Doctors 
                (doctor_id, first_name, last_name, specialization, phone, email, years_experience, hospital_branch)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (doctor_id) DO NOTHING
            ''', (row.get('doctor_id'), row.get('first_name'), row.get('last_name'), row.get('specialization'),
                  row.get('phone') or row.get('phone_number'), row.get('email'), 
                  int(row.get('years_experience', 0)) if row.get('years_experience') else None, 
                  row.get('hospital_branch')))

        # Handle Insurance Policies dynamically from patients and billing if available
        for row in patients:
            ins_num = row.get('insurance_number')
            if ins_num:
                cursor.execute('''
                    INSERT INTO Insurance_Policies (insurance_number, insurance_provider) 
                    VALUES (%s, %s)
                    ON CONFLICT (insurance_number) DO NOTHING
                ''', (ins_num, row.get('insurance_provider', 'Unknown Provider')))

        # Insert Patients
        for row in patients:
            ins_num = row.get('insurance_number')
            if ins_num == '': 
                ins_num = None
                
            cursor.execute('''
                INSERT INTO Patients 
                (patient_id, first_name, last_name, gender, date_of_birth, phone, email, address, insurance_number)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (patient_id) DO NOTHING
            ''', (row.get('patient_id'), row.get('first_name'), row.get('last_name'), row.get('gender'),
                  row.get('date_of_birth') or None, row.get('phone') or row.get('contact_number'), 
                  row.get('email'), row.get('address'), ins_num))

        # Insert Appointments
        for row in appointments:
            cursor.execute('''
                INSERT INTO Appointments 
                (appointment_id, patient_id, doctor_id, appointment_date, appointment_time, reason, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (appointment_id) DO NOTHING
            ''', (row.get('appointment_id'), row.get('patient_id'), row.get('doctor_id'), 
                  row.get('appointment_date') or None, row.get('appointment_time') or None, 
                  row.get('reason') or row.get('reason_for_visit'), row.get('status')))

        # Handle Treatment Catalog dynamically from treatments if missing
        for row in treatments:
            ttype = row.get('treatment_type')
            if ttype:
                cost = row.get('cost')
                cost = float(cost) if cost else 0.0
                cursor.execute('''
                    INSERT INTO Treatment_Catalog (treatment_type, description, cost) 
                    VALUES (%s, %s, %s)
                    ON CONFLICT (treatment_type) DO NOTHING
                ''', (ttype, row.get('description', f'Description for {ttype}'), cost))
                               
        for row in billing:
            ttype = row.get('treatment_type')
            if ttype:
                cost = row.get('cost')
                cost = float(cost) if cost else 0.0
                cursor.execute('''
                    INSERT INTO Treatment_Catalog (treatment_type, description, cost) 
                    VALUES (%s, %s, %s)
                    ON CONFLICT (treatment_type) DO NOTHING
                ''', (ttype, row.get('description', f'Description for {ttype}'), cost))

        # Insert Treatments
        for row in treatments:
            dur = row.get('duration_minutes')
            dur = int(dur) if dur else 60
            
            cost = row.get('cost')
            cost = float(cost) if cost else 0.0
            
            desc = row.get('description')
            
            cursor.execute('''
                INSERT INTO Treatments 
                (treatment_id, appointment_id, treatment_type, description, cost, treatment_date, duration_minutes)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (treatment_id) DO NOTHING
            ''', (row.get('treatment_id'), row.get('appointment_id'), row.get('treatment_type'), 
                  desc, cost, row.get('treatment_date') or None, dur))

        conn.commit()
        conn.close()
        print("Database initialization complete.")
    except psycopg2.OperationalError as e:
        print(f"Could not connect to PostgreSQL: {e}")
        print("Please ensure PostgreSQL is running and the 'hospital_db' database exists.")
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == '__main__':
    setup_db()
