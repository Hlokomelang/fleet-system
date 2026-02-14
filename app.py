from flask import Flask, render_template, request, redirect, url_for
import sqlite3
from datetime import datetime
import os

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/images'

DATABASE = "fleet.db"
SERVICE_INTERVAL_MONTHS = 6  # 6 months service interval

# ---------------- DATABASE ----------------
def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize DB and insert initial vehicles if empty"""
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS vehicles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plate_number TEXT NOT NULL,
            current_km INTEGER,
            last_service_km INTEGER,
            last_service_date TEXT NOT NULL,
            image_filename TEXT
        )
    """)
    conn.commit()

    # Add initial 13 vehicles if table is empty
    existing = conn.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
    if existing == 0:
        vehicles = [
            {"plate": "A339 BGG", "current_km":20062, "last_service_km":20062, "last_service_date":"2025-11-11"},
            {"plate": "A906 BDR", "current_km":8863, "last_service_km":8863, "last_service_date":"2025-11-25"},
            {"plate": "A967 BCH", "current_km":12050, "last_service_km":12050, "last_service_date":"2025-10-01"},
            {"plate": "A590 BDP", "current_km":16303, "last_service_km":16303, "last_service_date":"2025-11-07"},
            {"plate": "A168 BDW", "current_km":9800, "last_service_km":9800, "last_service_date":"2025-11-06"},
            {"plate": "A829 BDC", "current_km":11310, "last_service_km":11310, "last_service_date":"2025-10-17"},
            {"plate": "A961 BCN", "current_km":9261, "last_service_km":9261, "last_service_date":"2025-11-01"},
            {"plate": "A354 BCT", "current_km":19363, "last_service_km":19363, "last_service_date":"2025-02-04"},
            {"plate": "A515 BBG", "current_km":12016, "last_service_km":12016, "last_service_date":"2025-11-01"},
            {"plate": "A975 BDF", "current_km":8000, "last_service_km":8000, "last_service_date":"2025-09-25"},
            {"plate": "J901 BCH", "current_km":14570, "last_service_km":14570, "last_service_date":"2025-02-20"},
            {"plate": "A387 BDM", "current_km":19810, "last_service_km":19810, "last_service_date":"2025-06-05"},
            {"plate": "A578 BDW", "current_km":12016, "last_service_km":12016, "last_service_date":"2025-11-05"}
        ]
        for v in vehicles:
            conn.execute(
                "INSERT INTO vehicles (plate_number, current_km, last_service_km, last_service_date, image_filename) VALUES (?, ?, ?, ?, ?)",
                (v["plate"], v["current_km"], v["last_service_km"], v["last_service_date"], "placeholder.jpg")
            )
        conn.commit()
        print("✅ 13 vehicles added")
    conn.close()

# ---------------- UTILITY FUNCTIONS ----------------
def months_since(date_string):
    last_service = datetime.strptime(date_string, "%Y-%m-%d")
    today = datetime.today()
    return (today.year - last_service.year) * 12 + today.month - last_service.month

def get_status(months):
    if months >= SERVICE_INTERVAL_MONTHS:
        return "Overdue"
    elif months == SERVICE_INTERVAL_MONTHS - 1:
        return "Due Soon"
    else:
        return "OK"

def next_service_date(last_service_date):
    last_service = datetime.strptime(last_service_date, "%Y-%m-%d")
    month = last_service.month - 1 + SERVICE_INTERVAL_MONTHS
    year = last_service.year + month // 12
    month = month % 12 + 1
    day = min(last_service.day, 28)
    return datetime(year, month, day)

def countdown_days(next_service):
    today = datetime.today()
    delta = next_service - today
    return delta.days

