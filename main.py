
from __future__ import annotations
import ast
import json
import os
import re
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import database as db
import model_client as ai

# Application configuration
APP_TITLE = "AI Coding Mentor API"
APP_VERSION = "1.0.0"
app = FastAPI(
    title=APP_TITLE,
    version=APP_VERSION,
    description="AI Coding Mentor backend using FastAPI, SQLite, OCR and Qwen models.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Initialize database safely.
try:
    db.init_db()
except Exception as exc:
    print(f"[database] Initialization warning: {type(exc).__name__}: {exc}")

# Pydantic request models
class SignupRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=100)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=4, max_length=200)

class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=4, max_length=200)

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    history: List[Dict[str, Any]] = Field(default_factory=list)
    max_tokens: int = Field(default=700, ge=50, le=4000)

class CodeRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    language: str = Field(default="python", min_length=1, max_length=40)
    max_tokens: int = Field(default=900, ge=50, le=4000)

class DiagnosisRequest(BaseModel):
    code: str = Field(..., min_length=1)
    error_message: str = Field(default="")
    language: str = Field(default="python", min_length=1, max_length=40)
    max_tokens: int = Field(default=1000, ge=50, le=4000)

class OCRDiagnosisRequest(BaseModel):
    ocr_text: str = Field(..., min_length=1)
    error_message: str = Field(default="")
    language: str = Field(default="python", min_length=1, max_length=40)
    max_tokens: int = Field(default=1000, ge=50, le=4000)

# Utility functions
def clean_text(value: Any) -> str:
    """Convert a value into safe stripped text."""
    if value is None:
        return ""
    return str(value).strip()

def parse_json_response(text: str) -> Optional[Any]:
    """
    Parse JSON returned by the model.
    Supports:
    - Pure JSON
    - JSON inside markdown code fences
    - JSON surrounded by explanation text
    """
    if not text:
        return None
    text = text.strip()
    # Remove markdown code fences.
    text = re.sub(
        r"^```(?:json)?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\s*```$",
        "",
        text,
        flags=re.IGNORECASE,
    )
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    decoder = json.JSONDecoder()
    for index, character in enumerate(text):
        if character not in "{[":
            continue
        try:
            result, _ = decoder.raw_decode(text[index:])
            return result
        except json.JSONDecodeError:
            continue
    return None

def remove_code_fences(text: str) -> str:
    """Remove markdown code fences from model output."""
    if not text:
        return ""
    pattern = r"```[a-zA-Z0-9_+#.-]*\s*(.*?)```"
    match = re.search(
        pattern,
        text,
        flags=re.DOTALL,
    )
    if match:
        return match.group(1).strip()
    return text.strip().strip("`").strip()

def is_python(language: str, code: str = "") -> bool:
    """Detect whether the submitted code is Python."""
    language_text = clean_text(language).lower()
    code_text = clean_text(code)
    return (
        language_text in {
            "python",
            "py",
            "python3",
        }
        or "print(" in code_text
        or "def " in code_text
        or "import " in code_text
        or "elif " in code_text
    )

# Python syntax diagnosis
def validate_python_syntax(code: str) -> Dict[str, Any]:
    """Validate Python code using Python's AST parser."""
    try:
        ast.parse(code)
        return {
            "valid": True,
            "error": None,
            "line": None,
            "column": None,
            "source": None,
        }
    except SyntaxError as error:
        return {
            "valid": False,
            "error": error.msg,
            "line": error.lineno,
            "column": error.offset,
            "source": error.text or "",
        }

def explain_python_error(error_message: str) -> str:
    """Return a simple explanation for common Python syntax errors."""
    message = clean_text(error_message).lower()
    if "unterminated string literal" in message:
        return (
            "A string starts with a quotation mark but the matching "
            "closing quotation mark is missing."
        )
    if "eol while scanning string literal" in message:
        return (
            "The string was started but was not closed before the line ended."
        )
    if "expected ':'" in message:
        return (
            "A colon is missing after a statement such as if, for, "
            "while, def, class, try, or except."
        )
    if "unmatched" in message:
        return (
            "A bracket, parenthesis, or brace does not have a matching pair."
        )
    if "invalid syntax" in message:
        return (
            "Python could not understand the statement. Check the reported "
            "line and the line immediately before it."
        )
    if "unexpected indent" in message:
        return (
            "The line has unnecessary indentation or inconsistent spacing."
        )
    if "expected an indented block" in message:
        return (
            "Python expected an indented statement after a block-opening line."
        )
    return (
        "Python reported a syntax problem. Check the reported line, "
        "quotation marks, brackets, operators and indentation."
    )

