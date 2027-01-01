import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

SOURCE = Path("README.md")
TARGET = Path("README.vi.md")
MARKER_PREFIX = "<!-- MuelleVN-auto-vi sha256:"
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_existing_hash(path: Path) -> str | None:
    if not path.exists():
        return None
    first_line = path.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
    if not first_line:
        return None
    m = re.match(r"<!--\s*MuelleVN-auto-vi\s+sha256:([0-9a-f]{64})\s*-->", first_line[0])
    return m.group(1) if m else None


def call_gemini(source_md: str) -> str:
    if not API_KEY:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    prompt = (
        "Translate the following GitHub README.md from English into natural, accurate Vietnamese.\n"
        "STRICT RULES:\n"
        "1. Preserve ALL Markdown formatting, headings, tables, badges, links, URLs, and HTML tags (<img>, <div>, <br>, etc.) EXACTLY as-is.\n"
        "2. Do NOT translate code blocks, CLI commands, file paths, repo names, or identifiers.\n"
        "3. Output ONLY the translated Markdown content. Do NOT wrap the whole output in triple backticks.\n"
        "4. Translate completely from start to finish. Do NOT truncate or omit any section.\n\n"
        f"{source_md}"
    )

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{MODEL}:generateContent?key={API_KEY}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 16384,
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Gemini API HTTP {e.code}: {body}") from e

    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"No candidates returned: {data}")

    finish_reason = candidates[0].get("finishReason", "")
    if finish_reason == "MAX_TOKENS":
        raise RuntimeError("Translation truncated due to MAX_TOKENS. Aborting overwrite.")

    parts = (candidates[0].get("content") or {}).get("parts") or []
    translated = "".join(p.get("text", "") for p in parts).strip()
    if not translated:
        raise RuntimeError("Empty translation returned.")
    return translated


def validate(source_md: str, translated_md: str) -> None:
    if len(translated_md) < max(50, int(len(source_md) * 0.45)):
        raise RuntimeError(
            f"Translated text too short ({len(translated_md)} vs {len(source_md)} chars)."
        )
    if source_md.count("```") != translated_md.count("```"):
        raise RuntimeError("Code fence count mismatch between source and translation.")
    if source_md.count("<img") > translated_md.count("<img"):
        raise RuntimeError("Missing <img> tag(s) in translation.")
    if source_md.count("<div") != source_md.count("</div>"):
        return
    if translated_md.count("<div") != translated_md.count("</div>"):
        raise RuntimeError("Unbalanced <div> tags in translation.")


def main() -> int:
    if not SOURCE.exists():
        print("README.md not found, skipping.")
        return 0

    source_md = SOURCE.read_text(encoding="utf-8")
    current_hash = sha256_text(source_md)
    existing_hash = read_existing_hash(TARGET)

    if existing_hash == current_hash:
        print(f"README.vi.md is already up to date (sha256={current_hash[:12]}).")
        return 0

    print(f"Translating README.md (sha256={current_hash[:12]}) using {MODEL}...")
    translated = call_gemini(source_md)
    validate(source_md, translated)

    header = f"{MARKER_PREFIX}{current_hash} -->\n\n"
    TARGET.write_text(header + translated + "\n", encoding="utf-8")
    print("Successfully updated README.vi.md.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
