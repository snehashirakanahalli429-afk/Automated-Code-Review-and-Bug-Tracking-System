
import sqlite3
from flask import Flask, render_template, request, redirect, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_connection, create_tables

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

# Create database tables
create_tables()


# HOME
@app.route("/")
def home():
    return render_template("index.html")


# REGISTER
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Please enter username and password.")
            return redirect("/register")

        hashed_password = generate_password_hash(password)
        conn = get_connection()

        try:
            conn.execute(
                "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                        (username, username, hashed_password)
                        )

            conn.commit()

            flash("Registration successful! Please login.")
            return redirect("/login")

        except sqlite3.IntegrityError as e:
            print("Exact registration error:", e)
            flash("Registration database error. Check the terminal.")

        except sqlite3.Error as e:
            print("Registration database error:", e)
            flash("Database error. Check the terminal.")

        finally:
            conn.close()

    return render_template("register.html")


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_connection()

        try:
            user = conn.execute(
                "SELECT * FROM users WHERE username = ?",
                (username,)
            ).fetchone()
        finally:
            conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]

            return redirect("/dashboard")

        flash("Invalid username or password.")

    return render_template("login.html")


# DASHBOARD
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect("/login")

    conn = get_connection()

    bugs = conn.execute(
        "SELECT * FROM bugs WHERE user_id = ? ORDER BY id DESC",
        (session["user_id"],)
    ).fetchall()

    conn.close()

    total = len(bugs)

    pending = sum(
        1 for bug in bugs if bug["status"] == "Pending"
    )

    progress = sum(
        1 for bug in bugs if bug["status"] == "In Progress"
    )

    fixed = sum(
        1 for bug in bugs if bug["status"] == "Fixed"
    )

    issues = session.pop("issues", [])

    return render_template(
        "dashboard.html",
        username=session["username"],
        bugs=bugs,
        total=total,
        pending=pending,
        progress=progress,
        fixed=fixed,
        issues=issues
    )


# CODE REVIEW
@app.route("/review", methods=["POST"])
def review():

    if "user_id" not in session:
        return redirect("/login")

    code = request.form.get("code", "")
    issues = []

    if not code.strip():
        issues.append("Please enter some Python code.")

    else:
        lines = code.splitlines()

        for number, line in enumerate(lines, start=1):

            if len(line) > 79:
                issues.append(
                    f"Line {number}: Line is longer than 79 characters."
                )

            if "TODO" in line:
                issues.append(
                    f"Line {number}: TODO comment found."
                )

        if "eval(" in code:
            issues.append("Warning: Avoid using eval().")

        if "exec(" in code:
            issues.append("Warning: Avoid using exec().")

        if "except:" in code:
            issues.append("Warning: Avoid bare except statements.")

        if not issues:
            issues.append("No basic code review issues found.")

    session["issues"] = issues

    return redirect("/dashboard")


# ADD BUG
@app.route("/add_bug", methods=["POST"])
def add_bug():

    if "user_id" not in session:
        return redirect("/login")

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()

    if not title or not description:
        flash("Please enter bug title and description.")
        return redirect("/dashboard")

    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO bugs (title, description, user_id, status)
            VALUES (?, ?, ?, 'Pending')
        """, (title, description, session["user_id"]))

        conn.commit()
        flash("Bug reported successfully!")

    except sqlite3.Error as e:
        print("Add bug error:", e)
        flash("Unable to report bug.")

    finally:
        conn.close()

    return redirect("/dashboard")


# UPDATE BUG STATUS
@app.route("/update_status/<int:bug_id>", methods=["POST"])
def update_status(bug_id):

    if "user_id" not in session:
        return redirect("/login")

    status = request.form.get("status")

    allowed_statuses = [
        "Pending",
        "In Progress",
        "Fixed"
    ]

    if status not in allowed_statuses:
        flash("Invalid status.")
        return redirect("/dashboard")

    conn = get_connection()

    try:
        cursor = conn.execute("""
            UPDATE bugs
            SET status = ?
            WHERE id = ? AND user_id = ?
        """, (status, bug_id, session["user_id"]))

        conn.commit()

        if cursor.rowcount:
            flash("Bug status updated successfully!")
        else:
            flash("Bug not found.")

    finally:
        conn.close()

    return redirect("/dashboard")


# DELETE BUG
@app.route("/delete_bug/<int:bug_id>", methods=["POST"])
def delete_bug(bug_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_connection()

    try:
        cursor = conn.execute("""
            DELETE FROM bugs
            WHERE id = ? AND user_id = ?
        """, (bug_id, session["user_id"]))

        conn.commit()

        if cursor.rowcount:
            flash("Bug deleted successfully!")
        else:
            flash("Bug not found.")

    finally:
        conn.close()

    return redirect("/dashboard")


# LOGOUT
@app.route("/logout")
def logout():

    session.clear()

    return redirect("/")


# RUN APPLICATION
if __name__ == "__main__":
    app.run(debug=True)
