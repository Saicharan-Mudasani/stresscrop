# 07. Authentication & Role-Based Security Audit (`backened/auth_service.py`)

## 1. Authentication Implementation
Authentication is **genuinely enforced on the backend** (not frontend-only):
- **Password Hashing (`hash_password`, `verify_password`)**: Uses `hashlib.pbkdf2_hmac("sha256", ..., 200_000)` with a random 16-byte salt (`os.urandom(16)`), stored as `pbkdf2_sha256$200000$<salt_hex>$<hash_hex>`, and compared with constant-time `hmac.compare_digest()`.
- **Token Format (`create_access_token`, `decode_access_token`)**: Custom HMAC-SHA256 JWT (`header.body.signature`) containing `jti` (session ID), `user_id`, `username`, `role`, `assigned_village_id`, `assigned_mandal_id`, and `exp` (default `AUTH_TOKEN_TTL_HOURS = 8`).
- **Session Revocation (`officer_sessions`)**: Every login inserts a row into `officer_sessions (session_id, user_id, expires_at, revoked)`. Every protected request runs `get_current_officer()`, which checks the JWT signature, `exp` timestamp, `revoked == 0`, and `is_active == 1`.
- **Logout (`POST /api/auth/logout`)**: Calls `revoke_session(session_id)` to set `revoked = 1` server-side.

## 2. Roles & Backend Authorization Matrix
| Role | Jurisdiction Scope | Enforced By |
|---|---|---|
| `village_officer` | Single assigned `village_id` | `_scope_filters_for_officer()`, `assert_village_authorized()`, `assert_farmer_authorized()`, `assert_field_authorized()` |
| `mandal_officer` | Single assigned `mandal_id` (all villages inside it) | `_scope_filters_for_officer()`, `assert_village_authorized()`, `assert_farmer_authorized()`, `assert_field_authorized()` |
| `admin` (`admin_all`) | All mandals & all villages | Full access across officer endpoints |

All analytics, farmer, field, observation, decision, ingestion, model-registry, and export endpoints in `app.py` require `Depends(get_current_officer)`. Public endpoints are limited to `/`, `/health`, `/ui/*`, `/api/auth/login`, `/api/auth/demo-login`, and `/api/auth/forgot-password`.

## 3. Identified Security Weaknesses (Audit Findings)
1. **Hardcoded Seed Passwords in `auth_service.py`**: `ensure_auth_tables()` seeds default accounts (`admin_all`, `vo_*`, `mo_*`) with fixed passwords directly in source code. For production, demo passwords should come from environment variables rather than source code.
2. **Unrestricted `/api/auth/demo-login`**: Allows anyone to obtain an `admin` (`admin_all`) Bearer token via `POST /api/auth/demo-login` without entering credentials — convenient for hackathon demos, but must be disabled (`DEMO_LOGIN_ENABLED=false`) in real production.
3. **Ephemeral Fallback Signing Secret**: If `AUTH_SECRET_KEY` is not set in environment variables, `_RUNTIME_FALLBACK_SECRET = secrets.token_hex(32)` regenerates on every server restart, invalidating active JWTs across restarts.
4. **Permissive CORS (`allow_origins=["*"]`)**: Appropriate for hackathon demos, but should be restricted to the deployed origin in production.
5. **No Admin-Only Guard on `/api/model/retrain`, `/api/model/rollback`, `/api/ingest/csv`**: Currently any authenticated officer (`Depends(get_current_officer)`) can call these endpoints, not exclusively `admin`.
