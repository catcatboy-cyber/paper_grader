"""
PDF 组卷：从错题库提取题目，生成复习试卷
"""
import os
import json
import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, cm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, 
                                 Table, TableStyle, PageBreak, Image)
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage
import db
from config import PDF_OUTPUT_DIR, DEFAULT_REGENERATE_DAYS


# 中文字体（尝试多个路径）
def _get_chinese_font():
    """查找并注册中文字体"""
    font_paths = [
        "C:/Windows/Fonts/msyh.ttc",      # 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",     # 黑体
        "C:/Windows/Fonts/simsun.ttc",     # 宋体
        "C:/Windows/Fonts/simkai.ttf",     # 楷体
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                pdfmetrics.registerFont(TTFont("ChineseFont", fp))
                return "ChineseFont"
            except Exception:
                continue
    # 兜底用 Helvetica（英文环境）
    return "Helvetica"


CN_FONT = _get_chinese_font()


def _cn_style(name="Normal", font_size=10, **kwargs):
    """创建中文样式"""
    defaults = {
        "fontName": CN_FONT,
        "fontSize": font_size,
        "leading": font_size * 1.5,
    }
    defaults.update(kwargs)
    return ParagraphStyle(name, **defaults)


def _make_question_page(q: dict, index: int, styles: dict) -> list:
    """生成一道题的页面内容"""
    elements = []
    
    # 题目编号 + 知识点
    elements.append(Paragraph(
        f"<b>{index}. [{q.get('topic', '')}] {q.get('question_type', '')}</b>",
        styles["question_title"]
    ))
    elements.append(Spacer(1, 3 * mm))
    
    # 题目内容
    elements.append(Paragraph(
        q.get("question_text", "（题目文本缺失）").replace("\n", "<br/>"),
        styles["question_body"]
    ))
    elements.append(Spacer(1, 8 * mm))
    
    # 答题区（空白横线）
    answer_lines = 6 if q.get("question_type") in ("问答题", "计算题") else 3
    for _ in range(answer_lines):
        elements.append(Paragraph("_" * 80, styles["answer_line"]))
        elements.append(Spacer(1, 7 * mm))
    
    elements.append(Spacer(1, 5 * mm))
    return elements


def generate_review_pdf(
    subject: str = None,
    topic: str = None,
    days_since_last: int = DEFAULT_REGENERATE_DAYS,
    max_questions: int = 30,
    output_path: str = None,
) -> str:
    """
    从错题库中生成复习试卷 PDF
    
    Args:
        subject: 学科筛选（None = 所有学科）
        topic: 知识点筛选
        days_since_last: 只选超过 N 天未复习的题
        max_questions: 最多抽取多少题
        output_path: 输出路径（None = 自动生成）
    """
    os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)
    
    # 获取应复习的错题
    questions = db.get_questions_due_for_review(days=days_since_last)
    
    # 按条件筛选
    if subject:
        questions = [q for q in questions if q["subject"] == subject]
    if topic:
        questions = [q for q in questions if q["topic"] == topic]
    
    # 按错误次数降序排序，取前 N 道
    questions.sort(key=lambda x: x["wrong_count"], reverse=True)
    questions = questions[:max_questions]
    
    if not questions:
        print("No questions to review")
        return ""
    
    # 生成输出路径
    if not output_path:
        subj = (subject or "all").replace(" ", "_")
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(PDF_OUTPUT_DIR, f"review_{subj}_{ts}.pdf")
    
    # 样式定义
    styles = {
        "title": _cn_style("CNTitle", 20, alignment=TA_CENTER, spaceAfter=10*mm),
        "subtitle": _cn_style("CNSubtitle", 12, alignment=TA_CENTER, spaceAfter=5*mm, 
                               textColor=colors.grey),
        "question_title": _cn_style("CNQTitle", 12, spaceAfter=2*mm),
        "question_body": _cn_style("CNQBody", 11, spaceAfter=3*mm, leading=18),
        "answer_line": _cn_style("CNLine", 11, textColor=colors.lightgrey),
        "footer": _cn_style("CNFooter", 8, textColor=colors.grey, alignment=TA_CENTER),
    }
    
    # 构建 PDF
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=2*cm,
        rightMargin=2*cm,
        topMargin=1.5*cm,
        bottomMargin=1.5*cm,
    )
    
    story = []
    
    # 封面标题
    story.append(Spacer(1, 1*cm))
    story.append(Paragraph(f"📝 错题复习卷", styles["title"]))
    subj_text = subject or "全学科"
    story.append(Paragraph(
        f"学科：{subj_text} | 共 {len(questions)} 题 | {datetime.now().strftime('%Y年%m月%d日')}",
        styles["subtitle"]
    ))
    story.append(Spacer(1, 1*cm))
    
    # 题目
    for i, q in enumerate(questions, 1):
        if i > 1:
            story.append(PageBreak())
        story.extend(_make_question_page(q, i, styles))
        
        # 页脚：正确答案（倒置小字，防止偷看）
        story.append(Spacer(1, 1*cm))
        answer_text = q.get("correct_answer", "无")
        student_text = q.get("student_answer", "")
        error_text = q.get("error_detail", "")
        story.append(Paragraph(
            f"<font size='7' color='#DDDDDD'>答案：{answer_text}<br/>"
            f"上次错误：{student_text}<br/>"
            f"错误分析：{error_text}</font>",
            styles["footer"]
        ))
    
    # 生成
    doc.build(story)
    
    # 记录到数据库
    conn = db.get_conn()
    conn.execute("""
        INSERT INTO generated_pdfs (subject, question_count, pdf_path, question_ids)
        VALUES (?, ?, ?, ?)
    """, (
        subject or "全部",
        len(questions),
        output_path,
        json.dumps([q["id"] for q in questions])
    ))
    conn.commit()
    conn.close()
    
    print(f"Review PDF: {output_path} ({len(questions)} questions)")
    
    return output_path


