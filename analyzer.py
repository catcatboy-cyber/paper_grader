"""
AI 分析引擎：调用视觉大模型分析试卷图片
"""
import base64, json, io, re
from datetime import datetime
from PIL import Image
from openai import OpenAI
import db
from config import get_llm_config, MAX_IMAGE_SIZE, JPEG_QUALITY
from settings_mgr import get_task_config

ANALYSIS_PROMPT = """你是一位专业阅卷老师。这张图片包含一份试卷，上面有印刷的题目和手写的学生答案（可能还有红笔批改痕迹）。

请逐题分析，返回严格的 JSON 格式（不要包含```json```代码块标记）：

{
  "exam_info": {
    "subject": "学科名称（如：数学、语文、英语、物理）",
    "exam_name": "试卷名称",
    "total_questions": 3,
    "wrong_count": 1,
    "score": 67
  },
  "questions": [
    {
      "id": 1,
      "type": "选择题/填空题/计算题/问答题",
      "topic": "具体知识点",
      "difficulty": "易/中/难",
      "printed_text": "题目的完整印刷文本",
      "student_answer": "学生手写的内容",
      "correct_answer": "标准答案",
      "is_wrong": true,
      "error_type": "概念错误/计算错误/审题错误/格式错误/完全不会/粗心",
      "error_detail": "具体分析为什么错了",
      "confidence": 0.92
    }
  ],
  "weak_topics": ["知识点1"],
  "suggestion": "学习建议"
}

重要：只返回 JSON，不要有任何其他文字。仔细识别潦草手写。"""


def preprocess_image(image_path: str):
    img = Image.open(image_path)
    with open(image_path, "rb") as f:
        original_bytes = f.read()
    img.thumbnail(MAX_IMAGE_SIZE, Image.LANCZOS)
    buf = io.BytesIO()
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    img.save(buf, format="JPEG", quality=JPEG_QUALITY)
    img_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return img_b64, "image/jpeg", original_bytes


def analyze_paper(image_path: str) -> dict:
    img_b64, mime_type, original_bytes = preprocess_image(image_path)
    cfg = get_task_config("grading")
    model = cfg["model"]
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {model} analyzing...")

    client = OpenAI(api_key=cfg["api_key"], base_url=cfg["base_url"])
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{img_b64}"}},
            {"type": "text", "text": ANALYSIS_PROMPT}
        ]}],
        max_tokens=8192,
        temperature=0.1,
    )

    raw_text = response.choices[0].message.content.strip()
    result = _parse_json_response(raw_text)
    _save_exam_record(image_path, result, raw_text)
    wrong_ids = _save_wrong_questions(result, original_bytes)

    result["_meta"] = {
        "model": model,
        "usage": {
            "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
            "completion_tokens": response.usage.completion_tokens if response.usage else 0,
            "total_tokens": response.usage.total_tokens if response.usage else 0,
        },
        "wrong_question_ids": wrong_ids,
        "image_path": image_path,
    }
    return result


def _parse_json_response(raw_text: str) -> dict:
    text = raw_text.strip()
    
    try: return json.loads(text)
    except: pass
    
    clean = re.sub(r'^```(?:json)?\s*\n?', '', text)
    clean = re.sub(r'\n?```\s*$', '', clean)
    try: return json.loads(clean.strip())
    except: pass
    
    # 括号匹配提取
    stack = 0; start = -1
    for i, ch in enumerate(text):
        if ch == '{':
            if stack == 0: start = i
            stack += 1
        elif ch == '}':
            stack -= 1
            if stack == 0 and start >= 0:
                try: return json.loads(text[start:i+1])
                except: pass
    
    m = re.search(r'\{[\s\S]*\}', text)
    if m:
        try: return json.loads(m.group())
        except: pass
    
    # 修尾部逗号
    fixed = re.sub(r',\s*([}\]])', r'\1', text)
    m = re.search(r'\{[\s\S]*\}', fixed)
    if m:
        try: return json.loads(m.group())
        except: pass
    
    raise ValueError(f"Cannot parse: {text[:300]}")


def _save_exam_record(image_path, result, raw_response):
    exam = result.get("exam_info", {})
    conn = db.get_conn()
    conn.execute("""
        INSERT INTO exam_records (exam_name, subject, total_questions, wrong_count, score, exam_date, raw_response)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (exam.get("exam_name",""), exam.get("subject",""), exam.get("total_questions",0),
          exam.get("wrong_count",0), exam.get("score"),
          datetime.now().strftime("%Y-%m-%d %H:%M:%S"), raw_response))
    conn.commit(); conn.close()


def _save_wrong_questions(result, original_bytes):
    exam = result.get("exam_info", {})
    subject = exam.get("subject", "")
    wrong_ids = []
    for q in result.get("questions", []):
        if q.get("is_wrong"):
            q["subject"] = subject
            wrong_ids.append(db.add_wrong_question(q, original_bytes))
    return wrong_ids


def quick_analyze(image_path: str) -> dict:
    result = analyze_paper(image_path)
    exam = result.get("exam_info", {})
    questions = result.get("questions", [])
    wrong = [q for q in questions if q.get("is_wrong")]

    print(f"\n{'='*60}")
    print(f"  {exam.get('exam_name','?')}  |  {exam.get('subject','?')}")
    print(f"  {exam.get('total_questions',0)} questions, {exam.get('wrong_count',0)} wrong")
    print(f"{'='*60}\n")

    for i, q in enumerate(wrong, 1):
        print(f"  [{i}] {q.get('topic','?')} | {q.get('type','?')}")
        print(f"      Q: {q.get('printed_text','')[:80]}")
        print(f"      A: {q.get('student_answer','')}")
        print(f"      Correct: {q.get('correct_answer','')}")
        print(f"      Why: {q.get('error_detail','')}\n")

    return result
