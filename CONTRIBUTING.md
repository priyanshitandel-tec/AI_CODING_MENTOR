# Contributing

Thank you for contributing to AI Coding Mentor.

## Development Setup

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
streamlit run app.py
```

## Before Submitting Changes

Run syntax checks:

```bash
python -m compileall app.py database.py model_client.py ocr_engine.py
```

Run tests:

```bash
python -m pytest -q
```

## Code Guidelines

- Keep functions focused and readable.
- Avoid hard-coded secrets.
- Use parameterized SQL queries.
- Add tests for important database behavior.
- Keep UI changes compatible with the existing Streamlit layout.
- Do not commit `.env`, databases or personal data.

## Commit Examples

```text
feat: add quiz progress tracking
fix: validate duplicate user email
docs: improve installation guide
security: remove hard-coded credentials
refactor: simplify AI client
```
