"""
=============================================================================
Hospital Management System — Main Application
=============================================================================

HOW THIS FILE IS ORGANISED:
  1. Imports & setup
  2. Database helper functions  (get_conn, db_query, db_execute)
  3. Home page route
  4. PATIENTS routes   (list, add, edit, delete)
  5. DOCTORS routes    (list, add, edit, delete)
  6. APPOINTMENTS routes (list, add, edit, delete)
  7. TREATMENTS routes  (list, add, edit, delete)
  8. DASHBOARD route   (complex analytical queries)

DATABASE RULES WE FOLLOW:
  - Database: PostgreSQL (SQLite is not allowed)
  - Driver:   psycopg2  (this is a dbapi2-compatible driver)
  - No ORM:   We write every SQL query by hand — no SQLAlchemy, no Django ORM

MAIN TABLES (each has 3+ non-key columns as required):
  1. patients      — personal info, has FK → insurance_policies
  2. doctors       — doctor info
  3. appointments  — links patients & doctors, has FK → patients & doctors
  4. treatments    — treatment records, has FK → appointments

EXTRA TABLES (do not need to meet any criteria):
  - insurance_policies  — insurance lookup table
  - treatment_catalog   — stores standard costs/descriptions per treatment type
=============================================================================
"""

import os
import psycopg2
import psycopg2.extras   # needed for RealDictCursor (returns rows as dicts)
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "hospital_secret"   # required for flash messages to work


# =============================================================================
# DATABASE CONNECTION
# =============================================================================
# We use os.getlogin() so the username is read from the operating system.
# This means the app works on any computer without changing the code.
# If needed, you can override it:  DB_USER=myname python3 app.py

DB_USER = os.environ.get("DB_USER", os.getlogin())
DB = dict(host="localhost", port=5432, user=DB_USER, dbname="hospital_db")


def get_conn():
    """Open and return a new connection to the PostgreSQL database."""
    return psycopg2.connect(**DB)


def db_query(sql, params=()):
    """
    Run a SELECT query and return all matching rows as a list of dicts.
    Example:
        rows = db_query("SELECT * FROM patients WHERE patient_id = %s", ("P001",))
        print(rows[0]["first_name"])
    """
    conn = get_conn()
    # RealDictCursor makes each row behave like a dictionary, e.g. row["name"]
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    return rows


def db_execute(sql, params=()):
    """
    Run an INSERT, UPDATE, or DELETE statement.
    Changes are saved with conn.commit() before closing.
    Example:
        db_execute("DELETE FROM patients WHERE patient_id = %s", ("P001",))
    """
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(sql, params)
    conn.commit()   # save changes to the database
    conn.close()


# =============================================================================
# HOME PAGE
# =============================================================================

@app.route("/")
def home():
    """Show the home page with a count of rows in each main table."""
    patients_count     = db_query("SELECT COUNT(*) AS n FROM patients")[0]["n"]
    doctors_count      = db_query("SELECT COUNT(*) AS n FROM doctors")[0]["n"]
    appointments_count = db_query("SELECT COUNT(*) AS n FROM appointments")[0]["n"]
    treatments_count   = db_query("SELECT COUNT(*) AS n FROM treatments")[0]["n"]

    return render_template("home.html",
        patients_count=patients_count,
        doctors_count=doctors_count,
        appointments_count=appointments_count,
        treatments_count=treatments_count)


# =============================================================================
# TABLE 1: PATIENTS
#
# Schema:
#   patient_id (PK), first_name, last_name, gender, date_of_birth,
#   phone, email, address, insurance_number (FK → insurance_policies)
#
# Non-key columns: first_name, last_name, gender, date_of_birth,
#                  phone, email, address, insurance_number  → 8 columns ✓
# Foreign key: insurance_number → insurance_policies        → FK ✓
# =============================================================================

@app.route("/patients")
def patients_list():
    """Show all patients in a table, ordered by ID."""
    rows = db_query("SELECT * FROM patients ORDER BY patient_id")
    return render_template("patients_list.html", patients=rows)


