
"""
Offline OCR engine for screenshots of Python code and error tracebacks.
Primary engine:
    RapidOCR through rapidocr_onnxruntime
Fallback engine:
    Tesseract through pytesseract
Features:
    - Image preprocessing and upscaling
    - Multiple OCR passes
    - Fullwidth character normalization
    - Visual line reconstruction
    - Safe code spacing repair
    - Tesseract fallback
    - Backward compatibility with _BLANK_PNG
"""
from __future__ import annotations
import io
import os
import re
from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple

# Configuration
MIN_CONFIDENCE = 0.35
UPSCALE_FACTOR = 2.0
MAX_IMAGE_SIDE = 2400

# Character normalization
_FULLWIDTH = {
    "（": "(",
    "）": ")",
    "［": "[",
    "］": "]",
    "｛": "{",
    "｝": "}",
    "，": ",",
    "、": ",",
    "。": ".",
    "：": ":",
    "；": ";",
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "＂": '"',
    "＇": "'",
    "＜": "<",
    "＞": ">",
    "＝": "=",
    "＋": "+",
    "－": "-",
    "—": "-",
    "＊": "*",
    "／": "/",
    "＼": "\\",
    "％": "%",
    "＃": "#",
    "＆": "&",
    "｜": "|",
    "＿": "_",
    "＠": "@",
    "！": "!",
    "？": "?",
    "＄": "$",
    "＾": "^",
    "～": "~",
    "｀": "`",
    "　": " ",
}

_RE_KW_CONDITION = re.compile(
    r"^(\s*)(if|elif|while|for|with)(?=[A-Za-z_])"
)

# Result object

