# 16. Reusable Antigravity Master Prompt (For Any Future Hackathon)

Copy and customize the bracketed `[...]` section below for any new hackathon problem statement:

```markdown
# Build a Production-Quality Full-Stack Application for: [INSERT PROBLEM STATEMENT]

## Context & Objective
- **Project Name**: [PROJECT NAME]
- **Target Users & Roles**: [LIST ROLES & WHAT EACH ROLE CAN DO]
- **Core Problem**: [1-2 PARAGRAPHS DESCRIBING THE REAL-WORLD PROBLEM]
- **Key Features Required**: [BULLET LIST OF FEATURES]
- **AI/ML Requirement (if applicable)**: [DESCRIBE PREDICTIONS / RECOMMENDATIONS OR WRITE "Not required"]

## Engineering & Execution Rules (Follow Strictly)
1. **Audit & Plan First**: Before writing code, define the system architecture, database schema (ER relationships), API endpoint table, role-permission matrix, and frontend page map.
2. **Clean Layered Architecture**:
   - Separate routes/validation (`app.py` / controllers) from business logic (`*_service.py`), database access (`database.py`), authentication (`auth_service.py`), and ML (`ml_engine.py`).
   - Keep functions small, single-purpose, and well-documented.
3. **Real Persistent Database**:
   - Design normalized tables with proper primary/foreign keys and parameterized queries (never string-interpolated user input).
   - Support production DB connection via environment variables (`DATABASE_URL` or `DB_*`) with a safe local fallback for development.
   - Never hardcode database credentials or secrets; use `.env` (gitignored).
4. **Real Authentication & Backend RBAC (when roles/accounts are required)**:
   - Hash passwords with PBKDF2/bcrypt/argon2; never store plain-text passwords.
   - Use signed tokens/sessions with expiration and server-side logout revocation.
   - Enforce authentication and role/resource ownership checks on EVERY protected backend endpoint (never frontend-only checks).
   - Provide a separate optional demo login endpoint/button if requested, never exposing passwords in frontend code.
5. **Real AI/ML & Transparent Domain Logic (when AI/ML is required)**:
   - Train and benchmark multiple candidate algorithms using leak-free splits, save serialized pipelines, and expose real inference endpoints.
   - Combine ML outputs with transparent domain rules and explicitly disclose synthetic/provisional data assumptions.
6. **Professional UI/UX & Visualizations**:
   - Build a cohesive design system using CSS variables (brand palette, surface hierarchy, semantic status badges, light/dark mode, responsive desktop & mobile layouts).
   - Connect every button, form, filter, chart, modal, and export (PDF/CSV/Excel if applicable) to real backend APIs with loading states, empty states, and clear error messages.
7. **Testing & Verification**:
   - Write automated backend/API integration tests (`pytest` + `TestClient`) covering auth, RBAC (`401`/`403`), CRUD, validation (`422`), ML predictions, and exports.
   - Run syntax/type checks (`pyright`, `node --check`, `compileall`) and fix every error before finishing.
   - Never claim tests pass without actually running them and observing zero failures.
8. **Deployment Readiness**:
   - Pin compatibility-sensitive packages in `requirements.txt` / `package.json`.
   - Ensure `/health` checks DB + model readiness.
   - Document required environment variables, local run commands, and deployment steps in `README.md`.
```