@app.route("/patients/add", methods=["GET", "POST"])
def patients_add():
    """
    GET  → show an empty Add Patient form
    POST → validate the form, then insert a new row into the patients table
    """
    if request.method == "POST":
        # --- Read values submitted from the HTML form ---
        pid    = request.form.get("patient_id", "").strip()
        fname  = request.form.get("first_name", "").strip()
        lname  = request.form.get("last_name", "").strip()
        gender = request.form.get("gender", "").strip()
        dob    = request.form.get("date_of_birth", "").strip() or None
        phone  = request.form.get("phone", "").strip()
        email  = request.form.get("email", "").strip()
        addr   = request.form.get("address", "").strip()
        ins    = request.form.get("insurance_number", "").strip() or None

        # --- Server-side validation ---
        errors = []
        if not pid:
            errors.append("Patient ID is required.")
        if not fname:
            errors.append("First name is required.")
        if not lname:
            errors.append("Last name is required.")
        if pid:
            # Check the database: does this ID already exist?
            exists = db_query("SELECT 1 FROM patients WHERE patient_id = %s", (pid,))
            if exists:
                errors.append(f"Patient ID '{pid}' already exists.")
        if email and "@" not in email:
            errors.append("Email is not valid.")

        # If there are errors, flash them and show the form again
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("patient_form.html", action="add", form=request.form)

        # --- If a new insurance number was entered, add it to insurance_policies first ---
        # This is necessary because of the FOREIGN KEY constraint on insurance_number.
        if ins:
            ins_exists = db_query(
                "SELECT 1 FROM insurance_policies WHERE insurance_number = %s", (ins,)
            )
            if not ins_exists:
                db_execute(
                    "INSERT INTO insurance_policies (insurance_number, insurance_provider) VALUES (%s, %s)",
                    (ins, "Unknown Provider")
                )

        # --- Insert the new patient row ---
        db_execute("""
            INSERT INTO patients
                (patient_id, first_name, last_name, gender, date_of_birth,
                 phone, email, address, insurance_number)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (pid, fname, lname, gender, dob, phone, email, addr, ins))

        flash(f"Patient {fname} {lname} added successfully.", "success")
        return redirect(url_for("patients_list"))

    # GET request — show empty form
    return render_template("patient_form.html", action="add", form={})


@app.route("/patients/edit/<pid>", methods=["GET", "POST"])
def patients_edit(pid):
    """
    GET  → show the Edit Patient form pre-filled with existing data
    POST → validate the form, then UPDATE the patient row in the database
    """
    # First fetch the existing patient — if not found, redirect with an error
    patient = db_query("SELECT * FROM patients WHERE patient_id = %s", (pid,))
    if not patient:
        flash("Patient not found.", "error")
        return redirect(url_for("patients_list"))
    patient = patient[0]   # fetchall() returns a list; we want the first row

    if request.method == "POST":
        fname  = request.form.get("first_name", "").strip()
        lname  = request.form.get("last_name", "").strip()
        gender = request.form.get("gender", "").strip()
        dob    = request.form.get("date_of_birth", "").strip() or None
        phone  = request.form.get("phone", "").strip()
        email  = request.form.get("email", "").strip()
        addr   = request.form.get("address", "").strip()
        ins    = request.form.get("insurance_number", "").strip() or None

        errors = []
        if not fname:
            errors.append("First name is required.")
        if not lname:
            errors.append("Last name is required.")
        if email and "@" not in email:
            errors.append("Email is not valid.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("patient_form.html", action="edit",
                                   form=request.form, patient=patient)

        # Auto-insert insurance number if it's new
        if ins:
            ins_exists = db_query(
                "SELECT 1 FROM insurance_policies WHERE insurance_number = %s", (ins,)
            )
            if not ins_exists:
                db_execute(
                    "INSERT INTO insurance_policies (insurance_number, insurance_provider) VALUES (%s, %s)",
                    (ins, "Unknown Provider")
                )

        # UPDATE the patient row — WHERE clause ensures only this patient is changed
        db_execute("""
            UPDATE patients
            SET first_name=%s, last_name=%s, gender=%s, date_of_birth=%s,
                phone=%s, email=%s, address=%s, insurance_number=%s
            WHERE patient_id = %s
        """, (fname, lname, gender, dob, phone, email, addr, ins, pid))

        flash("Patient updated.", "success")
        return redirect(url_for("patients_list"))

    # GET — show the form pre-filled with the patient's current values
    return render_template("patient_form.html", action="edit", form=patient, patient=patient)


@app.route("/patients/delete/<pid>", methods=["POST"])
def patients_delete(pid):
    """
    Delete a patient and all their related appointments and treatments.
    We must delete child rows first (treatments → appointments → patient)
    to avoid violating FOREIGN KEY constraints.

    ACID fix: all three DELETE statements share ONE connection and ONE commit.
    If any step fails, the entire delete rolls back automatically — no partial
    deletion can leave the database in an inconsistent state.
    """
    # Step 1: Find all appointments that belong to this patient
    # (we still use db_query here — it's a read, not a write, so it's fine separately)
    appts = db_query("SELECT appointment_id FROM appointments WHERE patient_id = %s", (pid,))

    # Steps 2–4: Delete treatments → appointments → patient in ONE atomic transaction
    conn = get_conn()
    try:
        cur = conn.cursor()

        # Step 2: Delete treatments linked to each appointment
        for a in appts:
            cur.execute("DELETE FROM treatments WHERE appointment_id = %s", (a["appointment_id"],))

        # Step 3: Delete the appointments themselves
        cur.execute("DELETE FROM appointments WHERE patient_id = %s", (pid,))

        # Step 4: Now it is safe to delete the patient
        cur.execute("DELETE FROM patients WHERE patient_id = %s", (pid,))

        conn.commit()   # ONE commit — all three steps saved together atomically
    except Exception:
        conn.rollback() # if anything failed, undo ALL steps in this transaction
        raise           # re-raise so Flask can handle the error
    finally:
        conn.close()

    flash("Patient deleted.", "success")
    return redirect(url_for("patients_list"))


# =============================================================================
# TABLE 2: DOCTORS
#
# Schema:
#   doctor_id (PK), first_name, last_name, specialization,
#   phone, email, years_experience, hospital_branch
#
# Non-key columns: first_name, last_name, specialization, phone,
#                  email, years_experience, hospital_branch  → 7 columns ✓
# =============================================================================

@app.route("/doctors")
def doctors_list():
    """Show all doctors in a table, ordered by ID."""
    rows = db_query("SELECT * FROM doctors ORDER BY doctor_id")
    return render_template("doctors_list.html", doctors=rows)


@app.route("/doctors/add", methods=["GET", "POST"])
def doctors_add():
    """Add a new doctor. Validates ID uniqueness and experience range."""
    if request.method == "POST":
        did    = request.form.get("doctor_id", "").strip()
        fname  = request.form.get("first_name", "").strip()
        lname  = request.form.get("last_name", "").strip()
        spec   = request.form.get("specialization", "").strip()
        phone  = request.form.get("phone", "").strip()
        email  = request.form.get("email", "").strip()
        yrs    = request.form.get("years_experience", "0").strip()
        branch = request.form.get("hospital_branch", "").strip()

        errors = []
        if not did:
            errors.append("Doctor ID is required.")
        if not fname:
            errors.append("First name is required.")
        if not lname:
            errors.append("Last name is required.")
        if did:
            exists = db_query("SELECT 1 FROM doctors WHERE doctor_id = %s", (did,))
            if exists:
                errors.append(f"Doctor ID '{did}' already exists.")
        # Validate that years_experience is a whole number between 0 and 60
        try:
            yrs_int = int(yrs)
            if yrs_int < 0 or yrs_int > 60:
                errors.append("Years of experience must be between 0 and 60.")
        except ValueError:
            errors.append("Years of experience must be a number.")
            yrs_int = 0

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("doctor_form.html", action="add", form=request.form)

        db_execute("""
            INSERT INTO doctors
                (doctor_id, first_name, last_name, specialization,
                 phone, email, years_experience, hospital_branch)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (did, fname, lname, spec, phone, email, yrs_int, branch))

        flash(f"Dr. {fname} {lname} added.", "success")
        return redirect(url_for("doctors_list"))

    return render_template("doctor_form.html", action="add", form={})


