"""
Extract clean printed questions from test paper images.
Strategy: always split into chunks (this model can't handle dense papers in one go).
"""
import base64, json, io, re
from PIL import Image
from openai import OpenAI
from config import get_llm_config, MAX_IMAGE_SIZE, JPEG_QUALITY
from settings_mgr import get_task_config


# Simplified prompt per chunk - easier for the model to follow
CHUNK_PROMPT = """Extract all printed questions from this image section. Ignore handwriting.

Return ONLY valid JSON:
{"questions":[{"id":N,"type":"...","topic":"...","printed_text":"...","options":["A. ..."],"difficulty":"easy/medium/hard"}]}

Use LaTeX for math formulas. Describe diagrams in [brackets]. No markdown."""


FULL_PROMPT = """Extract ALL printed questions from this test paper. Ignore handwriting.

Return ONLY valid JSON:
{"exam_info":{"subject":"...","exam_name":"...","total_questions":N},"questions":[...]}

Include EVERY question you can see. Use LaTeX for math, [brackets] for diagrams. No markdown."""


def preprocess_image(image_path: str):
    img = Image.open(image_path)
    with open(image_path, "rb") as f:
        original_bytes = f.read()
    img.thumbnail(MAX_IMAGE_SIZE, Image.LANCZOS)
    buf = io.BytesIO()
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    img.save(buf, format="JPEG", quality=JPEG_QUALITY)
    return base64.b64encode(buf.getvalue()).decode(), "image/jpeg", original_bytes


def _call_vision(client, cfg: dict, image_b64: str, prompt: str, max_tokens: int = 4096) -> str:
    """Single vision API call, returns raw text."""
    response = client.chat.completions.create(
        model=cfg["model"],
        messages=[{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
            {"type": "text", "text": prompt}
        ]}],
        max_tokens=max_tokens,
        temperature=0.3,
    )
    return response.choices[0].message.content.strip()


def _fix_inner_quotes(text: str) -> str:
    """Replace ASCII double-quotes used as Chinese quotation marks with Unicode.
    Only fixes " that appear BETWEEN CJK characters, not JSON structural quotes."""
    chars = list(text)
    i = 0
    in_quote = False
    while i < len(chars):
        if chars[i] == '"' and 0 < i < len(chars) - 1:
            prev = chars[i-1]
            nxt = chars[i+1]
            prev_cjk = '\u4e00' <= prev <= '\u9fff' or '\u3000' <= prev <= '\u303f'
            next_cjk = '\u4e00' <= nxt <= '\u9fff' or '\u3000' <= nxt <= '\u303f'
            # Only fix when BOTH sides are CJK (true Chinese quotation marks)
            if prev_cjk and next_cjk:
                chars[i] = '\u201d' if in_quote else '\u201c'
                in_quote = not in_quote
        i += 1
    return ''.join(chars)


def _parse_json(text: str) -> dict:
    """Robust JSON parser with multiple fallback strategies."""
    text = _fix_inner_quotes(text.strip())

    for strategy in [
        lambda t: json.loads(t),  # direct
        lambda t: json.loads(re.sub(r'^```(?:json)?\s*\n?', '', t).rstrip('`').strip()),  # strip markdown
        _try_bracket_match,  # bracket matching
        _try_trailing_comma_fix,  # remove trailing commas
        _try_brace_complete,  # auto-close braces
    ]:
        try:
            result = strategy(text)
            # If it's a list, wrap it
            if isinstance(result, list):
                return {"questions": result}
            return result
        except (json.JSONDecodeError, ValueError):
            continue

    return {"questions": [], "_parse_error": True, "_raw": text[:500]}


def _try_bracket_match(text: str) -> dict:
    """Find outermost {} pair."""
    stack = 0
    start = -1
    for i, ch in enumerate(text):
        if ch == '{':
            if stack == 0:
                start = i
            stack += 1
        elif ch == '}':
            stack -= 1
            if stack == 0 and start >= 0:
                return json.loads(text[start:i+1])
    raise ValueError("No balanced braces")