def safely_repair_python_code(code: str, error_message: str) -> str:
    """
    Apply only a conservative repair for an obvious missing quote.
    The AI model is still used for complete diagnosis, but this function
    prevents the system from returning an unrelated example.
    """
    fixed_code = code
    message = clean_text(error_message).lower()
    if (
        "unterminated string literal" in message
        or "eol while scanning string literal" in message
    ):
        repaired_lines: List[str] = []
        for line in fixed_code.splitlines():
            double_quotes = line.count('"')
            single_quotes = line.count("'")
            if double_quotes % 2 == 1:
                line = line + '"'
            elif single_quotes % 2 == 1:
                line = line + "'"
            repaired_lines.append(line)
        fixed_code = "\n".join(repaired_lines)
    return fixed_code

# AI prompt builders
def build_chat_prompt(message: str) -> str:
    return f"""
You are an expert AI Coding Mentor.
Answer the user's question clearly and accurately.
Use simple explanations suitable for a BCA student.
When providing code, provide complete runnable code.
Do not invent details.
User question:
{message}
""".strip()

def build_code_prompt(prompt: str, language: str) -> str:
    return f"""
You are an expert programming assistant.
Generate correct, complete and runnable {language} code.
User requirement:
{prompt}
Rules:
- Return code for the requested language.
- Preserve the requested logic.
- Do not give unrelated examples.
- Explain the code briefly after the code.
""".strip()

def build_diagnosis_prompt(
    code: str,
    error_message: str,
    language: str,
) -> str:
    return f"""
You are an expert programming error-diagnosis assistant.
Analyze ONLY the actual code provided below.
Do not replace it with an unrelated example.
Do not invent a different program.
Language:
{language}
Actual code:
```{language}
{code}
```
Error message:
{error_message or "No error message was supplied."}
Return valid JSON only, using this exact structure:
{{
  "error": "The exact error found",
  "cause": "The exact reason for the error",
  "fixed_code": "The complete corrected version of the same code",
  "explanation": "A short explanation of the correction"
}}
Important rules:
- Use the actual submitted code.
- Preserve the original program logic.
- Do not generate unrelated sample code.
- If the code is incomplete, say so clearly.
- The fixed_code must contain the complete corrected code.
""".strip()

# AI model wrappers
def generate_ai_response(prompt: str, max_tokens: int = 700) -> str:
    """Call the model client safely."""
    try:
        result = ai.generate(
            prompt,
            max_tokens=max_tokens,
        )
        return clean_text(result)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"AI generation failed: {type(exc).__name__}: {exc}",
        )

# Health and information routes
@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "name": APP_TITLE,
        "version": APP_VERSION,
        "status": "running",
        "message": "AI Coding Mentor API is working.",
    }

@app.get("/health")
def health() -> Dict[str, Any]:
    try:
        engines = ai.MODE if hasattr(ai, "MODE") else "unknown"
    except Exception:
        engines = "unknown"
    return {
        "status": "healthy",
        "ai_mode": engines,
        "general_model": getattr(ai, "GENERAL_MODEL", "unknown"),
        "coder_model": getattr(ai, "CODER_MODEL", "unknown"),
    }

# Authentication routes
@app.post("/auth/signup")
def signup(request: SignupRequest) -> Dict[str, Any]:
    """
    Signup route.
    This route supports common database function names. If your database.py
    uses different function names, update only this route.
    """
    try:
        if hasattr(db, "create_user"):
            result = db.create_user(
                username=request.username,
                email=request.email,
                password=request.password,
            )
        elif hasattr(db, "signup_user"):
            result = db.signup_user(
                request.username,
                request.email,
                request.password,
            )
        else:
            raise HTTPException(
                status_code=501,
                detail=(
                    "Signup database function is missing. "
                    "Add create_user() or signup_user() in database.py."
                ),
            )
        return {
            "success": True,
            "message": "Signup successful.",
            "user": result,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Signup failed: {type(exc).__name__}: {exc}",
        )

@app.post("/auth/login")
def login(request: LoginRequest) -> Dict[str, Any]:
    """Login route."""
    try:
        if hasattr(db, "authenticate_user"):
            result = db.authenticate_user(
                email=request.email,
                password=request.password,
            )
        elif hasattr(db, "login_user"):
            result = db.login_user(
                request.email,
                request.password,
            )
        else:
            raise HTTPException(
                status_code=501,
                detail=(
                    "Login database function is missing. "
                    "Add authenticate_user() or login_user() in database.py."
                ),
            )
        if not result:
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password.",
            )
        return {
            "success": True,
            "message": "Login successful.",
            "user": result,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Login failed: {type(exc).__name__}: {exc}",
        )

# Chat routes
@app.post("/chat")
def chat(request: ChatRequest) -> Dict[str, Any]:
    """Normal non-streaming AI chat."""
    prompt = build_chat_prompt(request.message)
    response = generate_ai_response(
        prompt,
        max_tokens=request.max_tokens,
    )
    return {
        "success": True,
        "response": response,
    }