@app.route("/doctors/edit/<did>", methods=["GET", "POST"])
def doctors_edit(did):
    """Edit an existing doctor's information."""
    doctor = db_query("SELECT * FROM doctors WHERE doctor_id = %s", (did,))
    if not doctor:
        flash("Doctor not found.", "error")
        return redirect(url_for("doctors_list"))
    doctor = doctor[0]

    if request.method == "POST":
        fname  = request.form.get("first_name", "").strip()
        lname  = request.form.get("last_name", "").strip()
        spec   = request.form.get("specialization", "").strip()
        phone  = request.form.get("phone", "").strip()
        email  = request.form.get("email", "").strip()
        yrs    = request.form.get("years_experience", "0").strip()
        branch = request.form.get("hospital_branch", "").strip()

        errors = []
        if not fname:
            errors.append("First name is required.")
        if not lname:
            errors.append("Last name is required.")
        try:
            yrs_int = int(yrs)
            if yrs_int < 0 or yrs_int > 60:
                errors.append("Years of experience must be between 0 and 60.")
        except ValueError:
            errors.append("Years of experience must be a number.")
            yrs_int = 0

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("doctor_form.html", action="edit",
                                   form=request.form, doctor=doctor)

        db_execute("""
            UPDATE doctors
            SET first_name=%s, last_name=%s, specialization=%s,
                phone=%s, email=%s, years_experience=%s, hospital_branch=%s
            WHERE doctor_id = %s
        """, (fname, lname, spec, phone, email, yrs_int, branch, did))

        flash("Doctor updated.", "success")
        return redirect(url_for("doctors_list"))

    return render_template("doctor_form.html", action="edit", form=doctor, doctor=doctor)