@dataclass
class OcrResult:
    text: str
    engine: str
    confidence: float = 0.0
    lines: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True when OCR extracted non-empty text."""
        return bool(self.text and self.text.strip())

# Text cleaning and formatting
def normalize(text: str) -> str:
    """Convert common fullwidth characters into normal ASCII characters."""
    if not text:
        return ""

    return "".join(_FULLWIDTH.get(char, char) for char in text)

def _clean_line(line: str) -> str:
    """Clean one OCR line without destroying useful code spacing."""
    line = normalize(line)
    line = line.replace("\u00a0", " ")
    line = line.replace("\r", "")
    return line.rstrip()

def respace_code(line: str) -> str:
    """
    Repair only common OCR spacing errors.
    This function intentionally avoids aggressive formatting because spaces
    can be meaningful inside strings and aligned source code.
    """
    fixed = _clean_line(line)
    fixed = _RE_KW_CONDITION.sub(r"\1\2 ", fixed)
    fixed = re.sub(
        r"\b(def|class)(?=[A-Za-z_])",
        r"\1 ",
        fixed,
    )
    fixed = re.sub(
        r"\b(import|from)(?=[A-Za-z_])",
        r"\1 ",
        fixed,
    )
    return fixed.rstrip()

# RapidOCR line reconstruction
def _group_into_lines(
    boxes: List[Tuple[list, str, float]]
) -> List[str]:
    """
    Rebuild visual lines from RapidOCR text boxes.
    RapidOCR can return multiple text boxes for one source-code line.
    This function groups boxes by vertical position and sorts them
    from left to right.
    """
    items: List[dict[str, Any]] = []
    for box, text, score in boxes:
        if not text or not str(text).strip():
            continue
        try:
            xs = [float(point[0]) for point in box]
            ys = [float(point[1]) for point in box]
        except (TypeError, ValueError, IndexError):
            continue
        if not xs or not ys:
            continue
        height = max(ys) - min(ys)
        width = max(xs) - min(xs)
        items.append(
            {
                "text": _clean_line(str(text).strip()),
                "x": min(xs),
                "y": sum(ys) / len(ys),
                "height": max(height, 1.0),
                "width": max(width, 1.0),
                "score": float(score),
            }
        )
    if not items:
        return []
    heights = sorted(item["height"] for item in items)
    median_height = heights[len(heights) // 2]
    tolerance = max(3.0, median_height * 0.65)
    rows: List[List[dict[str, Any]]] = []
    for item in sorted(items, key=lambda value: value["y"]):
        if rows:
            previous_row_y = rows[-1][0]["y"]
            if abs(item["y"] - previous_row_y) <= tolerance:
                rows[-1].append(item)
            else:
                rows.append([item])
        else:
            rows.append([item])
    left_edge = min(item["x"] for item in items)
    char_widths = [
        item["width"] / max(len(item["text"]), 1)
        for item in items
        if item["text"]
    ]
    if char_widths:
        char_width = sum(char_widths) / len(char_widths)
    else:
        char_width = 8.0
    char_width = max(char_width, 1.0)
    lines: List[str] = []
    for row in rows:
        row.sort(key=lambda item: item["x"])
        body = " ".join(item["text"] for item in row)
        estimated_indent = int(
            round((row[0]["x"] - left_edge) / char_width)
        )
        # Prevent extremely large accidental indentation.
        estimated_indent = max(0, min(estimated_indent, 40))
        line = (" " * estimated_indent) + body
        lines.append(respace_code(line))
    return lines

# Image loading and preprocessing
def _load_image(img_bytes: bytes):
    """Load image bytes using Pillow."""
    from PIL import Image
    image = Image.open(io.BytesIO(img_bytes))
    image.load()
    return image.convert("RGB")

def _preprocess_images(img_bytes: bytes) -> List[bytes]:
    """
    Create multiple OCR-friendly versions of the input image.
    The original image is preserved. Additional versions use:
        - Grayscale
        - Contrast enhancement
        - Sharpening
        - Autocontrast
        - Thresholding
    """
    try:
        from PIL import (
            Image,
            ImageEnhance,
            ImageFilter,
            ImageOps,
        )
    except ImportError:
        return [img_bytes]
    try:
        image = _load_image(img_bytes)

        width, height = image.size
        scale = UPSCALE_FACTOR
        largest_side = max(width, height)
        if largest_side * scale > MAX_IMAGE_SIDE:
            scale = MAX_IMAGE_SIDE / largest_side
        if scale > 1.0:
            new_size = (
                max(1, int(width * scale)),
                max(1, int(height * scale)),
            )
            image = image.resize(
                new_size,
                Image.Resampling.LANCZOS,
            )
        gray = ImageOps.grayscale(image)
        contrast = ImageEnhance.Contrast(gray).enhance(1.8)
        sharpened = contrast.filter(ImageFilter.SHARPEN)
        autocontrast = ImageOps.autocontrast(sharpened)
        threshold = autocontrast.point(
            lambda pixel: 255 if pixel > 165 else 0
        )
        candidates = [
            image,
            gray,
            autocontrast,
            threshold,
        ]
        output: List[bytes] = []
        for candidate in candidates:
            buffer = io.BytesIO()
            candidate.save(buffer, format="PNG")
            output.append(buffer.getvalue())
        return output
    except Exception:
        # Always preserve the original image as a safe fallback.
        return [img_bytes]

# RapidOCR engine
_rapid_engine = None
def _rapidocr(img_bytes: bytes) -> Optional[OcrResult]:
    """Run OCR using RapidOCR."""
    global _rapid_engine
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        return None
    try:
        if _rapid_engine is None:
            _rapid_engine = RapidOCR()
        result, _ = _rapid_engine(img_bytes)
        if not result:
            return OcrResult(
                text="",
                engine="RapidOCR",
            )
        kept = []
        for item in result:
            try:
                score = float(item[2])

                if score >= MIN_CONFIDENCE:
                    kept.append(item)
            except (TypeError, ValueError, IndexError):
                continue
        if not kept:
            return OcrResult(
                text="",
                engine="RapidOCR",
            )
        boxes = [
            (
                item[0],
                str(item[1]),
                float(item[2]),
            )
            for item in kept
        ]
        lines = _group_into_lines(boxes)
        text = normalize("\n".join(lines))
        confidence = sum(
            float(item[2]) for item in kept
        ) / len(kept)
        return OcrResult(
            text=text,
            engine="RapidOCR",
            confidence=confidence,
            lines=lines,
        )
    except Exception as exc:
        return OcrResult(
            text="",
            engine="RapidOCR",
            errors=[
                f"{type(exc).__name__}: {exc}"
            ],
        )

# Tesseract engine
def _tesseract(img_bytes: bytes) -> Optional[OcrResult]:
    """Run OCR using Tesseract if it is installed."""
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return None
    command = os.environ.get("TESSERACT_CMD")
    if command:
        pytesseract.pytesseract.tesseract_cmd = command

    try:
        pytesseract.get_tesseract_version()
    except Exception:
        return None
    try:
        image = Image.open(
            io.BytesIO(img_bytes)
        ).convert("RGB")
        text = pytesseract.image_to_string(
            image,
            config="--psm 6",
        )
        lines = [
            _clean_line(line)
            for line in text.splitlines()
            if line.strip()
        ]
        return OcrResult(
            text="\n".join(lines),
            engine="Tesseract",
            confidence=0.0,
            lines=lines,
        )
    except Exception as exc:
        return OcrResult(
            text="",
            engine="Tesseract",
            errors=[
                f"{type(exc).__name__}: {exc}"
            ],
        )

# Compatibility constant
# A valid 1x1 transparent PNG.
# This is retained because app.py may use:
#     ocr_engine._BLANK_PNG
_BLANK_PNG = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR"
    b"\x00\x00\x00\x01"
    b"\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00"
    b"\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDAT"
    b"\x78\x9c\x63\x00\x01\x00\x00\x05"
    b"\x00\x01\r\n-\xb4"
    b"\x00\x00\x00\x00IEND"
    b"\xaeB`\x82"
)

# Public API
def available_engines() -> List[str]:
    """Return the OCR engines available on the current machine."""
    names: List[str] = []
    try:
        import rapidocr_onnxruntime  # noqa: F401
        names.append("RapidOCR")
    except ImportError:
        pass
    try:
        import pytesseract
        command = os.environ.get("TESSERACT_CMD")
        if command:
            pytesseract.pytesseract.tesseract_cmd = command
        pytesseract.get_tesseract_version()
        names.append("Tesseract")
    except Exception:
        pass
    return names

def extract_text(img_bytes: bytes) -> OcrResult:
    """
    Extract text from an image.
    Multiple preprocessed versions are sent to available OCR engines.
    The result with the highest confidence and useful text is returned.
    """
    if not img_bytes:
        return OcrResult(
            text="",
            engine="none",
            errors=["Empty image bytes"],
        )
    errors: List[str] = []
    candidates: List[OcrResult] = []
    processed_images = _preprocess_images(img_bytes)
    for processed_image in processed_images:
        for engine in (_rapidocr, _tesseract):
            try:
                result = engine(processed_image)
            except Exception as exc:
                errors.append(
                    f"{engine.__name__}: "
                    f"{type(exc).__name__}: {exc}"
                )
                continue
            if result is None:
                continue
            if result.errors:
                errors.extend(
                    f"{result.engine}: {error}"
                    for error in result.errors
                )
            if result.ok:
                candidates.append(result)
    if not candidates:
        return OcrResult(
            text="",
            engine="none",
            errors=errors or ["No OCR engine returned text"],
        )
    # Prefer confidence first, then longer useful text.
    best = max(
        candidates,
        key=lambda result: (
            result.confidence,
            len(result.text.strip()),
        ),
    )
    return best

__all__ = [
    "OcrResult",
    "available_engines",
    "extract_text",
    "normalize",
    "respace_code",
    "_BLANK_PNG",
]