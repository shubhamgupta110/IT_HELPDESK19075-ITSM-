from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
from datetime import datetime, timedelta
import os

app = Flask(__name__)
app.secret_key = "supersecretkey"

# -------- DATABASE SETUP --------
def init_db():
    conn = sqlite3.connect("helpdesk.db")
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE,
                    password TEXT,
                    role TEXT)''')

    c.execute('''CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT,
                    title TEXT,
                    description TEXT,
                    priority TEXT,
                    status TEXT,
                    created_at TEXT,
                    deadline TEXT)''')

    # Default users
    c.execute("INSERT OR IGNORE INTO users (username,password,role) VALUES ('admin','admin123','Admin')")
    c.execute("INSERT OR IGNORE INTO users (username,password,role) VALUES ('user1','user123','User')")

    conn.commit()
    conn.close()

init_db()

# -------- LOGIN --------
@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("helpdesk.db")
        c = conn.cursor()
        c.execute("SELECT role FROM users WHERE username=? AND password=?",(username,password))
        user = c.fetchone()
        conn.close()

        if user:
            session["username"] = username
            session["role"] = user[0]
            return redirect(url_for("dashboard"))
        else:
            return render_template("login.html", error="Invalid Credentials")

    return render_template("login.html")

# -------- DASHBOARD --------
@app.route("/dashboard")
def dashboard():
    if "username" not in session:
        return redirect(url_for("login"))

    if session["role"] == "Admin":
        return redirect(url_for("admin_dashboard"))

    return render_template("dashboard.html", username=session["username"])

# -------- RAISE TICKET --------
@app.route("/raise", methods=["GET","POST"])
def raise_ticket():
    if request.method == "POST":
        title = request.form["title"]
        desc = request.form["description"]
        priority = request.form["priority"]

        created = datetime.now()

        # SLA Logic
        if priority == "High":
            deadline = created + timedelta(hours=8)
        elif priority == "Medium":
            deadline = created + timedelta(hours=24)
        else:
            deadline = created + timedelta(hours=48)

        conn = sqlite3.connect("helpdesk.db")
        c = conn.cursor()
        c.execute("INSERT INTO tickets (username,title,description,priority,status,created_at,deadline) VALUES (?,?,?,?,?,?,?)",
                  (session["username"], title, desc, priority, "Open", created.isoformat(), deadline.isoformat()))
        conn.commit()
        conn.close()

        return redirect(url_for("dashboard"))

    return render_template("raise_ticket.html")

# -------- USER VIEW TICKETS --------
@app.route("/mytickets")
def mytickets():
    if "username" not in session:
        return redirect(url_for("login"))

    conn = sqlite3.connect("helpdesk.db")
    c = conn.cursor()

    c.execute("""
        SELECT id, title, priority, status, deadline
        FROM tickets
        WHERE username = ?
        ORDER BY id DESC
    """, (session["username"],))

    tickets = c.fetchall()
    conn.close()

    return render_template("mytickets.html", tickets=tickets)

# -------- ADMIN DASHBOARD --------
@app.route("/admin")
def admin_dashboard():
    conn = sqlite3.connect("helpdesk.db")
    c = conn.cursor()
    c.execute("SELECT * FROM tickets")
    tickets = c.fetchall()
    conn.close()

    now = datetime.now()

    updated_tickets = []
    for t in tickets:
        deadline = datetime.fromisoformat(t[7])
        sla_status = "Breached" if now > deadline and t[5] != "Resolved" else "Within SLA"
        updated_tickets.append(t + (sla_status,))

    return render_template("admin_dashboard.html", tickets=updated_tickets)

# -------- UPDATE STATUS --------
@app.route("/update/<int:id>")
def update_status(id):
    conn = sqlite3.connect("helpdesk.db")
    c = conn.cursor()
    c.execute("UPDATE tickets SET status='Resolved' WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect(url_for("admin_dashboard"))

# -------- LOGOUT --------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# -------- MAIN --------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))  # Render automatically sets PORT
    app.run(host="0.0.0.0", port=port)