@app.route("/doctors/delete/<did>", methods=["POST"])
def doctors_delete(did):
    """
    Delete a doctor. Must delete child records first (same FK cascade rule
    as patients_delete — treatments first, then appointments, then doctor).

    ACID fix: all DELETE statements share ONE connection and ONE commit.
    If any step fails, the entire delete rolls back automatically.
    """
    appts = db_query("SELECT appointment_id FROM appointments WHERE doctor_id = %s", (did,))

    conn = get_conn()
    try:
        cur = conn.cursor()

        # Delete treatments linked to each appointment
        for a in appts:
            cur.execute("DELETE FROM treatments WHERE appointment_id = %s", (a["appointment_id"],))

        # Delete the appointments
        cur.execute("DELETE FROM appointments WHERE doctor_id = %s", (did,))

        # Now safe to delete the doctor
        cur.execute("DELETE FROM doctors WHERE doctor_id = %s", (did,))

        conn.commit()   # ONE commit — all steps saved together atomically
    except Exception:
        conn.rollback() # if anything failed, undo ALL steps in this transaction
        raise           # re-raise so Flask can handle the error
    finally:
        conn.close()

    flash("Doctor deleted.", "success")
    return redirect(url_for("doctors_list"))


# =============================================================================
# TABLE 3: APPOINTMENTS
#
# Schema:
#   appointment_id (PK), patient_id (FK → patients),
#   doctor_id (FK → doctors), appointment_date, appointment_time,
#   reason, status
#
# Non-key columns: appointment_date, appointment_time, reason, status → 4 ✓
# Foreign keys: patient_id → patients,  doctor_id → doctors           → 2 FKs ✓
# =============================================================================

@app.route("/appointments")
def appointments_list():
    """
    Show all appointments. We use a JOIN to display patient and doctor names
    instead of just showing the raw IDs.
    
    JOIN explanation:
      appointments JOIN patients  → to get the patient's name
      appointments JOIN doctors   → to get the doctor's name
    """
    rows = db_query("""
        SELECT a.*,
               p.first_name AS patient_first, p.last_name AS patient_last,
               d.first_name AS doctor_first,  d.last_name AS doctor_last
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        JOIN doctors  d ON a.doctor_id  = d.doctor_id
        ORDER BY a.appointment_date DESC
    """)
    return render_template("appointments_list.html", appointments=rows)