def _try_trailing_comma_fix(text: str) -> dict:
    """Remove trailing commas before ] or }."""
    fixed = re.sub(r',\s*([}\]])', r'\1', text)
    m = re.search(r'\{[\s\S]*\}', fixed)
    if m:
        return json.loads(m.group())
    raise ValueError("No match after comma fix")


def _try_brace_complete(text: str) -> dict:
    """Auto-close unmatched braces."""
    opens = text.count('{') - text.count('}')
    if opens > 0:
        text = text + '}' * opens
    return json.loads(text)


def extract_printed_questions(image_path: str) -> dict:
    """Extract clean printed questions from test paper image.
    Always uses chunked mode for better coverage."""
    img = Image.open(image_path).convert("RGB")
    w, h = img.size
    cfg = get_task_config("extraction")
    client = OpenAI(api_key=cfg["api_key"], base_url=cfg["base_url"])

    # First try: full image
    img_b64, _, _ = preprocess_image(image_path)
    raw = _call_vision(client, cfg, img_b64, FULL_PROMPT, max_tokens=8192)
    full_result = _parse_json(raw)
    qs = full_result.get("questions", [])
    total_expected = full_result.get("exam_info", {}).get("total_questions") or 0
    print(f"Full scan: {len(qs)} questions")

    # Return full scan if it got enough. Otherwise chunk.
    if len(qs) >= 5:
        if "exam_info" not in full_result or not full_result["exam_info"]:
            full_result["exam_info"] = {}
        return full_result

    # For small papers (few questions expected), just return full_result
    if 0 < total_expected <= 6 and len(qs) >= total_expected * 0.5:
        if "exam_info" not in full_result or not full_result["exam_info"]:
            full_result["exam_info"] = {}
        return full_result

    # Chunked mode: split into parts
    print("Trying chunked mode...")
    n_chunks = 5
    chunk_h = h // n_chunks
    all_questions = []
    exam_info = {}

    for i in range(n_chunks):
        y1 = i * chunk_h
        # Overlap 20px between chunks
        overlap = 20
        y2 = min(h, (i + 1) * chunk_h + overlap) if i < n_chunks - 1 else h
        if y1 >= h:
            break
        chunk = img.crop((0, y1, w, y2))

        buf = io.BytesIO()
        chunk.save(buf, format="JPEG", quality=90)
        chunk_b64 = base64.b64encode(buf.getvalue()).decode()

        raw = _call_vision(client, cfg, chunk_b64, CHUNK_PROMPT, max_tokens=4096)
        part = _parse_json(raw)

        if i == 0:
            exam_info = part.get("exam_info", {})

        chunk_qs = part.get("questions", [])
        print(f"  Chunk {i+1}/{n_chunks}: {len(chunk_qs)} questions")
        all_questions.extend(chunk_qs)

    # Deduplicate by text prefix
    seen = set()
    unique = []
    for q in all_questions:
        key = (q.get("printed_text", "") or "")[:60].strip()
        if key and key not in seen:
            seen.add(key)
            unique.append(q)

    # Renumber
    for idx, q in enumerate(unique):
        q["id"] = idx + 1

    exam_info["total_questions"] = len(unique)
    return {"exam_info": exam_info or {"subject": "?", "exam_name": "?", "total_questions": len(unique)}, "questions": unique}


def extract_questions_text_only(image_path: str) -> str:
    """Format as markdown text for copy-paste."""
    data = extract_printed_questions(image_path)
    lines = []
    exam = data.get("exam_info", {})
    lines.append(f"# {exam.get('exam_name', 'Unknown')}  |  {exam.get('subject', '')}")
    lines.append(f"Total: {exam.get('total_questions', 0)} questions\n")

    for q in data.get("questions", []):
        qid = q.get("id", "?")
        qtype = q.get("type", "")
        topic = q.get("topic", "")
        text = q.get("printed_text", "")

        lines.append(f"## {qid}. [{qtype}] {topic}")
        lines.append(text)
        opts = q.get("options")
        if opts:
            for opt in opts:
                lines.append(f"  {opt}")
        lines.append("")

    return "\n".join(lines)
