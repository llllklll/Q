from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Flask, jsonify, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data.db")
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin"


app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'patient',
                selected_patient_id INTEGER
            )
            """
        )
        user_cols = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "role" not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'patient'")
        if "selected_patient_id" not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN selected_patient_id INTEGER")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                age INTEGER NOT NULL,
                level TEXT NOT NULL,
                guardian_phone TEXT NOT NULL,
                lat REAL,
                lon REAL,
                location_updated_at TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """
        )
        patient_cols = {row["name"] for row in conn.execute("PRAGMA table_info(patients)").fetchall()}
        if "lat" not in patient_cols:
            conn.execute("ALTER TABLE patients ADD COLUMN lat REAL")
        if "lon" not in patient_cols:
            conn.execute("ALTER TABLE patients ADD COLUMN lon REAL")
        if "location_updated_at" not in patient_cols:
            conn.execute("ALTER TABLE patients ADD COLUMN location_updated_at TEXT")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_patients_user ON patients(user_id)")

        admin_row = conn.execute(
            "SELECT id FROM users WHERE username = ?",
            (ADMIN_USERNAME,),
        ).fetchone()
        admin_hash = generate_password_hash(ADMIN_PASSWORD)
        if admin_row:
            conn.execute(
                "UPDATE users SET role = 'admin', password_hash = ? WHERE id = ?",
                (admin_hash, admin_row["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'admin')",
                (ADMIN_USERNAME, admin_hash),
            )


def current_user_id() -> int | None:
    return session.get("user_id")


def current_user_row() -> sqlite3.Row | None:
    uid = current_user_id()
    if not uid:
        return None
    with get_db() as conn:
        return conn.execute(
            "SELECT id, username, role, selected_patient_id FROM users WHERE id = ?",
            (uid,),
        ).fetchone()


def current_username() -> str | None:
    row = current_user_row()
    return row["username"] if row else None


def current_user_role() -> str | None:
    row = current_user_row()
    return row["role"] if row else None


@app.context_processor
def inject_auth_state():
    role = current_user_role()
    return {
        "is_authenticated": bool(role),
        "current_user": current_username(),
        "current_role": role,
        "is_admin": role == "admin",
    }


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user_id():
            return redirect("/index.html")
        return view(*args, **kwargs)

    return wrapper


def patient_row_to_dict(row: sqlite3.Row) -> dict:
    data = {
        "id": row["id"],
        "name": row["name"],
        "age": row["age"],
        "level": row["level"],
        "guardianPhone": row["guardian_phone"],
        "createdAt": row["created_at"],
    }
    keys = set(row.keys())
    if "lat" in keys and "lon" in keys and row["lat"] is not None and row["lon"] is not None:
        data["location"] = {
            "lat": row["lat"],
            "lon": row["lon"],
            "updatedAt": row["location_updated_at"] if "location_updated_at" in keys else None,
        }
    if "owner_username" in keys:
        data["ownerUsername"] = row["owner_username"]
    return data


def get_selected_patient_for_user(conn: sqlite3.Connection, user: sqlite3.Row) -> sqlite3.Row | None:
    selected_id = user["selected_patient_id"]
    uid = user["id"]
    is_admin = user["role"] == "admin"

    row = None
    if selected_id:
        if is_admin:
            row = conn.execute(
                """
                SELECT id, name, age, level, guardian_phone, lat, lon, location_updated_at, created_at
                FROM patients WHERE id = ?
                """,
                (selected_id,),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT id, name, age, level, guardian_phone, lat, lon, location_updated_at, created_at
                FROM patients WHERE id = ? AND user_id = ?
                """,
                (selected_id, uid),
            ).fetchone()

    if row:
        return row

    if is_admin:
        row = conn.execute(
            """
            SELECT id, name, age, level, guardian_phone, lat, lon, location_updated_at, created_at
            FROM patients ORDER BY id DESC LIMIT 1
            """
        ).fetchone()
    else:
        row = conn.execute(
            """
            SELECT id, name, age, level, guardian_phone, lat, lon, location_updated_at, created_at
            FROM patients WHERE user_id = ? ORDER BY id DESC LIMIT 1
            """,
            (uid,),
        ).fetchone()

    if row:
        conn.execute(
            "UPDATE users SET selected_patient_id = ? WHERE id = ?",
            (row["id"], uid),
        )
    return row


def get_patient_profile_for_user(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    user = conn.execute(
        "SELECT id, selected_patient_id FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if not user:
        return None

    selected_id = user["selected_patient_id"]
    if selected_id:
        row = conn.execute(
            """
            SELECT id, name, age, level, guardian_phone, lat, lon, location_updated_at, created_at
            FROM patients
            WHERE id = ? AND user_id = ?
            """,
            (selected_id, user_id),
        ).fetchone()
        if row:
            return row

    row = conn.execute(
        """
        SELECT id, name, age, level, guardian_phone, lat, lon, location_updated_at, created_at
        FROM patients
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 1
        """,
        (user_id,),
    ).fetchone()
    if row:
        conn.execute(
            "UPDATE users SET selected_patient_id = ? WHERE id = ?",
            (row["id"], user_id),
        )
    return row


def admin_account_to_dict(conn: sqlite3.Connection, user_row: sqlite3.Row) -> dict:
    patient = get_patient_profile_for_user(conn, user_row["id"])
    data = {
        "userId": user_row["id"],
        "username": user_row["username"],
        "hasProfile": bool(patient),
    }
    if patient:
        data["patient"] = patient_row_to_dict(patient)
    else:
        data["patient"] = None
    return data


init_db()


@app.route("/")
def root():
    return redirect("/index.html")


@app.route("/index.html")
def index():
    if current_user_id():
        return redirect("/dashboard.html" if current_user_role() == "admin" else "/patient.html")
    return render_template("index.html")


@app.route("/logout")
def logout_page():
    session.clear()
    return redirect("/index.html")


@app.route("/patient.html")
@login_required
def patient_page():
    if current_user_role() == "admin":
        return redirect("/dashboard.html")
    return render_template("patient.html")


@app.route("/dashboard.html")
@login_required
def dashboard_page():
    return render_template("dashboard.html")


@app.route("/admin-accounts.html")
@login_required
def admin_accounts_page():
    if current_user_role() != "admin":
        return redirect("/dashboard.html")
    return render_template("admin_accounts.html")


@app.route("/qr.html")
@login_required
def qr_page():
    return redirect("/dashboard.html#qr-section")


@app.route("/vision.html")
def vision_page():
    return render_template("vision.html")


@app.route("/about.html")
def about_page():
    return render_template("about.html")


@app.route("/contact.html")
def contact_page():
    return render_template("contact.html")


@app.route("/emergency.html")
def emergency_page():
    return render_template("emergency.html")


# ===== Auth API =====
@app.route("/api/session")
def api_session():
    row = current_user_row()
    if not row:
        return jsonify({"authenticated": False})
    return jsonify(
        {
            "authenticated": True,
            "username": row["username"],
            "role": row["role"],
            "isAdmin": row["role"] == "admin",
        }
    )


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    confirm = data.get("confirm") or ""

    if not username or not password:
        return jsonify({"ok": False, "message": "اكمل جميع الحقول"}), 400
    if password != confirm:
        return jsonify({"ok": False, "message": "كلمتا المرور غير متطابقتين"}), 400

    with get_db() as conn:
        existing = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if existing:
            return jsonify({"ok": False, "message": "اسم المستخدم موجود بالفعل"}), 400

        pw_hash = generate_password_hash(password)
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'patient')",
            (username, pw_hash),
        )
        user_id = cur.lastrowid

    session["user_id"] = user_id
    return jsonify({"ok": True, "message": "تم إنشاء الحساب بنجاح ✅"})


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"ok": False, "message": "اكمل جميع الحقول"}), 400

    with get_db() as conn:
        row = conn.execute(
            "SELECT id, password_hash, role FROM users WHERE username = ?", (username,)
        ).fetchone()

    if not row:
        return jsonify({"ok": False, "message": "المستخدم غير موجود"}), 404

    if not check_password_hash(row["password_hash"], password):
        return jsonify({"ok": False, "message": "كلمة المرور خاطئة"}), 400

    session["user_id"] = row["id"]
    return jsonify(
        {
            "ok": True,
            "message": "تم تسجيل الدخول بنجاح ✅",
            "role": row["role"],
            "isAdmin": row["role"] == "admin",
        }
    )


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


# ===== Patients API =====
@app.route("/api/patients", methods=["GET"])
def api_patients():
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401
    with get_db() as conn:
        user = conn.execute(
            "SELECT id, role, selected_patient_id FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not user:
            return jsonify({"ok": False, "message": "غير مصرح"}), 401

        if user["role"] == "admin":
            rows = conn.execute(
                """
                SELECT p.id, p.name, p.age, p.level, p.guardian_phone, p.lat, p.lon, p.location_updated_at, p.created_at,
                       u.username AS owner_username
                FROM patients p
                JOIN users u ON u.id = p.user_id
                ORDER BY p.id DESC
                """
            ).fetchall()
        else:
            row = get_selected_patient_for_user(conn, user)
            rows = [row] if row else []
    return jsonify({"ok": True, "patients": [patient_row_to_dict(r) for r in rows]})


@app.route("/api/patients", methods=["POST"])
def api_create_patient():
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    level = (data.get("level") or "").strip()
    guardian_phone = (data.get("guardianPhone") or "").strip()
    age_raw = data.get("age")
    try:
        age = int(age_raw)
    except (TypeError, ValueError):
        age = 0

    if not name or not level or not guardian_phone or age <= 0:
        return jsonify({"ok": False, "message": "اكمل جميع بيانات المريض"}), 400

    with get_db() as conn:
        user = conn.execute(
            "SELECT id, role FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not user:
            return jsonify({"ok": False, "message": "غير مصرح"}), 401
        if user["role"] == "admin":
            return jsonify({"ok": False, "message": "حساب الإدارة لا يضيف بيانات مريض"}), 403

        existing = conn.execute(
            """
            SELECT id
            FROM patients
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (uid,),
        ).fetchone()

        if existing:
            patient_id = existing["id"]
            conn.execute(
                """
                UPDATE patients
                SET name = ?, age = ?, level = ?, guardian_phone = ?
                WHERE id = ?
                """,
                (name, age, level, guardian_phone, patient_id),
            )
            message = "تم تحديث بياناتك بنجاح ✅"
        else:
            created_at = datetime.utcnow().isoformat()
            cur = conn.execute(
                """
                INSERT INTO patients (user_id, name, age, level, guardian_phone, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (uid, name, age, level, guardian_phone, created_at),
            )
            patient_id = cur.lastrowid
            message = "تم حفظ بياناتك بنجاح ✅"

        conn.execute(
            "UPDATE users SET selected_patient_id = ? WHERE id = ?",
            (patient_id, uid),
        )

        row = conn.execute(
            "SELECT id, name, age, level, guardian_phone, lat, lon, location_updated_at, created_at FROM patients WHERE id = ?",
            (patient_id,),
        ).fetchone()

    return jsonify({"ok": True, "patient": patient_row_to_dict(row), "message": message})


@app.route("/api/patients/selected", methods=["GET"])
def api_selected_patient():
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401

    with get_db() as conn:
        user = conn.execute(
            "SELECT id, role, selected_patient_id FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not user:
            return jsonify({"ok": False, "message": "غير مصرح"}), 401
        row = get_selected_patient_for_user(conn, user)

    return jsonify({"ok": True, "patient": patient_row_to_dict(row) if row else None})


@app.route("/api/patients/location", methods=["POST"])
def api_update_patient_location():
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401

    data = request.get_json(silent=True) or {}
    lat_raw = data.get("lat")
    lon_raw = data.get("lon")
    try:
        lat = float(lat_raw)
        lon = float(lon_raw)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "message": "بيانات الموقع غير صحيحة"}), 400

    if lat < -90 or lat > 90 or lon < -180 or lon > 180:
        return jsonify({"ok": False, "message": "بيانات الموقع غير صحيحة"}), 400

    with get_db() as conn:
        user = conn.execute(
            "SELECT id, role, selected_patient_id FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not user:
            return jsonify({"ok": False, "message": "غير مصرح"}), 401
        if user["role"] == "admin":
            return jsonify({"ok": False, "message": "تحديث الموقع متاح من حساب المريض فقط"}), 403

        patient = get_selected_patient_for_user(conn, user)
        if not patient:
            return jsonify({"ok": False, "message": "احفظ بياناتك أولاً"}), 404

        updated_at = datetime.utcnow().isoformat()
        conn.execute(
            """
            UPDATE patients
            SET lat = ?, lon = ?, location_updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (lat, lon, updated_at, patient["id"], uid),
        )

        row = conn.execute(
            """
            SELECT id, name, age, level, guardian_phone, lat, lon, location_updated_at, created_at
            FROM patients
            WHERE id = ? AND user_id = ?
            """,
            (patient["id"], uid),
        ).fetchone()

    return jsonify({"ok": True, "patient": patient_row_to_dict(row)})


@app.route("/api/patients/select", methods=["POST"])
def api_select_patient():
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401

    data = request.get_json(silent=True) or {}
    pid = data.get("id")
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "message": "بيانات غير صحيحة"}), 400

    with get_db() as conn:
        user = conn.execute(
            "SELECT id, role FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not user:
            return jsonify({"ok": False, "message": "غير مصرح"}), 401

        if user["role"] == "admin":
            row = conn.execute("SELECT id FROM patients WHERE id = ?", (pid,)).fetchone()
        else:
            row = conn.execute(
                "SELECT id FROM patients WHERE id = ? AND user_id = ?",
                (pid, uid),
            ).fetchone()
        if not row:
            return jsonify({"ok": False, "message": "المريض غير موجود"}), 404
        conn.execute(
            "UPDATE users SET selected_patient_id = ? WHERE id = ?",
            (pid, uid),
        )

    return jsonify({"ok": True})


# ===== Admin Accounts API =====
@app.route("/api/admin/accounts", methods=["GET"])
def api_admin_list_accounts():
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401

    with get_db() as conn:
        admin_user = conn.execute(
            "SELECT id, role FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not admin_user or admin_user["role"] != "admin":
            return jsonify({"ok": False, "message": "صلاحية غير كافية"}), 403

        rows = conn.execute(
            """
            SELECT id, username
            FROM users
            WHERE role = 'patient'
            ORDER BY id DESC
            """
        ).fetchall()
        accounts = [admin_account_to_dict(conn, row) for row in rows]
    return jsonify({"ok": True, "accounts": accounts})


@app.route("/api/admin/accounts", methods=["POST"])
def api_admin_create_account():
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401

    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    name = (data.get("name") or "").strip()
    level = (data.get("level") or "").strip()
    guardian_phone = (data.get("guardianPhone") or "").strip()
    age_raw = data.get("age")
    try:
        age = int(age_raw) if age_raw not in (None, "") else None
    except (TypeError, ValueError):
        age = None

    if not username or not password:
        return jsonify({"ok": False, "message": "اكتب اسم المستخدم وكلمة المرور"}), 400

    has_profile_input = any([name, level, guardian_phone, age is not None])
    if has_profile_input and (not name or not level or not guardian_phone or not age or age <= 0):
        return jsonify({"ok": False, "message": "اكمل بيانات المريض كاملة أو اتركها فارغة"}), 400

    with get_db() as conn:
        admin_user = conn.execute(
            "SELECT id, role FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not admin_user or admin_user["role"] != "admin":
            return jsonify({"ok": False, "message": "صلاحية غير كافية"}), 403

        exists = conn.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if exists:
            return jsonify({"ok": False, "message": "اسم المستخدم موجود بالفعل"}), 400

        pw_hash = generate_password_hash(password)
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'patient')",
            (username, pw_hash),
        )
        user_id = cur.lastrowid

        if has_profile_input:
            created_at = datetime.utcnow().isoformat()
            pcur = conn.execute(
                """
                INSERT INTO patients (user_id, name, age, level, guardian_phone, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, name, age, level, guardian_phone, created_at),
            )
            conn.execute(
                "UPDATE users SET selected_patient_id = ? WHERE id = ?",
                (pcur.lastrowid, user_id),
            )

        row = conn.execute(
            "SELECT id, username FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        account = admin_account_to_dict(conn, row)

    return jsonify({"ok": True, "message": "تم إنشاء حساب المريض بنجاح ✅", "account": account})


@app.route("/api/admin/accounts/<int:target_user_id>", methods=["PATCH"])
def api_admin_update_account(target_user_id: int):
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401

    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    name = (data.get("name") or "").strip()
    level = (data.get("level") or "").strip()
    guardian_phone = (data.get("guardianPhone") or "").strip()
    age_raw = data.get("age")
    try:
        age = int(age_raw) if age_raw not in (None, "") else None
    except (TypeError, ValueError):
        age = None

    with get_db() as conn:
        admin_user = conn.execute(
            "SELECT id, role FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not admin_user or admin_user["role"] != "admin":
            return jsonify({"ok": False, "message": "صلاحية غير كافية"}), 403

        target = conn.execute(
            "SELECT id, username, role FROM users WHERE id = ?",
            (target_user_id,),
        ).fetchone()
        if not target or target["role"] != "patient":
            return jsonify({"ok": False, "message": "حساب المريض غير موجود"}), 404

        if username:
            dup = conn.execute(
                "SELECT id FROM users WHERE username = ? AND id != ?",
                (username, target_user_id),
            ).fetchone()
            if dup:
                return jsonify({"ok": False, "message": "اسم المستخدم مستخدم لحساب آخر"}), 400
            conn.execute(
                "UPDATE users SET username = ? WHERE id = ?",
                (username, target_user_id),
            )

        has_profile_input = any(
            [
                ("name" in data and data.get("name") is not None),
                ("age" in data and data.get("age") is not None),
                ("level" in data and data.get("level") is not None),
                ("guardianPhone" in data and data.get("guardianPhone") is not None),
            ]
        )

        if has_profile_input:
            if not name or not level or not guardian_phone or not age or age <= 0:
                return jsonify({"ok": False, "message": "اكمل بيانات المريض كاملة"}), 400

            current_profile = get_patient_profile_for_user(conn, target_user_id)
            if current_profile:
                conn.execute(
                    """
                    UPDATE patients
                    SET name = ?, age = ?, level = ?, guardian_phone = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (name, age, level, guardian_phone, current_profile["id"], target_user_id),
                )
            else:
                created_at = datetime.utcnow().isoformat()
                pcur = conn.execute(
                    """
                    INSERT INTO patients (user_id, name, age, level, guardian_phone, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (target_user_id, name, age, level, guardian_phone, created_at),
                )
                conn.execute(
                    "UPDATE users SET selected_patient_id = ? WHERE id = ?",
                    (pcur.lastrowid, target_user_id),
                )

        row = conn.execute(
            "SELECT id, username FROM users WHERE id = ?",
            (target_user_id,),
        ).fetchone()
        account = admin_account_to_dict(conn, row)

    return jsonify({"ok": True, "message": "تم تحديث حساب المريض", "account": account})


@app.route("/api/admin/accounts/<int:target_user_id>/password", methods=["POST"])
def api_admin_change_account_password(target_user_id: int):
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401

    data = request.get_json(silent=True) or {}
    password = data.get("password") or ""
    if not password:
        return jsonify({"ok": False, "message": "اكتب كلمة المرور الجديدة"}), 400

    with get_db() as conn:
        admin_user = conn.execute(
            "SELECT id, role FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not admin_user or admin_user["role"] != "admin":
            return jsonify({"ok": False, "message": "صلاحية غير كافية"}), 403

        target = conn.execute(
            "SELECT id, role FROM users WHERE id = ?",
            (target_user_id,),
        ).fetchone()
        if not target or target["role"] != "patient":
            return jsonify({"ok": False, "message": "حساب المريض غير موجود"}), 404

        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (generate_password_hash(password), target_user_id),
        )
    return jsonify({"ok": True, "message": "تم تغيير كلمة المرور بنجاح"})


@app.route("/api/admin/accounts/<int:target_user_id>", methods=["DELETE"])
def api_admin_delete_account(target_user_id: int):
    uid = current_user_id()
    if not uid:
        return jsonify({"ok": False, "message": "غير مصرح"}), 401

    with get_db() as conn:
        admin_user = conn.execute(
            "SELECT id, role FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not admin_user or admin_user["role"] != "admin":
            return jsonify({"ok": False, "message": "صلاحية غير كافية"}), 403

        target = conn.execute(
            "SELECT id, role FROM users WHERE id = ?",
            (target_user_id,),
        ).fetchone()
        if not target or target["role"] != "patient":
            return jsonify({"ok": False, "message": "حساب المريض غير موجود"}), 404

        patient_ids = [
            row["id"]
            for row in conn.execute(
                "SELECT id FROM patients WHERE user_id = ?",
                (target_user_id,),
            ).fetchall()
        ]
        if patient_ids:
            placeholders = ",".join(["?"] * len(patient_ids))
            conn.execute(
                f"UPDATE users SET selected_patient_id = NULL WHERE selected_patient_id IN ({placeholders})",
                patient_ids,
            )

        conn.execute("DELETE FROM patients WHERE user_id = ?", (target_user_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (target_user_id,))

    return jsonify({"ok": True, "message": "تم حذف حساب المريض"})


# ===== Public emergency API =====
@app.route("/api/public/patient")
def api_public_patient():
    pid = request.args.get("id")
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return jsonify({"ok": False, "patient": None}), 404

    with get_db() as conn:
        row = conn.execute(
            "SELECT id, name, age, level, guardian_phone, lat, lon, location_updated_at, created_at FROM patients WHERE id = ?",
            (pid,),
        ).fetchone()

    return jsonify({"ok": True, "patient": patient_row_to_dict(row) if row else None})


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
