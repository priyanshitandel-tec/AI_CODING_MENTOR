import os, json, requests, re
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("MODEL", "qwen2.5-coder:7b")   # or deepseek-coder:6.7b / codellama:7b / starcoder2:7b
SYSTEM = "You are AI Coding Mentor, a friendly programming tutor. Give clear, concise answers with small code examples."
def generate(prompt: str) -> str:
    try:
        r = requests.post(OLLAMA_URL + "/api/generate",
                          json={"model": MODEL, "prompt": prompt, "system": SYSTEM, "stream": False}, 
                          timeout=180)
        r.raise_for_status()
        return r.json().get("response", "")
    except Exception as e:
        print(f"[model_client] Ollama generation error: {e}")
        return ""
def chat_stream(messages):
    try:
        with requests.post(OLLAMA_URL + "/api/chat", 
                           json={"model": MODEL, "messages": messages, "stream": True},
                           stream=True, timeout=180) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line: continue
                try: 
                    yield json.loads(line)["message"]["content"]
                except Exception: 
                    pass
    except Exception as e:
        print(f"[model_client] Ollama stream error: {e}")
        yield "⚠️ Error connecting to Ollama. Is it running on port 11434?"
def parse_json(text: str):
    if not text: return None
    # Strip markdown code blocks if Ollama wrapped the JSON
    clean = text.replace("```json", "").replace("```", "").strip()
    # Try direct parse first
    try:
        return json.loads(clean)
    except Exception:
        pass
    # Fallback to regex extraction for mixed text/JSON responses
    m = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", clean)
    if m:
        try: 
            return json.loads(m.group(1))
        except Exception: 
            pass
    return None
def strip_fences(text: str) -> str:
    # Removes ```python ... ``` wrappers to get raw code
    clean = re.sub(r"```[\w-]*\n?", "", text)
    return clean.strip()