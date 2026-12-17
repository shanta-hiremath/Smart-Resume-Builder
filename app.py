from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import os
import uuid
import qrcode
import sqlite3

app = Flask(__name__)
app.secret_key = "smart_resume_secret_key"
def create_user_table():

    conn = sqlite3.connect("resume.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


create_user_table()

@app.before_request
def require_login():

    allowed_routes = [
        "register",
        "login",
        "logout",
        "forgot_password",
        "static"
    ]

    if request.endpoint not in allowed_routes:
        if "username" not in session:
            return redirect(url_for("login"))


@app.route("/", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            return render_template(
                "register.html",
                error="Please enter username and password."
            )

        hashed_password = generate_password_hash(password)

        conn = sqlite3.connect("resume.db")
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

        return redirect(url_for("login", registered="success"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        conn = sqlite3.connect("resume.db")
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
    error="Invalid username or password. Please try again."
)

    return render_template("login.html")

@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not password or not confirm_password:
            return render_template(
                "forgot_password.html",
                error="Please fill all fields."
            )

        if password != confirm_password:
            return render_template(
                "forgot_password.html",
                error="Passwords do not match!"
            )

        hashed_password = generate_password_hash(password)

        conn = sqlite3.connect("resume.db")
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,)
        )

        user = cursor.fetchone()

        if user:
            cursor.execute(
                "UPDATE users SET password = ? WHERE username = ?",
                (hashed_password, username)
            )
            conn.commit()
            conn.close()

            return redirect(url_for("login", reset="success"))

        conn.close()

        return render_template(
            "forgot_password.html",
            error="Username not found."
        )

    return render_template("forgot_password.html")

@app.route("/home")
def home():

    if "username" not in session:
        return redirect(url_for("login"))

    return render_template("index.html")


@app.route("/logout")
def logout():

    session.clear()
    return redirect(url_for("login"))


@app.route("/resume")
def resume():
    return render_template("resume_form.html")


@app.route("/generate", methods=["GET", "POST"])
def generate():
    if request.method == "GET":
        return redirect(url_for("resume"))

    details = request.form.to_dict()
    linkedin = details.get("linkedin", "").strip()

    qr_image = None

    if linkedin:
        if not linkedin.startswith(("http://", "https://")):
            linkedin = "https://" + linkedin
            details["linkedin"] = linkedin

        qr_dir = os.path.join(app.static_folder, "qr")
        os.makedirs(qr_dir, exist_ok=True)

        filename = f"linkedin_{uuid.uuid4().hex}.png"
        filepath = os.path.join(qr_dir, filename)

        qr = qrcode.make(linkedin)
        qr.save(filepath)

        qr_image = f"qr/{filename}"

    return render_template(
        "result.html",
        details=details,
        qr_image=qr_image
    )
@app.route("/video_resume", methods=["POST"])
def video_resume():
    details = request.form.to_dict()

    linkedin = details.get("linkedin", "").strip()
    qr_image = None

    if linkedin:
        if not linkedin.startswith(("http://", "https://")):
            linkedin = "https://" + linkedin

        details["linkedin"] = linkedin

        qr_dir = os.path.join(app.static_folder, "qr")
        os.makedirs(qr_dir, exist_ok=True)

        filename = f"video_linkedin_{uuid.uuid4().hex}.png"
        filepath = os.path.join(qr_dir, filename)

        qr = qrcode.make(linkedin)
        qr.save(filepath)

        qr_image = "qr/" + filename

    return render_template(
        "video_resume.html",
        details=details,
        qr_image=qr_image
    )
@app.route("/skill_passport")
def skill_passport():
    return render_template("skill_passport.html")


@app.route("/save_skills", methods=["POST"])
def save_skills():

    conn = sqlite3.connect("resume.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS student_skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            semester TEXT,
            skills TEXT,
            certificate TEXT
        )
    """)

    # Remove older duplicate records
    cursor.execute("""
        DELETE FROM student_skills
        WHERE id NOT IN (
            SELECT MAX(id)
            FROM student_skills
            GROUP BY semester
        )
    """)

    # Ensure each semester is stored only once
    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS unique_semester
        ON student_skills(semester)
    """)

    for i in range(1, 9):

        semester = f"{i} Semester"
        skills = request.form.get(f"skills_{i}", "")
        certificate = request.form.get(f"certificate_{i}", "")

        cursor.execute("""
            INSERT OR REPLACE INTO student_skills
            (semester, skills, certificate)
            VALUES (?, ?, ?)
        """, (semester, skills, certificate))

    conn.commit()
    conn.close()

    return """
        <h2>All 8 Semester Skills Saved Successfully!</h2>
        <a href="/view_skills">View My Saved Skills</a>
    """


@app.route("/view_skills")
def view_skills():

    conn = sqlite3.connect("resume.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT semester, skills, certificate
        FROM student_skills
        ORDER BY id DESC
    """)

    records = cursor.fetchall()
    conn.close()

    unique_skills = {}

    for item in records:
        number = ''.join(c for c in item[0] if c.isdigit())

        if number and number not in unique_skills:
            unique_skills[number] = item

    skills = list(reversed(list(unique_skills.values())))

    return render_template(
        "view_skills.html",
        skills=skills
    )
if __name__ == "__main__":
    app.run(debug=True)