@app.route("/appointments/add", methods=["GET", "POST"])
def appointments_add():
    """Add a new appointment. Populates patient and doctor dropdowns from the DB."""
    # Load all patients and doctors to populate the dropdown menus in the form
    patients = db_query("SELECT patient_id, first_name, last_name FROM patients ORDER BY last_name")
    doctors  = db_query("SELECT doctor_id, first_name, last_name, specialization FROM doctors ORDER BY last_name")

    if request.method == "POST":
        aid    = request.form.get("appointment_id", "").strip()
        pid    = request.form.get("patient_id", "").strip()
        did    = request.form.get("doctor_id", "").strip()
        date   = request.form.get("appointment_date", "").strip()
        time   = request.form.get("appointment_time", "").strip() or None
        reason = request.form.get("reason", "").strip()
        status = request.form.get("status", "Scheduled").strip()

        errors = []
        if not aid:
            errors.append("Appointment ID is required.")
        if not pid:
            errors.append("Please select a patient.")
        if not did:
            errors.append("Please select a doctor.")
        if not date:
            errors.append("Appointment date is required.")
        if aid:
            exists = db_query("SELECT 1 FROM appointments WHERE appointment_id = %s", (aid,))
            if exists:
                errors.append(f"Appointment ID '{aid}' already exists.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("appointment_form.html", action="add",
                                   patients=patients, doctors=doctors, form=request.form)

        db_execute("""
            INSERT INTO appointments
                (appointment_id, patient_id, doctor_id, appointment_date,
                 appointment_time, reason, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (aid, pid, did, date, time, reason, status))

        flash("Appointment added.", "success")
        return redirect(url_for("appointments_list"))

    return render_template("appointment_form.html", action="add",
                           patients=patients, doctors=doctors, form={})


@app.route("/appointments/edit/<aid>", methods=["GET", "POST"])
def appointments_edit(aid):
    """Edit an existing appointment."""
    appt = db_query("SELECT * FROM appointments WHERE appointment_id = %s", (aid,))
    if not appt:
        flash("Appointment not found.", "error")
        return redirect(url_for("appointments_list"))
    appt = appt[0]

    patients = db_query("SELECT patient_id, first_name, last_name FROM patients ORDER BY last_name")
    doctors  = db_query("SELECT doctor_id, first_name, last_name, specialization FROM doctors ORDER BY last_name")

    if request.method == "POST":
        pid    = request.form.get("patient_id", "").strip()
        did    = request.form.get("doctor_id", "").strip()
        date   = request.form.get("appointment_date", "").strip()
        time   = request.form.get("appointment_time", "").strip() or None
        reason = request.form.get("reason", "").strip()
        status = request.form.get("status", "Scheduled").strip()

        errors = []
        if not pid:
            errors.append("Please select a patient.")
        if not did:
            errors.append("Please select a doctor.")
        if not date:
            errors.append("Appointment date is required.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("appointment_form.html", action="edit",
                                   patients=patients, doctors=doctors,
                                   form=request.form, appt=appt)

        db_execute("""
            UPDATE appointments
            SET patient_id=%s, doctor_id=%s, appointment_date=%s,
                appointment_time=%s, reason=%s, status=%s
            WHERE appointment_id = %s
        """, (pid, did, date, time, reason, status, aid))

        flash("Appointment updated.", "success")
        return redirect(url_for("appointments_list"))

    return render_template("appointment_form.html", action="edit",
                           patients=patients, doctors=doctors, form=appt, appt=appt)


@app.route("/appointments/delete/<aid>", methods=["POST"])
def appointments_delete(aid):
    """Delete an appointment. Treatments linked to it are deleted first."""
    db_execute("DELETE FROM treatments WHERE appointment_id = %s", (aid,))
    db_execute("DELETE FROM appointments WHERE appointment_id = %s", (aid,))
    flash("Appointment deleted.", "success")
    return redirect(url_for("appointments_list"))


# =============================================================================
# TABLE 4: TREATMENTS
#
# Schema:
#   treatment_id (PK), appointment_id (FK → appointments),
#   treatment_type, description, cost, treatment_date, duration_minutes
#
# Non-key columns: treatment_type, description, cost,
#                  treatment_date, duration_minutes    → 5 columns ✓
# Foreign key: appointment_id → appointments           → FK ✓
# =============================================================================

@app.route("/treatments")
def treatments_list():
    """
    Show all treatments. We JOIN three other tables to display human-readable info:
      - appointments → to get appointment_id context
      - patients     → to display the patient's name
      - doctors      → to display the doctor's name
      - treatment_catalog (LEFT JOIN) → to fill in cost/description if not stored
        directly on the treatment row (uses COALESCE: picks the first non-null value)
    """
    rows = db_query("""
        SELECT t.treatment_id,
               t.appointment_id,
               t.treatment_type,
               t.treatment_date,
               t.duration_minutes,
               COALESCE(t.description, tc.description) AS description,
               COALESCE(t.cost, tc.cost)               AS cost,
               p.first_name AS patient_first, p.last_name AS patient_last,
               d.first_name AS doctor_first,  d.last_name AS doctor_last
        FROM treatments t
        JOIN appointments a ON t.appointment_id = a.appointment_id
        JOIN patients     p ON a.patient_id     = p.patient_id
        JOIN doctors      d ON a.doctor_id      = d.doctor_id
        LEFT JOIN treatment_catalog tc ON t.treatment_type = tc.treatment_type
        ORDER BY t.treatment_date DESC
    """)
    return render_template("treatments_list.html", treatments=rows)


@app.route("/treatments/add", methods=["GET", "POST"])
def treatments_add():
    """Add a new treatment record linked to an existing appointment."""
    # Populate the appointments dropdown — join patients so we can show their name
    appointments = db_query("""
        SELECT a.appointment_id, a.appointment_date, a.reason,
               p.first_name, p.last_name
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        ORDER BY a.appointment_date DESC
    """)

    if request.method == "POST":
        tid   = request.form.get("treatment_id", "").strip()
        aid   = request.form.get("appointment_id", "").strip()
        ttype = request.form.get("treatment_type", "").strip()
        desc  = request.form.get("description", "").strip()
        cost  = request.form.get("cost", "0").strip()
        date  = request.form.get("treatment_date", "").strip() or None
        dur   = request.form.get("duration_minutes", "60").strip()

        errors = []
        if not tid:
            errors.append("Treatment ID is required.")
        if not aid:
            errors.append("Please select an appointment.")
        if not ttype:
            errors.append("Treatment type is required.")
        if tid:
            exists = db_query("SELECT 1 FROM treatments WHERE treatment_id = %s", (tid,))
            if exists:
                errors.append(f"Treatment ID '{tid}' already exists.")
        # Validate cost is a non-negative number
        try:
            cost_f = float(cost)
            if cost_f < 0:
                errors.append("Cost cannot be negative.")
        except ValueError:
            errors.append("Cost must be a number.")
            cost_f = 0
        # Validate duration is a whole number between 1 and 480 minutes (8 hours)
        try:
            dur_int = int(dur)
            if dur_int < 1 or dur_int > 480:
                errors.append("Duration must be between 1 and 480 minutes.")
        except ValueError:
            errors.append("Duration must be a whole number.")
            dur_int = 60

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("treatment_form.html", action="add",
                                   appointments=appointments, form=request.form)

        db_execute("""
            INSERT INTO treatments
                (treatment_id, appointment_id, treatment_type, description,
                 cost, treatment_date, duration_minutes)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (tid, aid, ttype, desc, cost_f, date, dur_int))

        flash("Treatment recorded.", "success")
        return redirect(url_for("treatments_list"))

    return render_template("treatment_form.html", action="add",
                           appointments=appointments, form={})


