import os
import pymysql
from functools import wraps
from flask import Flask, request, redirect, session, flash, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

def load_env(path):
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k, v)

load_env(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

def db():
    return pymysql.connect(
        host=os.environ["DB_HOST"], user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"], database=os.environ["DB_NAME"],
        cursorclass=pymysql.cursors.DictCursor, autocommit=True, connect_timeout=5)

def run(sql, args=(), fetch=None):
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            if fetch == "one":
                return cur.fetchone()
            if fetch == "all":
                return cur.fetchall()
    finally:
        conn.close()

def init_db():
    run("""CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) UNIQUE NOT NULL,
        password_hash VARCHAR(255) NOT NULL)""")
    run("""CREATE TABLE IF NOT EXISTS employees (
        emp_id VARCHAR(10) PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        department VARCHAR(50),
        email VARCHAR(100),
        salary INT)""")
    try:
        run("ALTER TABLE users ADD COLUMN role VARCHAR(10) NOT NULL DEFAULT 'user'")
        run("UPDATE users SET role='admin'")
    except pymysql.MySQLError:
        pass

def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get("user"):
            return redirect("/login")
        return f(*a, **kw)
    return wrapper

LAYOUT = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Employee Management System</title>
<style>
:root{--accent:#2b6cb0;--bg:#f4f6fa;--line:#dfe4ec}
*{box-sizing:border-box}
body{margin:0;font-family:Segoe UI,Arial,sans-serif;background:var(--bg);color:#1a2433}
.wrap{max-width:980px;margin:0 auto;padding:24px 16px}
header{background:linear-gradient(135deg,#1f3a5f,#2b6cb0);color:#fff;border-radius:12px;padding:28px 24px;margin-bottom:20px}
.eyebrow{font-size:12px;letter-spacing:2px;opacity:.85}
header h1{margin:6px 0;font-size:28px}
header p{margin:0;opacity:.9}
.userbar{text-align:right;font-size:13px;margin-bottom:8px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:20px}
.card h2{margin:0 0 12px;font-size:18px}
.row{display:flex;gap:10px;flex-wrap:wrap}
input{padding:9px;border:1px solid #c5ccd8;border-radius:6px;flex:1;min-width:150px}
button,.btn{background:var(--accent);color:#fff;border:0;border-radius:6px;padding:9px 14px;cursor:pointer;text-decoration:none;font-size:14px;display:inline-block}
button.danger{background:#c53030}
.btn.light{background:#e8edf5;color:#1f3a5f}
table{border-collapse:collapse;width:100%}
th,td{padding:10px;border-bottom:1px solid var(--line);text-align:left;font-size:14px}
th{background:#f0f3f8}
.scroll{overflow-x:auto}
.msg{background:#e6f0fb;border-left:4px solid var(--accent);padding:10px;margin-bottom:16px;border-radius:6px}
footer{text-align:center;color:#667085;font-size:13px;margin-top:10px}
.inline{display:inline}
.head{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
</style></head><body><div class="wrap">
{% if session.get('user') %}<div class="userbar">Logged in as {{ session['user'] }} | <a href="/logout">Logout</a></div>{% endif %}
<header><div class="eyebrow">AWS CLOUD PROJECT</div><h1>Employee Management System</h1><p>Add employees and view records stored in Amazon RDS MySQL.</p></header>
{% for m in get_flashed_messages() %}<div class="msg">{{ m }}</div>{% endfor %}
%%CONTENT%%
<footer>Amazon EC2 &middot; Amazon RDS MySQL &middot; Amazon VPC &middot; Security Groups</footer>
</div></body></html>"""

def page(body, **ctx):
    return render_template_string(LAYOUT.replace("%%CONTENT%%", body), **ctx)

LOGIN = """<h3>Login</h3>
<form method="post">
<input name="username" placeholder="Username" required>
<input name="password" type="password" placeholder="Password" required>
<button>Login</button></form>
<p>New here? <a href="/register">Create an account</a></p>"""

REGISTER = """<h3>Create user</h3>
<form method="post">
<input name="username" placeholder="Username" required>
<input name="password" type="password" placeholder="Password (min 6 characters)" required>
<button>Create</button></form>"""

INDEX = """<div class="card"><h2>Add employee</h2>
<form method="post" action="/add" class="row">
<input name="emp_id" placeholder="Employee ID (E001)" required maxlength="10">
<input name="name" placeholder="Full name" required>
<input name="email" type="email" placeholder="Email">
<input name="department" placeholder="Department">
<input name="salary" type="number" placeholder="Salary (optional)">
<button>Save employee</button></form></div>
<div class="card"><div class="head"><div><h2 style="margin:0">Employee directory</h2><small>Live records from Amazon RDS MySQL</small></div>
<a class="btn light" href="/">Refresh</a></div>
<form method="get" class="row" style="margin:10px 0">
<input name="q" value="{{ q }}" placeholder="Search by ID, name or department"><button>Search</button>{% if q %}<a class="btn light" href="/">Clear</a>{% endif %}</form>
<div class="scroll"><table>
<tr><th>Employee ID</th><th>Name</th><th>Email</th><th>Department</th><th>Salary</th><th>Actions</th></tr>
{% for e in employees %}
<tr><td>{{ e.emp_id }}</td><td>{{ e.name }}</td><td>{{ e.email or "" }}</td><td>{{ e.department or "" }}</td>
<td>{{ e.salary if e.salary is not none else "" }}</td>
<td><a class="btn light" href="/edit/{{ e.emp_id }}">Edit</a>
{% if session.get('role') == 'admin' %}<form class="inline" method="post" action="/delete/{{ e.emp_id }}" onsubmit="return confirm('Delete this employee?')"><button class="danger">Delete</button></form>{% endif %}</td></tr>
{% else %}<tr><td colspan="6">No employees found.</td></tr>{% endfor %}
</table></div><p>Total shown: {{ employees|length }}</p></div>"""

EDIT = """<h3>Edit employee {{ e.emp_id }}</h3>
<form method="post">
<input value="{{ e.emp_id }}" disabled>
<input name="name" value="{{ e.name }}" required>
<input name="department" value="{{ e.department or '' }}">
<input name="email" type="email" value="{{ e.email or '' }}">
<input name="salary" type="number" value="{{ e.salary if e.salary is not none else '' }}">
<button>Save</button> <a href="/">Cancel</a></form>"""

def salary_value(v):
    v = (v or "").strip()
    return int(v) if v else None

@app.route("/health")
def health():
    run("SELECT 1")
    return "ok"

@app.route("/login", methods=["GET", "POST"])
def login():
    first = run("SELECT COUNT(*) AS c FROM users", fetch="one")["c"] == 0
    if request.method == "POST":
        u = request.form["username"].strip()
        user = run("SELECT * FROM users WHERE username=%s", (u,), "one")
        if user and check_password_hash(user["password_hash"], request.form["password"]):
            session["user"] = u
            session["role"] = user.get("role", "user")
            return redirect("/")
        flash("Invalid username or password")
    return page(LOGIN, first=first)

@app.route("/register", methods=["GET", "POST"])
def register():
    first = run("SELECT COUNT(*) AS c FROM users", fetch="one")["c"] == 0
    if request.method == "POST":
        u = request.form["username"].strip()
        p = request.form["password"]
        if len(p) < 6:
            flash("Password must be at least 6 characters")
        else:
            try:
                run("INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
                    (u, generate_password_hash(p), "admin" if first else "user"))
                flash("Account created. Please log in.")
                return redirect("/login")
            except pymysql.err.IntegrityError:
                flash("That username already exists")
    return page(REGISTER)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/")
@login_required
def index():
    q = request.args.get("q", "").strip()
    if q:
        like = "%" + q + "%"
        rows = run("SELECT * FROM employees WHERE emp_id LIKE %s OR name LIKE %s OR department LIKE %s ORDER BY emp_id",
                   (like, like, like), "all")
    else:
        rows = run("SELECT * FROM employees ORDER BY emp_id", fetch="all")
    return page(INDEX, employees=rows, q=q)

@app.route("/add", methods=["POST"])
@login_required
def add():
    try:
        run("INSERT INTO employees (emp_id, name, department, email, salary) VALUES (%s,%s,%s,%s,%s)",
            (request.form["emp_id"].strip(), request.form["name"].strip(),
             request.form.get("department", "").strip(), request.form.get("email", "").strip(),
             salary_value(request.form.get("salary"))))
        flash("Employee added")
    except pymysql.err.IntegrityError:
        flash("That employee ID already exists")
    return redirect("/")

@app.route("/edit/<emp_id>", methods=["GET", "POST"])
@login_required
def edit(emp_id):
    e = run("SELECT * FROM employees WHERE emp_id=%s", (emp_id,), "one")
    if not e:
        flash("Employee not found")
        return redirect("/")
    if request.method == "POST":
        run("UPDATE employees SET name=%s, department=%s, email=%s, salary=%s WHERE emp_id=%s",
            (request.form["name"].strip(), request.form.get("department", "").strip(),
             request.form.get("email", "").strip(), salary_value(request.form.get("salary")), emp_id))
        flash("Employee updated")
        return redirect("/")
    return page(EDIT, e=e)

@app.route("/delete/<emp_id>", methods=["POST"])
@login_required
def delete(emp_id):
    if session.get("role") != "admin":
        flash("Only an admin can delete employees")
        return redirect("/")
    run("DELETE FROM employees WHERE emp_id=%s", (emp_id,))
    flash("Employee deleted")
    return redirect("/")

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
