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