@app.route("/treatments/edit/<tid>", methods=["GET", "POST"])
def treatments_edit(tid):
    """Edit an existing treatment record."""
    treatment = db_query("SELECT * FROM treatments WHERE treatment_id = %s", (tid,))
    if not treatment:
        flash("Treatment not found.", "error")
        return redirect(url_for("treatments_list"))
    treatment = treatment[0]

    appointments = db_query("""
        SELECT a.appointment_id, a.appointment_date, a.reason,
               p.first_name, p.last_name
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        ORDER BY a.appointment_date DESC
    """)

    if request.method == "POST":
        aid   = request.form.get("appointment_id", "").strip()
        ttype = request.form.get("treatment_type", "").strip()
        desc  = request.form.get("description", "").strip()
        cost  = request.form.get("cost", "0").strip()
        date  = request.form.get("treatment_date", "").strip() or None
        dur   = request.form.get("duration_minutes", "60").strip()

        errors = []
        if not aid:
            errors.append("Please select an appointment.")
        if not ttype:
            errors.append("Treatment type is required.")
        try:
            cost_f = float(cost)
            if cost_f < 0:
                errors.append("Cost cannot be negative.")
        except ValueError:
            errors.append("Cost must be a number.")
            cost_f = 0
        try:
            dur_int = int(dur)
            if dur_int < 1 or dur_int > 480:
                errors.append("Duration must be between 1 and 480 minutes.")
        except ValueError:
            errors.append("Duration must be a whole number.")
            dur_int = 60

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("treatment_form.html", action="edit",
                                   appointments=appointments,
                                   form=request.form, treatment=treatment)

        db_execute("""
            UPDATE treatments
            SET appointment_id=%s, treatment_type=%s, description=%s,
                cost=%s, treatment_date=%s, duration_minutes=%s
            WHERE treatment_id = %s
        """, (aid, ttype, desc, cost_f, date, dur_int, tid))

        flash("Treatment updated.", "success")
        return redirect(url_for("treatments_list"))

    return render_template("treatment_form.html", action="edit",
                           appointments=appointments, form=treatment, treatment=treatment)


