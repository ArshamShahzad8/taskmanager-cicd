"""Task Manager - a simple Flask web application backed by a MySQL database.

Used for CSC336 Assignment 3 (Jenkins CI/CD pipeline on AWS EC2).
"""
import os
import time

import pymysql
from flask import Flask, jsonify, redirect, render_template, request, url_for

app = Flask(__name__)

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "3306")),
    "user": os.environ.get("DB_USER", "taskuser"),
    "password": os.environ.get("DB_PASSWORD", "taskpass"),
    "database": os.environ.get("DB_NAME", "taskdb"),
    "cursorclass": pymysql.cursors.DictCursor,
    "autocommit": True,
}


def get_connection():
    """Open a new connection to the MySQL database server."""
    return pymysql.connect(**DB_CONFIG)


def init_db(retries=30, delay=2):
    """Create the tasks table, waiting for the database container to be ready."""
    for attempt in range(1, retries + 1):
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tasks (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        title VARCHAR(200) NOT NULL,
                        done BOOLEAN NOT NULL DEFAULT FALSE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
            conn.close()
            print("Database initialised.", flush=True)
            return
        except pymysql.MySQLError as err:
            print(f"DB not ready (attempt {attempt}/{retries}): {err}", flush=True)
            time.sleep(delay)
    raise RuntimeError("Could not connect to the database server.")


@app.route("/")
def index():
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT id, title, done FROM tasks ORDER BY id DESC")
        tasks = cur.fetchall()
    conn.close()
    return render_template("index.html", tasks=tasks)


@app.route("/add", methods=["POST"])
def add_task():
    title = request.form.get("title", "").strip()
    if title:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("INSERT INTO tasks (title) VALUES (%s)", (title,))
        conn.close()
    return redirect(url_for("index"))


@app.route("/toggle/<int:task_id>", methods=["POST"])
def toggle_task(task_id):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("UPDATE tasks SET done = NOT done WHERE id = %s", (task_id,))
    conn.close()
    return redirect(url_for("index"))


@app.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
    conn.close()
    return redirect(url_for("index"))


@app.route("/health")
def health():
    """Health check used by the pipeline to confirm app <-> DB connectivity."""
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok")
            cur.fetchone()
        conn.close()
        return jsonify(status="ok", database="connected"), 200
    except pymysql.MySQLError as err:
        return jsonify(status="error", database=str(err)), 500


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.environ.get("APP_PORT", "5000")))
