# Security Policy

## Scope

This document covers the AI Coding Mentor project and its local Streamlit/FastAPI components.

## Current Security Risks to Address

### 1. Default administrator credential

The application currently contains a demo administrator credential in source code.

Do not use the demo password in production.

### 2. Password hashing

The current database implementation uses SHA-256 directly for passwords.
SHA-256 is not a password-specific hashing algorithm.

For production, use a password-hashing library such as Argon2id or bcrypt with a unique salt per password.

### 3. Email uniqueness

The current `users` schema does not enforce unique email addresses.

If an email must identify exactly one account, add a unique database constraint/index and handle duplicate registration gracefully.

Example migration concept:

```sql
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email
ON users(email);
```

Only apply this after cleaning existing duplicate records.

### 4. CORS

The FastAPI prototype currently allows all origins:

```python
allow_origins=["*"]
```

For production, replace this with the exact frontend/domain origins.

### 5. Secrets

Never commit:

```text
.env
HF_TOKEN
API keys
database files
real user information
```

Use `.env.example` as the public template.

### 6. Code execution

The code editor can execute code through a remote Piston endpoint. Treat user code as untrusted input.

Use execution timeouts, resource limits and an isolated execution service. Never execute arbitrary submitted code directly on the host system.

### 7. File/image uploads

Uploaded images should be validated for:
- file type
- file size
- image dimensions
- decompression/resource abuse

## Reporting a Vulnerability

For a private project, report security issues directly to the project owner/maintainer rather than publicly publishing exploit details.

Do not include passwords, API tokens or personal data in a report.