@app.route("/treatments/delete/<tid>", methods=["POST"])
def treatments_delete(tid):
    """Delete a single treatment record."""
    db_execute("DELETE FROM treatments WHERE treatment_id = %s", (tid,))
    flash("Treatment deleted.", "success")
    return redirect(url_for("treatments_list"))


# =============================================================================
# DASHBOARD — Complex analytical queries (extra credit / 25%)
#
# These queries go beyond basic CRUD and use:
#   - GROUP BY  : to group rows and calculate aggregates (SUM, COUNT, AVG)
#   - HAVING    : to filter groups (like WHERE but for aggregated results)
#   - Subquery  : a SELECT inside another SELECT
#   - LEFT JOIN : include rows even when there is no matching row in the
#                 other table (e.g. patients with no treatments)
# =============================================================================

@app.route("/dashboard")
def dashboard():

    # Query 1 — Revenue by doctor specialization
    # JOIN: links doctors → appointments → treatments → treatment_catalog
    # GROUP BY: groups all rows by specialization and calculates totals
    q1 = db_query("""
        SELECT d.specialization,
               SUM(tc.cost)                        AS total_revenue,
               COUNT(DISTINCT a.appointment_id)    AS total_appointments
        FROM doctors d
        JOIN appointments      a  ON d.doctor_id       = a.doctor_id
        JOIN treatments        t  ON a.appointment_id  = t.appointment_id
        JOIN treatment_catalog tc ON t.treatment_type  = tc.treatment_type
        GROUP BY d.specialization
        ORDER BY total_revenue DESC
    """)

    # Query 2 — Top 10 patients by lifetime spending
    # LEFT JOIN: keeps patients who have no treatments (their spending = 0)
    # COALESCE: if SUM is NULL (no treatments), return 0 instead
    q2 = db_query("""
        SELECT p.patient_id, p.first_name, p.last_name,
               COALESCE(SUM(tc.cost), 0) AS lifetime_spending
        FROM patients p
        LEFT JOIN appointments      a  ON p.patient_id        = a.patient_id
        LEFT JOIN treatments        t  ON a.appointment_id    = t.appointment_id
        LEFT JOIN treatment_catalog tc ON t.treatment_type    = tc.treatment_type
        GROUP BY p.patient_id, p.first_name, p.last_name
        ORDER BY lifetime_spending DESC
        LIMIT 10
    """)

    # Query 3 — Most frequently used treatments
    # GROUP BY treatment_type to count how many times each was performed
    q3 = db_query("""
        SELECT tc.treatment_type,
               tc.description,
               COUNT(t.treatment_id)        AS usage_count,
               COALESCE(SUM(tc.cost), 0)   AS total_generated
        FROM treatment_catalog tc
        JOIN treatments t ON tc.treatment_type = t.treatment_type
        GROUP BY tc.treatment_type, tc.description
        ORDER BY usage_count DESC
        LIMIT 10
    """)

    # Query 4 — Doctors with more appointments than the average
    # HAVING: filters groups — only keeps doctors above the average
    # Subquery: the inner SELECT calculates the average appointment count
    q4 = db_query("""
        SELECT d.doctor_id, d.first_name, d.last_name,
               COUNT(a.appointment_id) AS appointment_load
        FROM doctors d
        JOIN appointments a ON d.doctor_id = a.doctor_id
        GROUP BY d.doctor_id, d.first_name, d.last_name
        HAVING COUNT(a.appointment_id) > (
            SELECT AVG(appt_count)
            FROM (
                SELECT COUNT(appointment_id) AS appt_count
                FROM appointments
                GROUP BY doctor_id
            ) AS avg_subquery
        )
        ORDER BY appointment_load DESC
    """)

    # Query 5 — Treatments that cost more than the average treatment cost
    # Subquery: calculates the average cost from treatment_catalog
    q5 = db_query("""
        SELECT treatment_type, description, cost
        FROM treatment_catalog
        WHERE cost > (SELECT AVG(cost) FROM treatment_catalog)
        ORDER BY cost DESC
    """)

    return render_template("dashboard.html", q1=q1, q2=q2, q3=q3, q4=q4, q5=q5)


# =============================================================================
# START THE APP
# =============================================================================

if __name__ == "__main__":
    # debug=True gives helpful error messages during development
    # port=5050 avoids conflict with macOS AirPlay which uses port 5000
    app.run(debug=True, port=5050)