@app.post("/chat/stream")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    """Streaming AI chat response."""
    history: List[Dict[str, Any]] = []
    for item in request.history:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role in {"system", "user", "assistant"} and content:
            history.append(
                {
                    "role": role,
                    "content": str(content),
                }
            )
    history.append(
        {
            "role": "user",
            "content": request.message,
        }
    )
    def stream_generator():
        try:
            for chunk in ai.chat_stream(
                history,
                max_tokens=request.max_tokens,
            ):
                if chunk:
                    yield str(chunk)
        except Exception as exc:
            yield f"\n[Streaming error: {type(exc).__name__}: {exc}]"
    return StreamingResponse(
        stream_generator(),
        media_type="text/plain",
    )

# Code generation route
@app.post("/code/generate")
def generate_code(request: CodeRequest) -> Dict[str, Any]:
    """Generate code for a requested programming task."""
    prompt = build_code_prompt(
        prompt=request.prompt,
        language=request.language,
    )
    response = generate_ai_response(
        prompt,
        max_tokens=request.max_tokens,
    )
    return {
        "success": True,
        "language": request.language,
        "response": response,
        "code": remove_code_fences(response),
    }

# Quick Error Diagnosis route
@app.post("/diagnose")
def diagnose(request: DiagnosisRequest) -> Dict[str, Any]:
    """
    Diagnose actual submitted code.
    For Python, AST validation is performed before calling the AI model.
    This prevents generic unrelated code from being returned.
    """
    code = request.code.strip()
    language = request.language.strip().lower()
    supplied_error = request.error_message.strip()
    if not code:
        raise HTTPException(
            status_code=400,
            detail="Code cannot be empty.",
        )
    detected_error = supplied_error
    syntax_data: Optional[Dict[str, Any]] = None
    if is_python(language, code):
        syntax_data = validate_python_syntax(code)
        if not syntax_data["valid"]:
            detected_error = (
                f"SyntaxError: {syntax_data['error']}"
            )
    prompt = build_diagnosis_prompt(
        code=code,
        error_message=detected_error,
        language=language,
    )
    model_response = generate_ai_response(
        prompt,
        max_tokens=request.max_tokens,
    )
    parsed = parse_json_response(model_response)
    if isinstance(parsed, dict):
        result = parsed
        # Prevent missing or unrelated fixed code.
        if not clean_text(result.get("fixed_code")):
            result["fixed_code"] = code
    else:
        result = {
            "error": detected_error or "Diagnosis generated by AI",
            "cause": model_response,
            "fixed_code": code,
            "explanation": (
                "The model response was not valid JSON. "
                "The original code was preserved."
            ),
        }
    if syntax_data and not syntax_data["valid"]:
        result.setdefault(
            "line",
            syntax_data.get("line"),
        )
        result.setdefault(
            "column",
            syntax_data.get("column"),
        )
        result.setdefault(
            "cause",
            explain_python_error(syntax_data["error"]),
        )
    return {
        "success": True,
        "language": request.language,
        "result": result,
        "raw_response": model_response,
    }

# OCR Quick Error Diagnosis route
@app.post("/ocr/diagnose")
def ocr_diagnose(request: OCRDiagnosisRequest) -> Dict[str, Any]:
    """
    Diagnose code extracted from an image by OCR.
    The OCR text is treated as the actual source code.
    """
    ocr_code = request.ocr_text.strip()
    language = request.language.strip().lower()
    supplied_error = request.error_message.strip()
    if not ocr_code:
        raise HTTPException(
            status_code=400,
            detail="OCR text is empty. Please upload a clearer screenshot.",
        )
    detected_error = supplied_error
    syntax_data: Optional[Dict[str, Any]] = None
    if is_python(language, ocr_code):
        syntax_data = validate_python_syntax(ocr_code)

        if not syntax_data["valid"]:
            detected_error = (
                f"SyntaxError: {syntax_data['error']}"
            )
    prompt = build_diagnosis_prompt(
        code=ocr_code,
        error_message=detected_error,
        language=language,
    )
    model_response = generate_ai_response(
        prompt,
        max_tokens=request.max_tokens,
    )
    parsed = parse_json_response(model_response)
    if isinstance(parsed, dict):
        result = parsed
        if not clean_text(result.get("fixed_code")):
            result["fixed_code"] = ocr_code
    else:
        result = {
            "error": detected_error or "Diagnosis generated by AI",
            "cause": model_response,
            "fixed_code": ocr_code,
            "explanation": (
                "The model response was not valid JSON. "
                "The OCR code was preserved."
            ),
        }
    if syntax_data and not syntax_data["valid"]:
        result.setdefault("line", syntax_data.get("line"))
        result.setdefault("column", syntax_data.get("column"))
        result.setdefault(
            "cause",
            explain_python_error(syntax_data["error"]),
        )
    return {
        "success": True,
        "language": request.language,
        "ocr_text": ocr_code,
        "result": result,
        "raw_response": model_response,
    }

# Local development entry point
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )