"""Role-based authentication, PBKDF2 password hashing, HMAC-SHA256 tokens, and jurisdiction checks."""

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import secrets
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, Request

from database import get_connection, get_db_backend

_RUNTIME_FALLBACK_SECRET = secrets.token_hex(32)
TOKEN_TTL_HOURS = int(os.getenv("AUTH_TOKEN_TTL_HOURS", "8"))


def _get_secret_key() -> bytes:
    secret = os.getenv("AUTH_SECRET_KEY") or _RUNTIME_FALLBACK_SECRET
    return secret.encode("utf-8")


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt_bytes = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 200_000)
    return f"pbkdf2_sha256$200000${salt_bytes.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        scheme, iter_str, salt_hex, hash_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt_bytes = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, iterations)
        return hmac.compare_digest(candidate, expected)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def create_access_token(payload: Dict[str, Any]) -> str:
    """Create a signed HMAC-SHA256 token containing claims and expiration."""
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header}.{body}".encode("ascii")
    sig = hmac.new(_get_secret_key(), signing_input, hashlib.sha256).digest()
    return f"{header}.{body}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Dict[str, Any]:
    """Verify token signature and expiration; raise HTTPException 401 on failure."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed token")
        header_b64, body_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{body_b64}".encode("ascii")
        expected_sig = hmac.new(_get_secret_key(), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise ValueError("Invalid signature")
        claims = json.loads(_b64url_decode(body_b64).decode("utf-8"))
        exp = int(claims.get("exp", 0))
        now_ts = int(datetime.now(timezone.utc).timestamp())
        if exp <= now_ts:
            raise ValueError("Token expired")
        return claims
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Authentication invalid or expired: {exc}")


def ensure_auth_tables(conn: Any) -> None:
    """Create officer_accounts and officer_sessions tables if missing and seed initial officers."""
    cur: Any = conn.cursor(dictionary=True)
    try:
        if get_db_backend() == "sqlite":
            cur.execute("""
                CREATE TABLE IF NOT EXISTS officer_accounts (
                    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    officer_name TEXT NOT NULL,
                    username TEXT NOT NULL UNIQUE,
                    email TEXT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL,
                    assigned_village_id INTEGER NULL,
                    assigned_mandal_id INTEGER NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS officer_sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
        else:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS officer_accounts (
                    user_id INT NOT NULL AUTO_INCREMENT,
                    officer_name VARCHAR(150) NOT NULL,
                    username VARCHAR(80) NOT NULL,
                    email VARCHAR(150) NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    role VARCHAR(30) NOT NULL,
                    assigned_village_id INT NULL,
                    assigned_mandal_id INT NULL,
                    is_active TINYINT(1) NOT NULL DEFAULT 1,
                    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id),
                    UNIQUE KEY uq_officer_username (username)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS officer_sessions (
                    session_id VARCHAR(64) NOT NULL,
                    user_id INT NOT NULL,
                    expires_at TIMESTAMP NOT NULL,
                    revoked TINYINT(1) NOT NULL DEFAULT 0,
                    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (session_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)
        conn.commit()

        cur.execute("SELECT username FROM officer_accounts")
        existing_usernames = {r["username"] for r in cur.fetchall()}

        seed_accounts = [
            # All-access District / State Supervisor (can view all villages/mandals or filter specific)
            ("District Supervisor", "admin_all", "admin@gramdrishti.gov.in", "Admin@123", "admin", None, None, 1),
            # All 10 Village Officers (each assigned to their specific village)
            ("Raghavendra Rao", "vo_aloor", "vo.aloor@gramdrishti.gov.in", "Village@123", "village_officer", 1, 1, 1),
            ("Padmavathi S", "vo_shabad", "vo.shabad@gramdrishti.gov.in", "Village@123", "village_officer", 2, 1, 1),
            ("Venkateshwarlu G", "vo_burgula", "vo.burgula@gramdrishti.gov.in", "Village@123", "village_officer", 3, 2, 1),
            ("Sujatha M", "vo_farooqnagar", "vo.farooqnagar@gramdrishti.gov.in", "Village@123", "village_officer", 4, 2, 1),
            ("Mahesh Kumar", "vo_polepally", "vo.polepally@gramdrishti.gov.in", "Village@123", "village_officer", 5, 3, 1),
            ("Kavitha R", "vo_gangapur", "vo.gangapur@gramdrishti.gov.in", "Village@123", "village_officer", 6, 3, 1),
            ("Suresh Babu", "vo_angalakuduru", "vo.angalakuduru@gramdrishti.gov.in", "Village@123", "village_officer", 7, 4, 1),
            ("Lakshmi P", "vo_pedaravuru", "vo.pedaravuru@gramdrishti.gov.in", "Village@123", "village_officer", 8, 4, 1),
            ("Ramesh Chandra", "vo_nidamarru", "vo.nidamarru@gramdrishti.gov.in", "Village@123", "village_officer", 9, 5, 1),
            ("Narasimha K", "vo_kambadur", "vo.kambadur@gramdrishti.gov.in", "Village@123", "village_officer", 10, 6, 1),
            ("Inactive Officer", "vo_inactive", "vo.inactive@gramdrishti.gov.in", "Village@123", "village_officer", 1, 1, 0),
            # All 6 Mandal Officers (each assigned to their specific mandal)
            ("Srinivasulu M", "mo_chevella", "mo.chevella@gramdrishti.gov.in", "Mandal@123", "mandal_officer", None, 1, 1),
            ("Rajeshwari K", "mo_shadnagar", "mo.shadnagar@gramdrishti.gov.in", "Mandal@123", "mandal_officer", None, 2, 1),
            ("Prabhakar Rao", "mo_jadcherla", "mo.jadcherla@gramdrishti.gov.in", "Mandal@123", "mandal_officer", None, 3, 1),
            ("Anitha Devi", "mo_tenali", "mo.tenali@gramdrishti.gov.in", "Mandal@123", "mandal_officer", None, 4, 1),
            ("Kiran Kumar", "mo_mangalagiri", "mo.mangalagiri@gramdrishti.gov.in", "Mandal@123", "mandal_officer", None, 5, 1),
            ("Prakash Reddy", "mo_kalyandurg", "mo.kalyandurg@gramdrishti.gov.in", "Mandal@123", "mandal_officer", None, 6, 1),
        ]
        inserted_any = False
        for name, uname, email, raw_pw, role, vid, mid, active in seed_accounts:
            if uname not in existing_usernames:
                cur.execute(
                    """
                    INSERT INTO officer_accounts (
                        officer_name, username, email, password_hash, role,
                        assigned_village_id, assigned_mandal_id, is_active
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (name, uname, email, hash_password(raw_pw), role, vid, mid, active),
                )
                inserted_any = True
        if inserted_any:
            conn.commit()
    finally:
        cur.close()


def authenticate_officer(username: str, password: str) -> Dict[str, Any]:
    """Validate credentials server-side, create session, and return officer profile + token."""
    clean_user = username.strip()
    if not clean_user or not password:
        raise HTTPException(status_code=422, detail="Username and password are required")

    conn = get_connection()
    try:
        ensure_auth_tables(conn)
        cur: Any = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                SELECT o.*, v.village_name, m.mandal_name, d.district_name
                FROM officer_accounts o
                LEFT JOIN villages v ON o.assigned_village_id = v.village_id
                LEFT JOIN mandals m ON o.assigned_mandal_id = m.mandal_id
                LEFT JOIN districts d ON m.district_id = d.district_id
                WHERE LOWER(o.username) = LOWER(%s) OR LOWER(COALESCE(o.email, '')) = LOWER(%s)
                """,
                (clean_user, clean_user),
            )
            officer = cur.fetchone()
            if not officer or not verify_password(password, officer["password_hash"]):
                raise HTTPException(status_code=401, detail="Invalid username or password")
            if not bool(officer["is_active"]):
                raise HTTPException(status_code=403, detail="Account is inactive. Contact your administrator.")

            session_id = secrets.token_hex(24)
            now_utc = datetime.now(timezone.utc)
            exp_utc = now_utc + timedelta(hours=TOKEN_TTL_HOURS)
            cur.execute(
                """
                INSERT INTO officer_sessions (session_id, user_id, expires_at, revoked)
                VALUES (%s, %s, %s, 0)
                """,
                (session_id, officer["user_id"], exp_utc.strftime("%Y-%m-%d %H:%M:%S")),
            )
            conn.commit()

            token = create_access_token({
                "jti": session_id,
                "user_id": officer["user_id"],
                "username": officer["username"],
                "role": officer["role"],
                "assigned_village_id": officer["assigned_village_id"],
                "assigned_mandal_id": officer["assigned_mandal_id"],
                "exp": int(exp_utc.timestamp()),
            })
            return {
                "status": "success",
                "access_token": token,
                "token_type": "bearer",
                "expires_at": exp_utc.isoformat(),
                "officer": _serialize_officer(officer),
            }
        finally:
            cur.close()
    finally:
        conn.close()


def _serialize_officer(officer: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "user_id": officer["user_id"],
        "officer_name": officer["officer_name"],
        "username": officer["username"],
        "email": officer.get("email"),
        "role": officer["role"],
        "assigned_village_id": officer["assigned_village_id"],
        "assigned_village_name": officer.get("village_name"),
        "assigned_mandal_id": officer["assigned_mandal_id"],
        "assigned_mandal_name": officer.get("mandal_name"),
        "district_name": officer.get("district_name"),
    }


def get_current_officer(request: Request) -> Dict[str, Any]:
    """FastAPI dependency validating Bearer token, session revocation, and active account status."""
    auth_header = request.headers.get("Authorization") or ""
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")

    claims = decode_access_token(token)
    session_id = claims.get("jti")
    user_id = claims.get("user_id")
    if not session_id or not user_id:
        raise HTTPException(status_code=401, detail="Invalid session token")

    conn = get_connection()
    try:
        ensure_auth_tables(conn)
        cur: Any = conn.cursor(dictionary=True)
        try:
            cur.execute(
                "SELECT session_id, revoked FROM officer_sessions WHERE session_id = %s AND user_id = %s",
                (session_id, user_id),
            )
            sess = cur.fetchone()
            if not sess or bool(sess["revoked"]):
                raise HTTPException(status_code=401, detail="Session expired or logged out")

            cur.execute(
                """
                SELECT o.*, v.village_name, m.mandal_name, d.district_name
                FROM officer_accounts o
                LEFT JOIN villages v ON o.assigned_village_id = v.village_id
                LEFT JOIN mandals m ON o.assigned_mandal_id = m.mandal_id
                LEFT JOIN districts d ON m.district_id = d.district_id
                WHERE o.user_id = %s
                """,
                (user_id,),
            )
            officer = cur.fetchone()
            if not officer or not bool(officer["is_active"]):
                raise HTTPException(status_code=403, detail="Account is inactive")

            result = _serialize_officer(officer)
            result["session_id"] = session_id
            return result
        finally:
            cur.close()
    finally:
        conn.close()


def revoke_session(session_id: str) -> None:
    """Invalidate a session server-side on logout."""
    conn = get_connection()
    try:
        ensure_auth_tables(conn)
        cur = conn.cursor()
        try:
            cur.execute("UPDATE officer_sessions SET revoked = 1 WHERE session_id = %s", (session_id,))
            conn.commit()
        finally:
            cur.close()
    finally:
        conn.close()


def assert_village_authorized(officer: Dict[str, Any], village_id: int) -> None:
    """Verify the authenticated officer has jurisdiction over the given village_id."""
    role = officer["role"]
    if role == "admin":
        return
    if role == "village_officer":
        if officer["assigned_village_id"] != village_id:
            raise HTTPException(status_code=403, detail="Access denied: village is outside your assignment")
        return
    if role == "mandal_officer":
        conn = get_connection()
        try:
            cur: Any = conn.cursor(dictionary=True)
            try:
                cur.execute("SELECT mandal_id FROM villages WHERE village_id = %s", (village_id,))
                row = cur.fetchone()
                if not row or row["mandal_id"] != officer["assigned_mandal_id"]:
                    raise HTTPException(status_code=403, detail="Access denied: village is outside your mandal")
            finally:
                cur.close()
        finally:
            conn.close()
        return
    raise HTTPException(status_code=403, detail="Unauthorized role")


def assert_farmer_authorized(officer: Dict[str, Any], farmer_id: int) -> None:
    """Verify the authenticated officer has jurisdiction over the given farmer_id."""
    conn = get_connection()
    try:
        cur: Any = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                SELECT f.farmer_id, f.village_id, v.mandal_id
                FROM farmers f
                JOIN villages v ON f.village_id = v.village_id
                WHERE f.farmer_id = %s
                """,
                (farmer_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Farmer not found")
            if officer["role"] == "village_officer" and row["village_id"] != officer["assigned_village_id"]:
                raise HTTPException(status_code=403, detail="Access denied: farmer belongs to another village")
            if officer["role"] == "mandal_officer" and row["mandal_id"] != officer["assigned_mandal_id"]:
                raise HTTPException(status_code=403, detail="Access denied: farmer belongs to another mandal")
        finally:
            cur.close()
    finally:
        conn.close()


def assert_field_authorized(officer: Dict[str, Any], field_id: int) -> None:
    """Verify the authenticated officer has jurisdiction over the given field_id."""
    conn = get_connection()
    try:
        cur: Any = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                SELECT fl.field_id, f.village_id, v.mandal_id
                FROM fields fl
                JOIN farmers f ON fl.farmer_id = f.farmer_id
                JOIN villages v ON f.village_id = v.village_id
                WHERE fl.field_id = %s
                """,
                (field_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Field not found")
            if officer["role"] == "village_officer" and row["village_id"] != officer["assigned_village_id"]:
                raise HTTPException(status_code=403, detail="Access denied: field belongs to another village")
            if officer["role"] == "mandal_officer" and row["mandal_id"] != officer["assigned_mandal_id"]:
                raise HTTPException(status_code=403, detail="Access denied: field belongs to another mandal")
        finally:
            cur.close()
    finally:
        conn.close()
