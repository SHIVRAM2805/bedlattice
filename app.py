from flask import Flask, render_template, request, redirect
import psycopg2
import os
from dotenv import load_dotenv


load_dotenv()

postgre_pass = os.getenv("POSTGRES_PASS")

app = Flask(__name__)

def get_connection():
    return psycopg2.connect(
        host="localhost",
        port=5432,
        database="bedlattice",   # your database name
        user="postgres",
        password= postgre_pass
    )

@app.route("/")
def dashboard():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT bed_number, ward, status FROM beds ORDER BY id")
    beds = cur.fetchall()
    cur.close()
    conn.close()

    total = len(beds)
    free = sum(1 for bed in beds if bed[2] == "Available")

    return render_template("index.html", beds=beds, total=total,
                           free=free, used=total - free)

@app.route("/patients")
def patients():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, bed_number FROM beds WHERE status = 'Available' ORDER BY id")
    free_beds = cur.fetchall()
    cur.execute("""SELECT p.id, p.name, p.age, p.gender, b.bed_number
                   FROM patients p JOIN beds b ON b.id = p.bed_id
                   WHERE p.discharged_on IS NULL ORDER BY p.id""")
    patient_list = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("patients.html", free_beds=free_beds, patients=patient_list)

@app.route("/admit", methods=["POST"])
def admit():
    name = request.form["patient"].strip()
    age = request.form["age"]
    gender = request.form["gender"]
    bed_id = request.form["bed"]
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE beds SET status = 'Occupied' WHERE id = %s AND status = 'Available'", (bed_id,))
    if cur.rowcount == 1:
        cur.execute("INSERT INTO patients (name, age, gender, bed_id) VALUES (%s, %s, %s, %s)",
                    (name, age, gender, bed_id))
        conn.commit()
    cur.close()
    conn.close()
    return redirect("/patients")

@app.route("/discharge/<int:patient_id>", methods=["POST"])
def discharge(patient_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""UPDATE patients SET discharged_on = CURRENT_TIMESTAMP
                   WHERE id = %s AND discharged_on IS NULL RETURNING bed_id""", (patient_id,))
    row = cur.fetchone()
    if row:
        cur.execute("UPDATE beds SET status = 'Available' WHERE id = %s", (row[0],))
        conn.commit()
    cur.close()
    conn.close()
    return redirect("/patients")

@app.route("/resources")
def resources():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT name, total, available FROM resources ORDER BY id")
    resource_list = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("resources.html", resources=resource_list)

@app.route("/save_resource", methods=["POST"])
def save_resource():
    name = request.form["resource"].strip()
    total = int(request.form["total"])
    available = int(request.form["available"])
    if name and 0 <= available <= total:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("UPDATE resources SET total = %s, available = %s WHERE LOWER(name) = LOWER(%s)",
                    (total, available, name))
        if cur.rowcount == 0:
            cur.execute("INSERT INTO resources (name, total, available) VALUES (%s, %s, %s)",
                        (name, total, available))
        conn.commit()
        cur.close()
        conn.close()
    return redirect("/resources")

if __name__ == "__main__":
    app.run(debug=True)