def batch_generate_by_subject(days: int = DEFAULT_REGENERATE_DAYS):
    """按学科分组，各生成一份 PDF"""
    conn = db.get_conn()
    subjects = conn.execute(
        "SELECT DISTINCT subject FROM wrong_questions WHERE mastered = 0"
    ).fetchall()
    conn.close()
    
    results = []
    for row in subjects:
        subj = row[0]
        if not subj:
            continue
        path = generate_review_pdf(subject=subj, days_since_last=days)
        if path:
            results.append(path)
    
    return results


def generate_image_question_pdf(image_paths: list, output_path: str = None, subject: str = "") -> str:
    """
    Generate PDF using cleaned images as question bodies.
    Each page shows one question image with blank space below for writing.
    """
    import uuid
    _get_chinese_font()
    
    if output_path is None:
        uid = uuid.uuid4().hex[:8]
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(PDF_OUTPUT_DIR, f"image_paper_{ts}_{uid}.pdf")
    
    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm,
        topMargin=12*mm, bottomMargin=12*mm,
    )
    
    styles = {
        'title': _cn_style('Title', 16),
        'subtitle': _cn_style('Normal', 9, textColor=colors.grey),
        'footer': _cn_style('Normal', 8, textColor=colors.lightgrey),
    }
    
    story = []
    page_w = A4[0] - 30*mm  # usable width
    page_h = A4[1] - 24*mm  # usable height
    
    # Title
    story.append(Paragraph(f"{subject} 复习试卷（图片版）", styles['title']))
    story.append(Paragraph(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')} | 共 {len(image_paths)} 题", styles['subtitle']))
    story.append(Spacer(1, 6*mm))
    
    for idx, img_path in enumerate(image_paths):
        if not os.path.exists(img_path):
            continue
        
        # Question number
        story.append(Paragraph(f"{idx+1}.&nbsp;", _cn_style('Normal', 12)))
        story.append(Spacer(1, 2*mm))
        
        # Load image and scale to fit page width
        pil_img = PILImage.open(img_path)
        iw, ih = pil_img.size
        max_w = page_w - 4*mm
        max_h = page_h * 0.55  # Image takes at most 55% of page
        
        scale = min(max_w / iw, max_h / ih, 1.0)
        disp_w = iw * scale
        disp_h = ih * scale
        
        # Center the image
        img = Image(img_path, width=disp_w, height=disp_h)
        story.append(img)
        
        # Blank space for writing (remainder of page)
        blank_h = page_h * 0.35  # ~35% for writing
        story.append(Spacer(1, blank_h))
        
        # Separator line
        story.append(Paragraph("<hr width='100%' color='#cccccc'/>", _cn_style('Normal', 1)))
        story.append(Spacer(1, 2*mm))
    
    doc.build(story)
    return output_path


def generate_answer_sheet(pdf_path: str) -> str:
    """为现有的复习卷生成答案页 PDF"""
    # 解析 pdf_path 找到对应的 question_ids
    conn = db.get_conn()
    record = conn.execute(
        "SELECT * FROM generated_pdfs WHERE pdf_path = ? ORDER BY generated_at DESC LIMIT 1",
        (pdf_path,)
    ).fetchone()
    conn.close()
    
    if not record:
        print("未找到对应的组卷记录")
        return ""
    
    question_ids = json.loads(record["question_ids"])
    questions = []
    conn = db.get_conn()
    for qid in question_ids:
        q = conn.execute("SELECT * FROM wrong_questions WHERE id = ?", (qid,)).fetchone()
        if q:
            questions.append(dict(q))
    conn.close()
    
    # 生成答案 PDF
    answer_path = pdf_path.replace(".pdf", "_答案.pdf")
    doc = SimpleDocTemplate(answer_path, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=1.5*cm, bottomMargin=1.5*cm)
    
    styles = {
        "title": _cn_style("CNTitle", 18, alignment=TA_CENTER, spaceAfter=1*cm),
        "body": _cn_style("CNBody", 11, leading=20),
    }
    
    story = [Paragraph("📋 错题答案", styles["title"])]
    
    for i, q in enumerate(questions, 1):
        story.append(Paragraph(
            f"<b>{i}. [{q.get('topic', '')}]</b><br/>"
            f"题目：{q.get('question_text', '')}<br/>"
            f"<font color='red'>你的答案：{q.get('student_answer', '')}</font><br/>"
            f"<font color='green'>正确答案：{q.get('correct_answer', '')}</font><br/>"
            f"错误原因：{q.get('error_detail', '')}<br/><br/>",
            styles["body"]
        ))
    
    doc.build(story)
    print(f"Answer sheet: {answer_path}")
    return answer_path


def generate_clean_question_pdf(subject: str = None, max_questions: int = 30, output_path: str = None, wrong_only: bool = True) -> str:
    """
    从提取的干净题目生成试卷 PDF（纯文本排版）
    wrong_only: 只生成错题库里出现过的题目
    """
    os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)
    
    questions = db.get_clean_questions(subject=subject, limit=max_questions * 2)
    
    if wrong_only and questions:
        # 跟错题库交叉比对，只留出过错的
        # 方法：按题目文本前缀匹配（容差更宽）
        conn = db.get_conn()
        rows = conn.execute(
            "SELECT DISTINCT question_text, topic FROM wrong_questions WHERE mastered = 0"
        ).fetchall()
        conn.close()
        
        wrong_fingerprints = []
        for r in rows:
            t = (r["question_text"] or "").strip()
            topic = (r["topic"] or "").strip()
            if len(t) > 6:
                # 取前 30 个字符做指纹
                fp = t[:30].replace(" ", "").replace("\n", "")
                wrong_fingerprints.append((fp, topic))
        
        if wrong_fingerprints:
            orig_count = len(questions)
            filtered = []
            for q in questions:
                ct = (q.get("printed_text", "") or "").strip()
                cfp = ct[:30].replace(" ", "").replace("\n", "")
                ctopic = (q.get("topic", "") or "").strip()
                
                matched = False
                for wfp, wtopic in wrong_fingerprints:
                    # 策略1: 文本前缀匹配
                    if cfp and wfp and (cfp in wfp or wfp in cfp):
                        matched = True
                        break
                    # 策略2: 知识点匹配（如果文本匹配失败）
                    if ctopic and wtopic and ctopic == wtopic:
                        matched = True
                        break
                
                if matched:
                    filtered.append(q)
            
            if filtered:
                print(f"Wrong filter: {len(filtered)}/{orig_count} matched")
                questions = filtered
    
    # 去重：按题目文本前80字符去重
    seen = set()
    deduped = []
    for q in questions:
        key = (q.get("printed_text", "") or "").strip()[:80]
        if key not in seen:
            seen.add(key)
            deduped.append(q)
    questions = deduped
    
    questions = questions[:max_questions]
    
    if not questions:
        msg = "没有错题" if wrong_only else "没有提取到题目"
        print(f"No questions found ({msg})")
        return ""
    
    if not output_path:
        subj = (subject or "all").replace(" ", "_")
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(PDF_OUTPUT_DIR, f"clean_{subj}_{ts}.pdf")
    
    styles = {
        "title": _cn_style("CNTitle", 20, alignment=TA_CENTER, spaceAfter=8*mm),
        "subtitle": _cn_style("CNSubtitle", 11, alignment=TA_CENTER, spaceAfter=6*mm, textColor=colors.grey),
        "qtopic": _cn_style("CNQTopic", 12, spaceAfter=2*mm),
        "qbody": _cn_style("CNQBody", 11, leading=20, spaceAfter=4*mm),
        "options": _cn_style("CNOpt", 11, leading=18, leftIndent=15*mm, spaceAfter=2*mm),
        "answer_line": _cn_style("CNLine", 11, textColor=colors.lightgrey),
    }
    
    doc = SimpleDocTemplate(output_path, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=1.5*cm, bottomMargin=1.5*cm)
    
    story = [Spacer(1, 1*cm)]
    story.append(Paragraph(f"📝 复习试卷（干净版）", styles["title"]))
    
    # 按学科分组统计
    subj_count = {}
    for q in questions:
        s = q.get("subject", "未知")
        subj_count[s] = subj_count.get(s, 0) + 1
    
    subj_desc = "、".join(f"{k}×{v}" for k, v in subj_count.items())
    story.append(Paragraph(
        f"{subj_desc} | 共 {len(questions)} 题 | {datetime.now().strftime('%Y年%m月%d日')}",
        styles["subtitle"]
    ))
    story.append(Spacer(1, 8*mm))
    
    for i, q in enumerate(questions, 1):
        if i > 1:
            story.append(PageBreak())
        
        # 题目编号 + 知识点 + 类型
        topic = q.get("topic", "")
        qtype = q.get("question_type", "")
        header = f"<b>{i}.</b>"
        if topic:
            header += f" [{topic}]"
        if qtype:
            header += f" <font color='#888'>({qtype})</font>"
        story.append(Paragraph(header, styles["qtopic"]))
        story.append(Spacer(1, 2*mm))
        
        # 题目正文
        text = q.get("printed_text", "").replace("\n", "<br/>")
        story.append(Paragraph(text, styles["qbody"]))
        
        # 选项（选择题）
        options = q.get("options", [])
        if options:
            for opt in options:
                story.append(Paragraph(opt, styles["options"]))
            story.append(Spacer(1, 2*mm))
        
        # 答题区
        answer_lines = 6 if qtype in ("问答题", "计算题") else 3
        for _ in range(answer_lines):
            story.append(Paragraph("_" * 70, styles["answer_line"]))
            story.append(Spacer(1, 6*mm))
    
    doc.build(story)
    
    # 记录
    conn = db.get_conn()
    conn.execute("""
        INSERT INTO generated_pdfs (subject, question_count, pdf_path, question_ids)
        VALUES (?, ?, ?, ?)
    """, (subject or "全部", len(questions), output_path, json.dumps([q["id"] for q in questions])))
    conn.commit()
    conn.close()
    
    print(f"Clean PDF: {output_path}")
    print(f"  {len(questions)} questions")
    
    return output_path
