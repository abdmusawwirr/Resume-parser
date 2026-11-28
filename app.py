import os
from pathlib import Path
from flask import Flask, flash, redirect, render_template, request, url_for
from dotenv import load_dotenv
import psycopg
from psycopg.rows import dict_row
from parser import extract_pdf_text, parse_resume

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "development-only-change-me")
DATABASE_URL = os.getenv("DATABASE_URL")

def get_connection():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is missing. Copy .env.example to .env and configure PostgreSQL.")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)

def initialize_database():
    sql = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with get_connection() as conn:
        conn.execute(sql)

@app.route("/", methods=["GET"])
def home():
    search = request.args.get("q", "").strip()
    with get_connection() as conn:
        if search:
            pattern = f"%{search}%"
            candidates = conn.execute(
                """SELECT * FROM candidates
                   WHERE full_name ILIKE %s OR email ILIKE %s OR skills ILIKE %s
                   ORDER BY created_at DESC""",
                (pattern, pattern, pattern),
            ).fetchall()
        else:
            candidates = conn.execute(
                "SELECT * FROM candidates ORDER BY created_at DESC"
            ).fetchall()
    return render_template("index.html", candidates=candidates, search=search)

@app.post("/upload")
def upload():
    uploaded = request.files.get("resume")
    if not uploaded or not uploaded.filename:
        flash("Choose a PDF resume first.", "error")
        return redirect(url_for("home"))
    if not uploaded.filename.lower().endswith(".pdf"):
        flash("Only PDF files are accepted.", "error")
        return redirect(url_for("home"))

    try:
        text = extract_pdf_text(uploaded.stream)
        result = parse_resume(text)
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO candidates
                   (full_name, email, phone, skills, education, original_filename)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (
                    result["full_name"], result["email"], result["phone"],
                    ", ".join(result["skills"]), "\n".join(result["education"]),
                    uploaded.filename,
                ),
            )
        flash("Resume parsed and saved. Please verify the extracted details.", "success")
    except Exception as error:
        app.logger.exception("Resume processing failed")
        flash(f"Could not process this resume: {error}", "error")
    return redirect(url_for("home"))

@app.route("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    initialize_database()
    app.run(debug=True, port=5001)
