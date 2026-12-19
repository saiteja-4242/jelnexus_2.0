from contextlib import closing
from datetime import datetime
import json
import sqlite3

from jalnexus.config import (
    DB_PATH,
    DEFAULT_SOURCES,
    ISSUE_OPTIONS,
    TIME_FORMAT,
    URGENCY_OPTIONS,
)


def now_str() -> str:
    return datetime.now().strftime(TIME_FORMAT)


def normalize_text(value) -> str:
    return " ".join(str(value or "").strip().split())


def normalize_area(value) -> str:
    return normalize_text(value).title()


def clean_mobile(value) -> str:
    return (
        str(value or "")
        .replace(" ", "")
        .replace("-", "")
        .replace("+91", "")
        .strip()
    )


def mask_mobile(mobile) -> str:
    digits = str(mobile or "").strip()
    if len(digits) >= 4:
        return f"******{digits[-4:]}"
    return "******"


def parse_timestamp(ts_str):
    if not ts_str:
        return None
    text = str(ts_str).strip()
    for fmt in (TIME_FORMAT, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def safe_int(value, default=0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def safe_float(value, default=0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def format_ticket(complaint_id: int) -> str:
    return f"JN-{int(complaint_id):03d}"


def format_proposal_code(proposal_id: int) -> str:
    return f"AP-{int(proposal_id):03d}"


def infer_urgency(issue: str, explicit: str | None = None) -> str:
    if explicit in URGENCY_OPTIONS:
        return explicit
    if issue == "No Water Supply":
        return "Critical"
    if issue == "Water Quality Concern":
        return "High"
    return "Normal"


def compute_priority_score(
    issue: str,
    urgency: str,
    required_litres: int,
    created_at: str | None = None,
    status: str = "Pending",
) -> tuple[int, list[str]]:
    """Transparent rule-based priority score (0-100) with human-readable reasons."""
    if status in ("Resolved", "Verified"):
        return 0, [f"Complaint {status.lower()}"]

    score = 0
    reasons = []

    urgency_pts = {"Critical": 40, "High": 25, "Normal": 10}.get(urgency, 10)
    score += urgency_pts
    reasons.append(f"Urgency: {urgency} (+{urgency_pts})")

    issue_pts = {
        "No Water Supply": 25,
        "Water Quality Concern": 20,
        "Water Shortage": 15,
        "Pipeline Leakage": 12,
        "Low Water Pressure": 8,
    }.get(issue, 10)
    score += issue_pts
    reasons.append(f"Issue type (+{issue_pts})")

    litres = max(0, safe_int(required_litres))
    if litres >= 20000:
        score += 15
        reasons.append("High demand >= 20k L (+15)")
    elif litres >= 5000:
        score += 10
        reasons.append("Medium demand >= 5k L (+10)")
    elif litres > 0:
        score += 5
        reasons.append("Standard demand (+5)")

    dt = parse_timestamp(created_at)
    if dt:
        age_hours = max(0.0, (datetime.now() - dt).total_seconds() / 3600.0)
        if age_hours >= 24:
            score += 20
            reasons.append("Waiting > 24h (+20)")
        elif age_hours >= 12:
            score += 10
            reasons.append("Waiting > 12h (+10)")

    return min(100, score), reasons


def age_hours(ts_str: str | None) -> float | None:
    dt = parse_timestamp(ts_str)
    if not dt:
        return None
    return max(0.0, (datetime.now() - dt).total_seconds() / 3600.0)


def is_delayed(complaint: dict, threshold_hours: int = 24) -> bool:
    if complaint.get("status", "Pending") in ("Resolved", "Verified"):
        return False
    hrs = age_hours(complaint.get("created_at"))
    return hrs is not None and hrs >= threshold_hours


def get_connection(db_path=None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _create_tables(conn: sqlite3.Connection) -> None:
    # Keep legacy tables intact if they already exist (or create empty for fresh installs)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE,
            mobile TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('citizen', 'authority', 'admin')),
            area TEXT DEFAULT '',
            designation TEXT DEFAULT '',
            is_active INTEGER NOT NULL DEFAULT 1,
            is_demo INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT UNIQUE NOT NULL,
            legacy_report_id INTEGER UNIQUE,
            citizen_user_id INTEGER,
            citizen_name TEXT NOT NULL,
            mobile TEXT NOT NULL,
            area TEXT NOT NULL,
            area_norm TEXT NOT NULL,
            issue TEXT NOT NULL,
            urgency TEXT NOT NULL DEFAULT 'Normal',
            required_litres INTEGER NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Pending',
            priority_score INTEGER NOT NULL DEFAULT 25,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            is_demo INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (citizen_user_id) REFERENCES users(id) ON DELETE SET NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS complaint_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            remark TEXT DEFAULT '',
            updated_by_name TEXT DEFAULT 'System',
            updated_by_role TEXT DEFAULT 'system',
            created_at TEXT NOT NULL,
            FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS water_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            legacy_source_id INTEGER UNIQUE,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            available_litres INTEGER NOT NULL,
            max_supply_litres INTEGER NOT NULL,
            distance_km REAL NOT NULL DEFAULT 0.0,
            quality_verified INTEGER NOT NULL DEFAULT 0,
            notes TEXT DEFAULT '',
            is_demo INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS allocation_proposals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            proposal_code TEXT UNIQUE NOT NULL,
            area TEXT NOT NULL,
            area_norm TEXT NOT NULL,
            requested_litres INTEGER NOT NULL,
            suggested_litres INTEGER NOT NULL,
            shortfall_litres INTEGER NOT NULL,
            plan_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending Approval'
                CHECK(status IN ('Pending Approval', 'Approved', 'Rejected')),
            created_by_user_id INTEGER,
            created_by_name TEXT DEFAULT '',
            officer_note TEXT DEFAULT '',
            reviewed_by_user_id INTEGER,
            reviewed_by_name TEXT DEFAULT '',
            admin_remark TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            reviewed_at TEXT,
            FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
            FOREIGN KEY (reviewed_by_user_id) REFERENCES users(id) ON DELETE SET NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipient_role TEXT,
            recipient_user_id INTEGER,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (recipient_user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_user_id INTEGER,
            actor_name TEXT DEFAULT 'System',
            actor_role TEXT DEFAULT 'system',
            action TEXT NOT NULL,
            entity_type TEXT DEFAULT '',
            entity_id TEXT DEFAULT '',
            details TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE SET NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS contact_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            organization TEXT DEFAULT '',
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS complaint_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            officer_id INTEGER NOT NULL,
            assigned_by_id INTEGER,
            note TEXT DEFAULT '',
            assigned_at TEXT NOT NULL,
            FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
            FOREIGN KEY (officer_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (assigned_by_id) REFERENCES users(id) ON DELETE SET NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS resolution_verifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            decision TEXT NOT NULL CHECK(decision IN ('Verified', 'Rejected')),
            remark TEXT DEFAULT '',
            reviewed_by_id INTEGER,
            reviewed_by_name TEXT DEFAULT '',
            reviewed_at TEXT NOT NULL,
            FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
            FOREIGN KEY (reviewed_by_id) REFERENCES users(id) ON DELETE SET NULL
        )
        """
    )

    # Safe idempotent column additions on existing `complaints` table (preserves all rows)
    existing_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(complaints)").fetchall()
    }
    alter_stmts = [
        ("assigned_officer_id", "ALTER TABLE complaints ADD COLUMN assigned_officer_id INTEGER"),
        ("verified_by_id", "ALTER TABLE complaints ADD COLUMN verified_by_id INTEGER"),
        ("verified_at", "ALTER TABLE complaints ADD COLUMN verified_at TEXT"),
        ("verification_remark", "ALTER TABLE complaints ADD COLUMN verification_remark TEXT DEFAULT ''"),
    ]
    for col_name, stmt in alter_stmts:
        if col_name not in existing_cols:
            conn.execute(stmt)

    # Safe idempotent column addition on existing `users` table (preserves all accounts)
    existing_user_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(users)").fetchall()
    }
    if "must_change_password" not in existing_user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0")


def _migrate_legacy_data(conn: sqlite3.Connection) -> None:
    """Safely migrate rows from legacy `reports` and `sources` tables without deleting them."""
    # Seed default demo sources ONLY when both legacy sources and new water_sources are empty
    legacy_source_count = conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    new_source_count = conn.execute("SELECT COUNT(*) FROM water_sources").fetchone()[0]
    if legacy_source_count == 0 and new_source_count == 0:
        for src in DEFAULT_SOURCES:
            conn.execute(
                "INSERT INTO sources (data) VALUES (?)",
                (json.dumps(src),),
            )

    # Migrate legacy sources -> water_sources
    legacy_sources = conn.execute(
        "SELECT id, data FROM sources ORDER BY id"
    ).fetchall()
    ts = now_str()
    for row in legacy_sources:
        leg_id = row["id"]
        exists = conn.execute(
            "SELECT 1 FROM water_sources WHERE legacy_source_id = ?",
            (leg_id,),
        ).fetchone()
        if exists:
            continue
        try:
            data = json.loads(row["data"])
        except json.JSONDecodeError:
            continue
        name = normalize_text(data.get("Name", f"Source {leg_id}"))
        is_demo = 1 if "demo" in name.lower() else 1
        conn.execute(
            """
            INSERT INTO water_sources (
                legacy_source_id, name, location, available_litres,
                max_supply_litres, distance_km, quality_verified,
                notes, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                leg_id,
                name,
                normalize_text(data.get("Location", "Unknown")),
                max(0, safe_int(data.get("Available Litres", 0))),
                max(0, safe_int(data.get("Max Supply Litres", 0))),
                max(0.0, safe_float(data.get("Distance KM", 0.0))),
                1 if data.get("Quality Verified", False) else 0,
                "Migrated from existing JalNexus source record (demo data).",
                is_demo,
                ts,
                ts,
            ),
        )

    # Migrate legacy reports -> complaints (preserving original ticket IDs & timestamps)
    legacy_reports = conn.execute(
        "SELECT id, data FROM reports ORDER BY id"
    ).fetchall()
    for row in legacy_reports:
        leg_id = row["id"]
        exists = conn.execute(
            "SELECT 1 FROM complaints WHERE legacy_report_id = ?",
            (leg_id,),
        ).fetchone()
        if exists:
            continue
        try:
            data = json.loads(row["data"])
        except json.JSONDecodeError:
            continue

        ticket = format_ticket(leg_id)
        # Ensure ticket uniqueness if a user already created a complaint with this ticket_id
        ticket_taken = conn.execute(
            "SELECT 1 FROM complaints WHERE ticket_id = ?",
            (ticket,),
        ).fetchone()
        if ticket_taken:
            ticket = f"JN-LEG-{leg_id:03d}"

        issue = data.get("Issue", "Water Shortage")
        if issue not in ISSUE_OPTIONS:
            issue = normalize_text(issue) or "Water Shortage"
        urgency = infer_urgency(issue, data.get("Urgency"))
        status = data.get("Status", "Pending")
        if status not in ("Pending", "In Progress", "Resolved"):
            status = "Pending"
        req_litres = max(0, safe_int(data.get("Required Litres", 0)))
        created_at = normalize_text(data.get("Time")) or ts
        updated_at = normalize_text(data.get("Updated At")) or created_at
        area = normalize_text(data.get("Area", "Unknown"))
        priority, _ = compute_priority_score(
            issue, urgency, req_litres, created_at, status
        )
        is_demo = 1 if normalize_text(data.get("Name", "")).lower() in ("b", "test") else 0

        cur = conn.execute(
            """
            INSERT INTO complaints (
                ticket_id, legacy_report_id, citizen_user_id, citizen_name,
                mobile, area, area_norm, issue, urgency, required_litres,
                description, status, priority_score, created_at, updated_at, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket,
                leg_id,
                None,
                normalize_text(data.get("Name", "Citizen")),
                clean_mobile(data.get("Mobile", "0000000000")),
                area,
                normalize_area(area),
                issue,
                urgency,
                req_litres,
                str(data.get("Description", "")).strip(),
                status,
                priority,
                created_at,
                updated_at,
                is_demo,
            ),
        )
        comp_id = cur.lastrowid

        history = data.get("History")
        if isinstance(history, list) and history:
            for h in history:
                conn.execute(
                    """
                    INSERT INTO complaint_history (
                        complaint_id, status, remark, updated_by_name,
                        updated_by_role, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        comp_id,
                        h.get("Status", status),
                        str(h.get("Note", "Migrated record")).strip(),
                        "Legacy System",
                        "system",
                        h.get("Time", created_at),
                    ),
                )
        else:
            conn.execute(
                """
                INSERT INTO complaint_history (
                    complaint_id, status, remark, updated_by_name,
                    updated_by_role, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    comp_id,
                    status,
                    "Preserved from existing JalNexus database record.",
                    "Legacy System",
                    "system",
                    created_at,
                ),
            )


def init_db(db_path=None) -> None:
    with closing(get_connection(db_path)) as conn:
        with conn:
            _create_tables(conn)
            _migrate_legacy_data(conn)


# ------------------------------------------------------------------------------
# Activity & Notifications
# ------------------------------------------------------------------------------
def log_activity(
    actor: dict | None,
    action: str,
    entity_type: str = "",
    entity_id: str = "",
    details: str = "",
    db_path=None,
) -> None:
    actor_id = actor.get("id") if actor else None
    actor_name = actor.get("full_name", "System") if actor else "System"
    actor_role = actor.get("role", "system") if actor else "system"
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO activity_logs (
                    actor_user_id, actor_name, actor_role, action,
                    entity_type, entity_id, details, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    actor_id,
                    actor_name,
                    actor_role,
                    action,
                    entity_type,
                    str(entity_id),
                    details,
                    now_str(),
                ),
            )


def list_activity_logs(limit: int = 100, db_path=None) -> list[dict]:
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            "SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def create_notification(
    title: str,
    message: str,
    recipient_role: str | None = None,
    recipient_user_id: int | None = None,
    db_path=None,
) -> None:
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO notifications (
                    recipient_role, recipient_user_id, title, message, is_read, created_at
                ) VALUES (?, ?, ?, ?, 0, ?)
                """,
                (recipient_role, recipient_user_id, title, message, now_str()),
            )


def get_notifications_for_user(user: dict, limit: int = 20, db_path=None) -> list[dict]:
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT * FROM notifications
            WHERE recipient_user_id = ?
               OR (recipient_user_id IS NULL AND recipient_role = ?)
            ORDER BY id DESC
            LIMIT ?
            """,
            (user["id"], user["role"], limit),
        ).fetchall()
    return [dict(r) for r in rows]


def mark_notifications_read(user: dict, db_path=None) -> None:
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                UPDATE notifications
                SET is_read = 1
                WHERE recipient_user_id = ?
                   OR (recipient_user_id IS NULL AND recipient_role = ?)
                """,
                (user["id"], user["role"]),
            )


# ------------------------------------------------------------------------------
# Users & Profiles
# ------------------------------------------------------------------------------
def get_user_by_identifier(identifier: str, db_path=None) -> dict | None:
    ident = normalize_text(identifier)
    if not ident:
        return None
    mobile_guess = clean_mobile(ident)
    with closing(get_connection(db_path)) as conn:
        row = conn.execute(
            """
            SELECT * FROM users
            WHERE lower(email) = lower(?) OR mobile = ?
            LIMIT 1
            """,
            (ident, mobile_guess),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int, db_path=None) -> dict | None:
    with closing(get_connection(db_path)) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def list_users(db_path=None) -> list[dict]:
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT id, full_name, email, mobile, role, area, designation,
                   is_active, is_demo, must_change_password, created_at, updated_at
            FROM users ORDER BY role, id
            """
        ).fetchall()
    return [dict(r) for r in rows]


def create_user(
    full_name: str,
    mobile: str,
    email: str | None,
    password_hash: str,
    role: str = "citizen",
    area: str = "",
    designation: str = "",
    is_demo: int = 0,
    must_change_password: int = 0,
    db_path=None,
) -> int:
    ts = now_str()
    clean_email = normalize_text(email).lower() or None
    with closing(get_connection(db_path)) as conn:
        with conn:
            cur = conn.execute(
                """
                INSERT INTO users (
                    full_name, email, mobile, password_hash, role,
                    area, designation, is_active, is_demo, must_change_password,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
                """,
                (
                    normalize_text(full_name),
                    clean_email,
                    clean_mobile(mobile),
                    password_hash,
                    role,
                    normalize_area(area) if area else "",
                    normalize_text(designation),
                    int(bool(is_demo)),
                    int(bool(must_change_password)),
                    ts,
                    ts,
                ),
            )
            return cur.lastrowid


def update_user_profile(
    user_id: int,
    full_name: str,
    email: str | None,
    mobile: str,
    area: str,
    db_path=None,
) -> None:
    clean_email = normalize_text(email).lower() or None
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                UPDATE users
                SET full_name = ?, email = ?, mobile = ?, area = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    normalize_text(full_name),
                    clean_email,
                    clean_mobile(mobile),
                    normalize_area(area) if area else "",
                    now_str(),
                    user_id,
                ),
            )


def update_user_password(
    user_id: int,
    password_hash: str,
    must_change_password: int = 0,
    db_path=None,
) -> None:
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                UPDATE users
                SET password_hash = ?, must_change_password = ?, updated_at = ?
                WHERE id = ?
                """,
                (password_hash, int(bool(must_change_password)), now_str(), user_id),
            )


def set_user_active(user_id: int, is_active: bool, db_path=None) -> None:
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                "UPDATE users SET is_active = ?, updated_at = ? WHERE id = ?",
                (1 if is_active else 0, now_str(), user_id),
            )


# ------------------------------------------------------------------------------
# Complaints & History
# ------------------------------------------------------------------------------
def _generate_next_ticket(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT COALESCE(MAX(id), 0) FROM complaints").fetchone()
    next_num = int(row[0]) + 1
    while conn.execute(
        "SELECT 1 FROM complaints WHERE ticket_id = ?",
        (format_ticket(next_num),),
    ).fetchone():
        next_num += 1
    return format_ticket(next_num)


def _enrich_complaint_row(row) -> dict:
    item = dict(row)
    score, reasons = compute_priority_score(
        item["issue"],
        item["urgency"],
        item["required_litres"],
        item["created_at"],
        item["status"],
    )
    item["priority_score"] = score
    item["priority_reasons"] = reasons
    item["is_delayed"] = is_delayed(item)
    return item


_COMPLAINT_ENRICHED_SELECT = """
    SELECT
        c.*,
        cu.email AS citizen_email,
        ao.full_name AS assigned_officer_name,
        ao.email AS assigned_officer_email,
        vu.full_name AS verified_by_name,
        (
            SELECT ch.remark
            FROM complaint_history ch
            WHERE ch.complaint_id = c.id
            ORDER BY ch.id DESC
            LIMIT 1
        ) AS latest_remark,
        (
            SELECT ch.updated_by_name
            FROM complaint_history ch
            WHERE ch.complaint_id = c.id
            ORDER BY ch.id DESC
            LIMIT 1
        ) AS latest_remark_by
    FROM complaints c
    LEFT JOIN users cu ON cu.id = c.citizen_user_id
    LEFT JOIN users ao ON ao.id = c.assigned_officer_id
    LEFT JOIN users vu ON vu.id = c.verified_by_id
"""


def list_complaints(
    citizen_user_id: int | None = None,
    assigned_officer_id: int | None = None,
    db_path=None,
) -> list[dict]:
    with closing(get_connection(db_path)) as conn:
        if citizen_user_id is not None:
            rows = conn.execute(
                f"{_COMPLAINT_ENRICHED_SELECT} WHERE c.citizen_user_id = ? ORDER BY c.id DESC",
                (citizen_user_id,),
            ).fetchall()
        elif assigned_officer_id is not None:
            rows = conn.execute(
                f"{_COMPLAINT_ENRICHED_SELECT} WHERE c.assigned_officer_id = ? ORDER BY c.id DESC",
                (assigned_officer_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                f"{_COMPLAINT_ENRICHED_SELECT} ORDER BY c.id DESC"
            ).fetchall()
    return [_enrich_complaint_row(r) for r in rows]


def get_complaint_by_ticket(
    ticket_id: str,
    citizen_user_id: int | None = None,
    db_path=None,
) -> dict | None:
    clean_t = normalize_text(ticket_id).upper()
    if clean_t.isdigit():
        clean_t = format_ticket(int(clean_t))
    with closing(get_connection(db_path)) as conn:
        if citizen_user_id is not None:
            row = conn.execute(
                f"{_COMPLAINT_ENRICHED_SELECT} WHERE upper(c.ticket_id) = ? AND c.citizen_user_id = ?",
                (clean_t, citizen_user_id),
            ).fetchone()
        else:
            row = conn.execute(
                f"{_COMPLAINT_ENRICHED_SELECT} WHERE upper(c.ticket_id) = ?",
                (clean_t,),
            ).fetchone()
    if not row:
        return None
    return _enrich_complaint_row(row)


def get_complaint_history(complaint_id: int, db_path=None) -> list[dict]:
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT * FROM complaint_history
            WHERE complaint_id = ?
            ORDER BY id ASC
            """,
            (complaint_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def find_duplicate_complaints(
    mobile: str,
    area: str,
    issue: str,
    db_path=None,
) -> list[dict]:
    area_key = normalize_area(area).lower()
    mob = clean_mobile(mobile)
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT id, ticket_id, area_norm, issue, status, mobile, created_at
            FROM complaints
            WHERE status NOT IN ('Resolved', 'Verified')
              AND (
                (mobile = ? AND lower(area_norm) = ?)
                OR (lower(area_norm) = ? AND issue = ?)
              )
            ORDER BY id DESC
            LIMIT 5
            """,
            (mob, area_key, area_key, issue),
        ).fetchall()
    return [dict(r) for r in rows]


def create_complaint(
    citizen_user: dict,
    area: str,
    issue: str,
    urgency: str,
    required_litres: int,
    description: str,
    db_path=None,
) -> dict:
    ts = now_str()
    clean_area_raw = normalize_text(area)
    area_norm = normalize_area(clean_area_raw)
    req_litres = max(1, safe_int(required_litres))
    priority, _ = compute_priority_score(issue, urgency, req_litres, ts, "Pending")

    with closing(get_connection(db_path)) as conn:
        with conn:
            ticket_id = _generate_next_ticket(conn)
            cur = conn.execute(
                """
                INSERT INTO complaints (
                    ticket_id, citizen_user_id, citizen_name, mobile, area,
                    area_norm, issue, urgency, required_litres, description,
                    status, priority_score, created_at, updated_at, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?, 0)
                """,
                (
                    ticket_id,
                    citizen_user["id"],
                    citizen_user["full_name"],
                    citizen_user["mobile"],
                    clean_area_raw,
                    area_norm,
                    issue,
                    urgency,
                    req_litres,
                    description.strip(),
                    priority,
                    ts,
                    ts,
                ),
            )
            comp_id = cur.lastrowid
            conn.execute(
                """
                INSERT INTO complaint_history (
                    complaint_id, status, remark, updated_by_name,
                    updated_by_role, created_at
                ) VALUES (?, 'Pending', ?, ?, 'citizen', ?)
                """,
                (
                    comp_id,
                    "Complaint submitted via Citizen Dashboard.",
                    citizen_user["full_name"],
                    ts,
                ),
            )

    create_notification(
        f"New Complaint: {ticket_id}",
        f"{area_norm} — {issue} ({req_litres:,.0f} L, {urgency})",
        recipient_role="authority",
        db_path=db_path,
    )
    if urgency == "Critical":
        create_notification(
            f"Critical Shortage: {ticket_id}",
            f"{area_norm} reported critical demand ({req_litres:,.0f} L).",
            recipient_role="admin",
            db_path=db_path,
        )
    log_activity(
        citizen_user,
        "SUBMIT_COMPLAINT",
        "complaint",
        ticket_id,
        f"{area_norm} | {issue} | {req_litres:,.0f} L",
        db_path=db_path,
    )
    return {"id": comp_id, "ticket_id": ticket_id}


def update_complaint_status(
    complaint_id: int,
    new_status: str,
    remark: str,
    actor: dict,
    db_path=None,
) -> bool:
    # Only Higher Authority can move a complaint to 'Verified' (via verification workflow)
    if new_status == "Verified" and actor.get("role") != "admin":
        raise PermissionError("Only Higher Authority can mark a complaint as Verified.")
    if new_status not in ("Pending", "In Progress", "Resolved", "Verified"):
        raise ValueError(f"Unsupported complaint status: {new_status}")

    ts = now_str()
    clean_remark = normalize_text(remark) or f"Status updated to {new_status}."
    with closing(get_connection(db_path)) as conn:
        with conn:
            row = conn.execute(
                "SELECT * FROM complaints WHERE id = ?",
                (complaint_id,),
            ).fetchone()
            if not row:
                return False
            comp = dict(row)
            # Clear prior verification if officer re-opens or re-submits resolution
            verified_by = comp.get("verified_by_id") if new_status == "Verified" else None
            verified_at = comp.get("verified_at") if new_status == "Verified" else None
            priority, _ = compute_priority_score(
                comp["issue"],
                comp["urgency"],
                comp["required_litres"],
                comp["created_at"],
                new_status,
            )
            conn.execute(
                """
                UPDATE complaints
                SET status = ?, priority_score = ?, updated_at = ?,
                    verified_by_id = ?, verified_at = ?
                WHERE id = ?
                """,
                (new_status, priority, ts, verified_by, verified_at, complaint_id),
            )
            conn.execute(
                """
                INSERT INTO complaint_history (
                    complaint_id, status, remark, updated_by_name,
                    updated_by_role, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    complaint_id,
                    new_status,
                    clean_remark,
                    actor["full_name"],
                    actor["role"],
                    ts,
                ),
            )

    if new_status == "Resolved":
        create_notification(
            f"Awaiting Verification: {comp['ticket_id']}",
            f"{actor['full_name']} marked {comp['area_norm']} ({comp['ticket_id']}) as Resolved. Please verify.",
            recipient_role="admin",
            db_path=db_path,
        )

    if comp.get("citizen_user_id"):
        create_notification(
            f"Ticket {comp['ticket_id']} Updated",
            f"Status: {new_status}. Remark: {clean_remark}",
            recipient_user_id=comp["citizen_user_id"],
            db_path=db_path,
        )
    log_activity(
        actor,
        "UPDATE_COMPLAINT_STATUS",
        "complaint",
        comp["ticket_id"],
        f"{comp['status']} -> {new_status} | {clean_remark}",
        db_path=db_path,
    )
    return True


# ------------------------------------------------------------------------------
# Water Sources
# ------------------------------------------------------------------------------
def list_water_sources(db_path=None) -> list[dict]:
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            "SELECT * FROM water_sources ORDER BY id ASC"
        ).fetchall()
    sources = []
    for r in rows:
        item = dict(r)
        item["quality_verified"] = bool(item["quality_verified"])
        item["usable_litres"] = min(
            max(0, safe_int(item["available_litres"])),
            max(0, safe_int(item["max_supply_litres"])),
        )
        sources.append(item)
    return sources


def create_water_source(
    name: str,
    location: str,
    available_litres: int,
    max_supply_litres: int,
    distance_km: float,
    quality_verified: bool,
    notes: str,
    actor: dict,
    is_demo: bool = True,
    db_path=None,
) -> int:
    ts = now_str()
    clean_name = normalize_text(name)
    clean_loc = normalize_text(location)
    with closing(get_connection(db_path)) as conn:
        with conn:
            cur = conn.execute(
                """
                INSERT INTO water_sources (
                    name, location, available_litres, max_supply_litres,
                    distance_km, quality_verified, notes, is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_name,
                    clean_loc,
                    max(0, safe_int(available_litres)),
                    max(0, safe_int(max_supply_litres)),
                    max(0.0, safe_float(distance_km)),
                    1 if quality_verified else 0,
                    notes.strip(),
                    1 if is_demo else 0,
                    ts,
                    ts,
                ),
            )
            src_id = cur.lastrowid
    log_activity(
        actor,
        "CREATE_SOURCE",
        "water_source",
        f"WS-{src_id:03d}",
        f"{clean_name} ({clean_loc}) | {available_litres:,.0f} L",
        db_path=db_path,
    )
    return src_id


def update_water_source(
    source_id: int,
    name: str,
    location: str,
    available_litres: int,
    max_supply_litres: int,
    distance_km: float,
    quality_verified: bool,
    notes: str,
    actor: dict,
    db_path=None,
) -> bool:
    clean_name = normalize_text(name)
    clean_loc = normalize_text(location)
    with closing(get_connection(db_path)) as conn:
        with conn:
            existing = conn.execute(
                "SELECT id FROM water_sources WHERE id = ?",
                (source_id,),
            ).fetchone()
            if not existing:
                return False
            conn.execute(
                """
                UPDATE water_sources
                SET name = ?, location = ?, available_litres = ?,
                    max_supply_litres = ?, distance_km = ?,
                    quality_verified = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    clean_name,
                    clean_loc,
                    max(0, safe_int(available_litres)),
                    max(0, safe_int(max_supply_litres)),
                    max(0.0, safe_float(distance_km)),
                    1 if quality_verified else 0,
                    notes.strip(),
                    now_str(),
                    source_id,
                ),
            )
    log_activity(
        actor,
        "UPDATE_SOURCE",
        "water_source",
        f"WS-{source_id:03d}",
        f"{clean_name} | Avail={available_litres:,.0f} L | Verified={quality_verified}",
        db_path=db_path,
    )
    return True


def delete_water_source(source_id: int, actor: dict, db_path=None) -> bool:
    with closing(get_connection(db_path)) as conn:
        with conn:
            row = conn.execute(
                "SELECT name FROM water_sources WHERE id = ?",
                (source_id,),
            ).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM water_sources WHERE id = ?", (source_id,))
    log_activity(
        actor,
        "DELETE_SOURCE",
        "water_source",
        f"WS-{source_id:03d}",
        f"Deleted source: {row['name']}",
        db_path=db_path,
    )
    return True


# ------------------------------------------------------------------------------
# Allocation Proposals & Higher Authority Approvals
# ------------------------------------------------------------------------------
def create_allocation_proposal(
    area: str,
    requested_litres: int,
    suggested_litres: int,
    shortfall_litres: int,
    recommendations: list[dict],
    officer_note: str,
    actor: dict,
    db_path=None,
) -> dict:
    ts = now_str()
    clean_area_raw = normalize_text(area)
    area_norm = normalize_area(clean_area_raw)
    with closing(get_connection(db_path)) as conn:
        with conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(id), 0) FROM allocation_proposals"
            ).fetchone()
            code = format_proposal_code(int(row[0]) + 1)
            cur = conn.execute(
                """
                INSERT INTO allocation_proposals (
                    proposal_code, area, area_norm, requested_litres,
                    suggested_litres, shortfall_litres, plan_json,
                    status, created_by_user_id, created_by_name,
                    officer_note, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending Approval', ?, ?, ?, ?)
                """,
                (
                    code,
                    clean_area_raw,
                    area_norm,
                    max(0, safe_int(requested_litres)),
                    max(0, safe_int(suggested_litres)),
                    max(0, safe_int(shortfall_litres)),
                    json.dumps(recommendations),
                    actor["id"],
                    actor["full_name"],
                    officer_note.strip(),
                    ts,
                ),
            )
            prop_id = cur.lastrowid

    create_notification(
        f"Proposal Pending: {code}",
        f"{area_norm} — {suggested_litres:,.0f} L suggested of {requested_litres:,.0f} L requested.",
        recipient_role="admin",
        db_path=db_path,
    )
    log_activity(
        actor,
        "CREATE_PROPOSAL",
        "allocation_proposal",
        code,
        f"{area_norm} | Req={requested_litres:,.0f} L | Sug={suggested_litres:,.0f} L",
        db_path=db_path,
    )
    return {"id": prop_id, "proposal_code": code}


def list_allocation_proposals(db_path=None) -> list[dict]:
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            "SELECT * FROM allocation_proposals ORDER BY id DESC"
        ).fetchall()
    items = []
    for r in rows:
        item = dict(r)
        try:
            item["plan"] = json.loads(item["plan_json"])
        except json.JSONDecodeError:
            item["plan"] = []
        items.append(item)
    return items


def review_allocation_proposal(
    proposal_id: int,
    decision: str,
    admin_remark: str,
    actor: dict,
    db_path=None,
) -> bool:
    if decision not in ("Approved", "Rejected"):
        raise ValueError("Decision must be 'Approved' or 'Rejected'.")
    ts = now_str()
    clean_remark = normalize_text(admin_remark) or f"Proposal {decision.lower()}."
    with closing(get_connection(db_path)) as conn:
        with conn:
            row = conn.execute(
                "SELECT * FROM allocation_proposals WHERE id = ?",
                (proposal_id,),
            ).fetchone()
            if not row:
                return False
            prop = dict(row)
            conn.execute(
                """
                UPDATE allocation_proposals
                SET status = ?, reviewed_by_user_id = ?, reviewed_by_name = ?,
                    admin_remark = ?, reviewed_at = ?
                WHERE id = ?
                """,
                (decision, actor["id"], actor["full_name"], clean_remark, ts, proposal_id),
            )

    if prop.get("created_by_user_id"):
        create_notification(
            f"Proposal {prop['proposal_code']} {decision}",
            f"{prop['area_norm']}: {clean_remark}",
            recipient_user_id=prop["created_by_user_id"],
            db_path=db_path,
        )
    log_activity(
        actor,
        f"PROPOSAL_{decision.upper()}",
        "allocation_proposal",
        prop["proposal_code"],
        f"{prop['area_norm']} | {clean_remark}",
        db_path=db_path,
    )
    return True


# ------------------------------------------------------------------------------
# Contact Inquiries
# ------------------------------------------------------------------------------
def save_contact_message(
    name: str,
    email: str,
    organization: str,
    message: str,
    db_path=None,
) -> int:
    with closing(get_connection(db_path)) as conn:
        with conn:
            cur = conn.execute(
                """
                INSERT INTO contact_messages (name, email, organization, message, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    normalize_text(name),
                    normalize_text(email).lower(),
                    normalize_text(organization),
                    message.strip(),
                    now_str(),
                ),
            )
            return cur.lastrowid


# ------------------------------------------------------------------------------
# Public / Aggregate Statistics (Real DB Data Only)
# ------------------------------------------------------------------------------
def get_public_stats(db_path=None) -> dict:
    with closing(get_connection(db_path)) as conn:
        total_sources = conn.execute("SELECT COUNT(*) FROM water_sources").fetchone()[0]
        verified_sources = conn.execute(
            "SELECT COUNT(*) FROM water_sources WHERE quality_verified = 1"
        ).fetchone()[0]
        total_complaints = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
        resolved_complaints = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE status IN ('Resolved', 'Verified')"
        ).fetchone()[0]
        rows = conn.execute(
            """
            SELECT available_litres, max_supply_litres
            FROM water_sources WHERE quality_verified = 1
            """
        ).fetchall()
        usable_verified = sum(
            min(max(0, r["available_litres"]), max(0, r["max_supply_litres"]))
            for r in rows
        )
    return {
        "total_sources": total_sources,
        "verified_sources": verified_sources,
        "total_complaints": total_complaints,
        "resolved_complaints": resolved_complaints,
        "usable_verified_litres": usable_verified,
    }


# ------------------------------------------------------------------------------
# Higher Authority: Assignments, Resolution Verification & Live Admin KPIs
# ------------------------------------------------------------------------------
def assign_complaint_officer(
    complaint_id: int,
    officer_id: int,
    note: str,
    actor: dict,
    db_path=None,
) -> bool:
    if actor.get("role") != "admin":
        raise PermissionError("Only Higher Authority can assign complaints to officers.")
    ts = now_str()
    clean_note = normalize_text(note) or "Assigned for field action."
    with closing(get_connection(db_path)) as conn:
        with conn:
            comp = conn.execute(
                "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
            ).fetchone()
            officer = conn.execute(
                "SELECT * FROM users WHERE id = ? AND role = 'authority' AND is_active = 1",
                (officer_id,),
            ).fetchone()
            if not comp or not officer:
                return False
            conn.execute(
                "UPDATE complaints SET assigned_officer_id = ?, updated_at = ? WHERE id = ?",
                (officer_id, ts, complaint_id),
            )
            conn.execute(
                """
                INSERT INTO complaint_assignments (
                    complaint_id, officer_id, assigned_by_id, note, assigned_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (complaint_id, officer_id, actor["id"], clean_note, ts),
            )
            conn.execute(
                """
                INSERT INTO complaint_history (
                    complaint_id, status, remark, updated_by_name,
                    updated_by_role, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    complaint_id,
                    comp["status"],
                    f"Assigned to officer {officer['full_name']}. Note: {clean_note}",
                    actor["full_name"],
                    actor["role"],
                    ts,
                ),
            )

    create_notification(
        f"Assigned Complaint: {comp['ticket_id']}",
        f"{comp['area_norm']} — {comp['issue']} ({comp['required_litres']:,} L). {clean_note}",
        recipient_user_id=officer_id,
        db_path=db_path,
    )
    log_activity(
        actor,
        "ASSIGN_COMPLAINT",
        "complaint",
        comp["ticket_id"],
        f"Assigned to {officer['full_name']} | {clean_note}",
        db_path=db_path,
    )
    return True


def verify_complaint_resolution(
    complaint_id: int,
    decision: str,
    remark: str,
    actor: dict,
    db_path=None,
) -> tuple[bool, str]:
    """
    Higher Authority verification step:
      - 'Verified' -> complaint becomes Verified (only from 'Resolved').
      - 'Rejected' -> complaint returns to 'In Progress' for further officer action.
    """
    if actor.get("role") != "admin":
        raise PermissionError("Only Higher Authority can verify or reject complaint resolutions.")
    if decision not in ("Verified", "Rejected"):
        return False, "Decision must be 'Verified' or 'Rejected'."

    ts = now_str()
    clean_remark = normalize_text(remark) or (
        "Resolution verified by Higher Authority."
        if decision == "Verified"
        else "Resolution rejected; returned to In Progress for further action."
    )

    with closing(get_connection(db_path)) as conn:
        with conn:
            row = conn.execute(
                "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
            ).fetchone()
            if not row:
                return False, "Complaint not found."
            comp = dict(row)
            if comp["status"] != "Resolved":
                return False, f"Only 'Resolved' complaints can be verified or rejected (current: {comp['status']})."

            new_status = "Verified" if decision == "Verified" else "In Progress"
            verified_by = actor["id"] if decision == "Verified" else None
            verified_at = ts if decision == "Verified" else None
            priority, _ = compute_priority_score(
                comp["issue"],
                comp["urgency"],
                comp["required_litres"],
                comp["created_at"],
                new_status,
            )

            conn.execute(
                """
                UPDATE complaints
                SET status = ?, priority_score = ?, updated_at = ?,
                    verified_by_id = ?, verified_at = ?, verification_remark = ?
                WHERE id = ?
                """,
                (new_status, priority, ts, verified_by, verified_at, clean_remark, complaint_id),
            )
            conn.execute(
                """
                INSERT INTO resolution_verifications (
                    complaint_id, decision, remark, reviewed_by_id,
                    reviewed_by_name, reviewed_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (complaint_id, decision, clean_remark, actor["id"], actor["full_name"], ts),
            )
            conn.execute(
                """
                INSERT INTO complaint_history (
                    complaint_id, status, remark, updated_by_name,
                    updated_by_role, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    complaint_id,
                    new_status,
                    f"Higher Authority {decision}: {clean_remark}",
                    actor["full_name"],
                    actor["role"],
                    ts,
                ),
            )

    if comp.get("citizen_user_id"):
        create_notification(
            f"Ticket {comp['ticket_id']} {decision}",
            f"Status is now {new_status}. Remark: {clean_remark}",
            recipient_user_id=comp["citizen_user_id"],
            db_path=db_path,
        )
    if comp.get("assigned_officer_id"):
        create_notification(
            f"Resolution {decision}: {comp['ticket_id']}",
            f"{actor['full_name']} marked {decision.lower()}. Remark: {clean_remark}",
            recipient_user_id=comp["assigned_officer_id"],
            db_path=db_path,
        )
    log_activity(
        actor,
        f"RESOLUTION_{decision.upper()}",
        "complaint",
        comp["ticket_id"],
        f"Resolved -> {new_status} | {clean_remark}",
        db_path=db_path,
    )
    return True, f"Complaint {comp['ticket_id']} updated to **{new_status}**."


def get_resolution_verifications(complaint_id: int | None = None, db_path=None) -> list[dict]:
    with closing(get_connection(db_path)) as conn:
        if complaint_id is not None:
            rows = conn.execute(
                """
                SELECT rv.*, c.ticket_id, c.area_norm
                FROM resolution_verifications rv
                JOIN complaints c ON c.id = rv.complaint_id
                WHERE rv.complaint_id = ?
                ORDER BY rv.id DESC
                """,
                (complaint_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT rv.*, c.ticket_id, c.area_norm
                FROM resolution_verifications rv
                JOIN complaints c ON c.id = rv.complaint_id
                ORDER BY rv.id DESC
                """
            ).fetchall()
    return [dict(r) for r in rows]


def get_officer_monitoring_stats(db_path=None) -> list[dict]:
    with closing(get_connection(db_path)) as conn:
        officers = conn.execute(
            """
            SELECT id, full_name, email, mobile, area, designation, is_active, is_demo
            FROM users
            WHERE role = 'authority'
            ORDER BY id
            """
        ).fetchall()
        stats = []
        for o in officers:
            oid = o["id"]
            counts = conn.execute(
                """
                SELECT
                    COUNT(*) AS assigned,
                    SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
                    SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
                    SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved,
                    SUM(CASE WHEN status = 'Verified' THEN 1 ELSE 0 END) AS verified
                FROM complaints
                WHERE assigned_officer_id = ?
                """,
                (oid,),
            ).fetchone()
            last_act = conn.execute(
                """
                SELECT action, created_at
                FROM activity_logs
                WHERE actor_user_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (oid,),
            ).fetchone()
            stats.append(
                {
                    "id": oid,
                    "Officer Name": o["full_name"],
                    "Email": o["email"] or "—",
                    "Status": "Active" if o["is_active"] else "Disabled",
                    "Assigned": counts["assigned"] or 0,
                    "Pending": counts["pending"] or 0,
                    "In Progress": counts["in_progress"] or 0,
                    "Resolved": counts["resolved"] or 0,
                    "Verified": counts["verified"] or 0,
                    "Last Activity": (
                        f"{last_act['action']} ({last_act['created_at']})"
                        if last_act
                        else "No recorded activity"
                    ),
                }
            )
    return stats


def get_admin_live_kpis(db_path=None) -> dict:
    with closing(get_connection(db_path)) as conn:
        c_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
                SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved,
                SUM(CASE WHEN status = 'Verified' THEN 1 ELSE 0 END) AS verified,
                COALESCE(SUM(required_litres), 0) AS total_required_litres,
                COALESCE(SUM(CASE WHEN status NOT IN ('Resolved', 'Verified') THEN required_litres ELSE 0 END), 0) AS open_required_litres
            FROM complaints
            """
        ).fetchone()
        citizens = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'citizen'"
        ).fetchone()[0]
        officers = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'authority'"
        ).fetchone()[0]
        s_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_sources,
                SUM(CASE WHEN quality_verified = 1 THEN 1 ELSE 0 END) AS verified_sources,
                COALESCE(SUM(available_litres), 0) AS total_available_litres
            FROM water_sources
            """
        ).fetchone()
        pending_props = conn.execute(
            "SELECT COUNT(*) FROM allocation_proposals WHERE status = 'Pending Approval'"
        ).fetchone()[0]
    return {
        "total_complaints": c_row["total"] or 0,
        "pending_complaints": c_row["pending"] or 0,
        "in_progress_complaints": c_row["in_progress"] or 0,
        "resolved_complaints": c_row["resolved"] or 0,
        "verified_complaints": c_row["verified"] or 0,
        "total_citizens": citizens,
        "total_officers": officers,
        "total_sources": s_row["total_sources"] or 0,
        "verified_sources": s_row["verified_sources"] or 0,
        "total_required_litres": c_row["total_required_litres"] or 0,
        "open_required_litres": c_row["open_required_litres"] or 0,
        "total_available_litres": s_row["total_available_litres"] or 0,
        "pending_proposals": pending_props,
    }
