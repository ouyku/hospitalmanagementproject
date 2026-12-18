# hospital management project

a web app for running the basic side of a hospital: patients, doctors, appointments, treatments and billing.

i built this with a teammate for a database class. i designed the postgresql database (5 tables) and wrote the sql for the analytics page.

## what you can do

- add, edit and delete patients, doctors, appointments and treatments
- see a dashboard with an overview
- see an analytics page with numbers pulled from the database using joins, aggregations and subqueries

the sample data is in the `Data/` folder as csv files.

## built with

python, flask, postgresql, html

## run it

you need postgresql running on your computer.

```bash
pip install -r requirements.txt
python3 setup_db.py
python3 app.py
```

`setup_db.py` creates the tables and loads the csv data. you only need to run it once.