# ---------------- DASHBOARD ----------------
@app.route("/")
def dashboard():
    conn = get_db_connection()
    vehicles = conn.execute("SELECT * FROM vehicles").fetchall()
    conn.close()

    vehicle_data = []
    for v in vehicles:
        months = months_since(v["last_service_date"])
        status = get_status(months)
        next_service = next_service_date(v["last_service_date"])
        days_left = countdown_days(next_service)

        vehicle_data.append({
            "id": v["id"],
            "plate": v["plate_number"],
            "last_service": v["last_service_date"],
            "months": months,
            "status": status,
            "current_km": v["current_km"],
            "last_service_km": v["last_service_km"],
            "image": v["image_filename"] if v["image_filename"] else "placeholder.jpg",
            "next_service": next_service.strftime("%Y-%m-%d"),
            "days_left": days_left
        })

    total = len(vehicle_data)
    return render_template("dashboard.html", vehicles=vehicle_data, total=total)

# ---------------- ADD VEHICLE ----------------
@app.route("/add", methods=["GET", "POST"])
def add_vehicle():
    if request.method == "POST":
        plate = request.form["plate"]
        current_km = request.form["current_km"]
        last_service_km = request.form["last_service_km"]
        last_service_date = request.form["last_service_date"]

        file = request.files.get("image")
        if file and file.filename != "":
            filename = f"{plate.replace(' ','_')}_{file.filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        else:
            filename = "placeholder.jpg"

        conn = get_db_connection()
        conn.execute(
            "INSERT INTO vehicles (plate_number, current_km, last_service_km, last_service_date, image_filename) VALUES (?, ?, ?, ?, ?)",
            (plate, current_km, last_service_km, last_service_date, filename)
        )
        conn.commit()
        conn.close()
        return redirect(url_for("dashboard"))

    return render_template("add_vehicle.html")

# ---------------- UPDATE SERVICE (with image) ----------------
@app.route("/service/<int:vehicle_id>", methods=["GET", "POST"])
def update_service(vehicle_id):
    conn = get_db_connection()
    vehicle = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()

    if request.method == "POST":
        new_km = request.form["current_km"]
        last_service_date = request.form["last_service_date"]

        # Handle image upload
        file = request.files.get("image")
        if file and file.filename != "":
            filename = f"{vehicle['plate_number'].replace(' ','_')}_{file.filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        else:
            filename = vehicle["image_filename"] if vehicle["image_filename"] else "placeholder.jpg"

        conn.execute(
            "UPDATE vehicles SET current_km = ?, last_service_km = ?, last_service_date = ?, image_filename = ? WHERE id = ?",
            (new_km, new_km, last_service_date, filename, vehicle_id)
        )
        conn.commit()
        conn.close()
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template("update_service.html", vehicle=vehicle)

# ---------------- FILTER STATUS ----------------
@app.route("/status/<status>")
def filter_status(status):
    conn = get_db_connection()
    vehicles = conn.execute("SELECT * FROM vehicles").fetchall()
    conn.close()

    filtered = []
    for v in vehicles:
        months = months_since(v["last_service_date"])
        vehicle_status = get_status(months)
        if vehicle_status == status:
            next_service = next_service_date(v["last_service_date"])
            days_left = countdown_days(next_service)
            filtered.append({
                "id": v["id"],
                "plate": v["plate_number"],
                "last_service": v["last_service_date"],
                "months": months,
                "status": vehicle_status,
                "current_km": v["current_km"],
                "last_service_km": v["last_service_km"],
                "image": v["image_filename"] if v["image_filename"] else "placeholder.jpg",
                "next_service": next_service.strftime("%Y-%m-%d"),
                "days_left": days_left
            })

    return render_template("status_table.html", vehicles=filtered, status=status)

# ---------------- DELETE VEHICLE ----------------
@app.route("/delete/<int:vehicle_id>")
def delete_vehicle(vehicle_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM vehicles WHERE id = ?", (vehicle_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("dashboard"))

# ---------------- MAIN ----------------
if __name__ == "__main__":
    # Ensure upload folder exists
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])

    # Initialize database
    init_db()

    # Start Flask server
    app.run(debug=True)
