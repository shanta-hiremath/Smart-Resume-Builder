
from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import json
import uuid
import qrcode
import os

app = Flask(__name__)
app.secret_key = "smart_resume_secret_key"

DATABASE = "resume.db"
QR_FOLDER = os.path.join("static", "qr")
os.makedirs(QR_FOLDER, exist_ok=True)
PUBLIC_URL = "https://smart-resume-builder-4e0s.onrender.com"


# ---------------- DATABASE ----------------

def get_db():
    return sqlite3.connect(DATABASE)


def create_tables():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS resumes (
            id TEXT PRIMARY KEY,
            username TEXT,
            details TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS student_skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            semester TEXT,
            skills TEXT,
            certificate TEXT
        )
    """)

    conn.commit()
    conn.close()

create_tables()

QR_FOLDER = os.path.join("static", "qr")
os.makedirs(QR_FOLDER, exist_ok=True)


# ---------------- ONE COMMON QR CODE ----------------

def create_common_qr():
    common_url = PUBLIC_URL.rstrip("/") + "/create_resume"

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4
    )

    qr.add_data(common_url)
    qr.make(fit=True)

    image = qr.make_image(
        fill_color="black",
        back_color="white"
    )

    image.save(os.path.join(QR_FOLDER, "common_resume_qr.png"))


create_common_qr()


# ---------------- LOGIN PROTECTION ----------------

@app.before_request
def require_login():

    allowed_routes = [
        "register",
        "login",
        "logout",
        "forgot_password",
        "static",
        "public_resume",
        "create_resume",
        "generate",
        "video_resume"
    ]

    if request.endpoint not in allowed_routes:
        if "username" not in session:
            return redirect(url_for("login"))


# ---------------- REGISTRATION ----------------

@app.route("/", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            return render_template("register.html")

        hashed_password = generate_password_hash(password)

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,)
        )

        existing_user = cursor.fetchone()

        if existing_user:
            cursor.execute(
                "UPDATE users SET password = ? WHERE username = ?",
                (hashed_password, username)
            )
        else:
            cursor.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, hashed_password)
            )

        conn.commit()
        conn.close()

        return redirect(url_for("login"))

    return render_template("register.html")


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT password FROM users WHERE username = ?",
            (username,)
        )

        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[0], password):
            session["username"] = username
            return redirect(url_for("home"))

        return render_template(
            "login.html",
            error="Invalid username or password"
        )

    return render_template("login.html")


# ---------------- FORGOT PASSWORD ----------------

@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if password != confirm_password:
            return render_template(
                "forgot_password.html",
                error="Passwords do not match"
            )

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,)
        )

        user = cursor.fetchone()

        if user:
            hashed_password = generate_password_hash(password)

            cursor.execute(
                "UPDATE users SET password = ? WHERE username = ?",
                (hashed_password, username)
            )

            conn.commit()
            conn.close()

            return redirect(url_for("login"))

        conn.close()

        return render_template(
            "forgot_password.html",
            error="Username not found"
        )

    return render_template("forgot_password.html")


# ---------------- HOME ----------------

@app.route("/home")
def home():
    return render_template(
        "index.html",
        common_qr="qr/common_resume_qr.png"
    )


# ---------------- PUBLIC RESUME CREATION ----------------

@app.route("/create_resume")
def create_resume():
    return render_template("resume_form.html")


# Keep the old logged-in resume route working
@app.route("/resume")
def resume():
    return render_template("resume_form.html")


# ---------------- GENERATE PERSONAL RESUME ----------------

@app.route("/generate", methods=["GET", "POST"])
def generate():

    if request.method == "GET":
        return redirect(url_for("create_resume"))

    details = request.form.to_dict()

    linkedin = details.get("linkedin", "").strip()

    if linkedin and not linkedin.startswith(("http://", "https://")):
        linkedin = "https://" + linkedin

    details["linkedin"] = linkedin

    resume_id = uuid.uuid4().hex

    username = session.get("username", "Guest")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO resumes (id, username, details)
        VALUES (?, ?, ?)
    """, (
        resume_id,
        username,
        json.dumps(details)
    ))

    conn.commit()
    conn.close()

    return redirect(
        url_for("public_resume", resume_id=resume_id)
    )


# ---------------- PUBLIC COMPLETE RESUME ----------------

@app.route("/public_resume/<resume_id>")
def public_resume(resume_id):

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT details FROM resumes WHERE id = ?",
        (resume_id,)
    )

    record = cursor.fetchone()
    conn.close()

    if record is None:
        return "Resume not found", 404

    details = json.loads(record[0])

    return render_template(
        "public_resume.html",
        details=details,
        resume_id=resume_id
    )


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------- VIDEO RESUME ----------------


# ---------------- VIDEO RESUME ----------------

@app.route("/video_resume/<resume_id>")
def video_resume(resume_id):

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT details FROM resumes WHERE id = ?",
        (resume_id,)
    )

    record = cursor.fetchone()
    conn.close()

    if record is None:
        return "Resume not found", 404

    details = json.loads(record[0])

    return render_template(
        "video_resume.html",
        details=details,
        resume_id=resume_id
    )


# ---------------- SKILL PASSPORT ----------------

@app.route("/skill_passport")
def skill_passport():
    return render_template("skill_passport.html")


# ---------------- SAVE SEMESTER SKILLS ----------------

@app.route("/save_skills", methods=["POST"])
def save_skills():

    conn = get_db()
    cursor = conn.cursor()

    for i in range(1, 9):

        semester = f"{i} Semester"
        skills = request.form.get(f"skills_{i}", "")
        certificate = request.form.get(f"certificate_{i}", "")

        cursor.execute("""
            SELECT id FROM student_skills
            WHERE semester = ?
        """, (semester,))

        existing = cursor.fetchone()

        if existing:
            cursor.execute("""
                UPDATE student_skills
                SET skills = ?, certificate = ?
                WHERE semester = ?
            """, (skills, certificate, semester))
        else:
            cursor.execute("""
                INSERT INTO student_skills
                (semester, skills, certificate)
                VALUES (?, ?, ?)
            """, (semester, skills, certificate))

    conn.commit()
    conn.close()

    return redirect(url_for("view_skills"))


# ---------------- VIEW SKILLS ----------------

@app.route("/view_skills")
def view_skills():

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT semester, skills, certificate
        FROM student_skills
        ORDER BY id ASC
    """)

    skills = cursor.fetchall()
    conn.close()

    return render_template(
        "view_skills.html",
        skills=skills
    )


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":
    app.run(debug=True)
