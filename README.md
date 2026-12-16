# 🤖 AI Coding Mentor

An interactive **AI Coding Mentor** built with Streamlit, SQLite and optional Qwen AI models.  
It provides programming lessons, quizzes, progress tracking, certificates, an online code editor, AI chat mentoring, screenshot/OCR assistance, resources and an admin dashboard.

## ✨ Main Features

- 🔐 Student signup/login and admin login
- 🎓 Learning path with units, lessons, examples and quizzes
- 💻 Multi-language Code Editor
  - Python
  - C
  - C++
  - Java
  - JavaScript
- 🤖 AI Mentor chat
- 📷 Screenshot/image code and error analysis using OCR + optional vision model
- ❓ Dynamic quizzes with score and XP
- 📊 Progress, quiz history and certificate features
- 👨‍💼 Admin dashboard
- 👥 User management
- 📢 Announcements
- 📚 Learning resources
- 💾 SQLite local database
- 📴 Demo/offline fallback mode
- 🌐 Optional Hugging Face / Ollama integration

## 🗂️ Project Structure

```text
Project_504_AIOT/
├── app.py                 # Main Streamlit application
├── database.py            # SQLite database and user/progress operations
├── model_client.py        # Ollama AI client
├── ocr_engine.py          # RapidOCR/Tesseract OCR engine
├── main.py                # Additional FastAPI/model-client prototype
├── test_admin_users.py    # Basic database tests
├── requirements.txt       # Python dependencies
├── .env                   # Local configuration/secrets (DO NOT COMMIT)
├── mentor.db              # Local SQLite database (runtime data)
├── aiot_users.json        # Local user/data file
├── PIC/                   # UI/project screenshots
├── Report/                # Project report
└── Structure/             # College/project document formats
```

> `app.py` is the primary Streamlit application entry point.

## 🚀 Installation

### 1. Install Python

Python **3.10+** is recommended.

Check your version:

```bash
python --version
```

### 2. Create a virtual environment

Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

## ▶️ Run the Application

```bash
streamlit run app.py
```

Then open the local Streamlit URL shown in the terminal, normally:

```text
http://localhost:8501
```

## 🔑 Demo/Admin Account

The current source contains a seeded demo admin account:

```text
Username: AIOT
Password: 123456
```

**Important:** Change/remove this credential before deploying publicly.

## ⚙️ Environment Configuration

Copy `.env.example` to `.env` and configure only what you need.

### Demo mode

```env
AI_MODE=demo
```

This is the safest mode for a simple local demonstration and does not require an external AI server.

### Ollama mode

Install and run Ollama separately, then configure:

```env
AI_MODE=local
OLLAMA_URL=http://localhost:11434
MODEL=qwen2.5-coder:7b
```

### Hugging Face mode

Configure:

```env
AI_MODE=api
HF_TOKEN=your_token_here
```

Never publish your real token.

## 🧠 AI Architecture

The project supports multiple AI execution approaches:

```text
                 ┌──────────────────────┐
                 │   Streamlit UI       │
                 └──────────┬───────────┘
                            │
              ┌─────────────┴─────────────┐
              │       AI Mentor            │
              └─────────────┬─────────────┘
                            │
             ┌──────────────┼──────────────┐
             ▼              ▼              ▼
          Demo Mode      Ollama        Hugging Face
             │              │              │
          Offline       Local LLM       Cloud API
             └──────────────┼──────────────┘
                            ▼
                     AI Response
```

OCR processing is handled separately by `ocr_engine.py`.

## 🗃️ Database

SQLite is used for local storage.

Main tables include:

- `users`
- `sessions`
- `quiz_results`
- `chat_messages`
- plus application-specific tables managed by `app.py`

The database file is:

```text
mentor.db
```

Do not commit real user data to Git.

## 🧪 Testing

The repository contains basic tests:

```bash
python -m pytest -q
```

The current test file focuses on basic user listing and duplicate-email behavior.

## 🔒 Security Notes

Before production deployment, the following should be improved:

1. Move the admin password out of source code.
2. Do not use a fixed/default admin password.
3. Use a password-hashing algorithm designed for passwords, such as Argon2id or bcrypt.
4. Add a `UNIQUE` constraint/index for user email addresses if duplicate emails are not intended.
5. Add session expiration/revocation.
6. Restrict CORS instead of allowing every origin in the FastAPI prototype.
7. Keep `.env`, database files and user data out of Git.
8. Validate and limit uploaded images/files.
9. Add authentication/authorization checks to every production API route.
10. Review code execution carefully before exposing the code editor publicly.

## 📝 Important Project Observation

This project currently contains more than one AI/backend approach:

- `app.py` is the main Streamlit application.
- `model_client.py` communicates with Ollama.
- `main.py` contains a FastAPI/model-client prototype.

For a clean final submission, decide whether the project is:
- **Streamlit-only**, or
- **Streamlit + FastAPI backend**.

If the FastAPI backend is not used, it should be clearly marked as prototype/unused or removed from the final deployment package.

## 📦 Recommended Final Submission

For a college/project Git repository, keep:

```text
app.py
database.py
model_client.py
ocr_engine.py
main.py                 # only if actually used
test_admin_users.py
requirements.txt
.env.example
README.md
LICENSE
.gitignore
SECURITY.md
CONTRIBUTING.md
```

Keep local/generated data outside the repository:

```text
.env
mentor.db
aiot_users.json
__pycache__/
.venv/
```

## 📜 License

This project is released under the MIT License. See `LICENSE`.

## 👨‍💻 Project

**Project:** AI Coding Mentor  
**Technology:** Python, Streamlit, SQLite, OCR, Qwen/Ollama/Hugging Face  
**Purpose:** Interactive programming learning and AI-assisted coding education.
