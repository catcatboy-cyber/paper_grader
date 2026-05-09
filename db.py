"""
SQLite 错题库：存储、查询、统计
"""
import sqlite3
import json
import os
from datetime import datetime, timedelta
from config import DB_PATH


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化数据库表"""
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS wrong_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            -- 题目信息
            subject TEXT NOT NULL DEFAULT '',
            topic TEXT NOT NULL DEFAULT '',
            question_type TEXT NOT NULL DEFAULT '',
            difficulty TEXT NOT NULL NULL DEFAULT '中',
            -- 题目内容
            question_text TEXT NOT NULL DEFAULT '',
            answer_area_image BLOB,
            -- 学生答案
            student_answer TEXT NOT NULL DEFAULT '',
            correct_answer TEXT NOT NULL DEFAULT '',
            -- 错误分析
            error_type TEXT NOT NULL DEFAULT '',
            error_detail TEXT NOT NULL DEFAULT '',
            -- 图片
            original_image BLOB,
            cleaned_image BLOB,
            -- 统计
            wrong_count INTEGER NOT NULL DEFAULT 1,
            total_attempts INTEGER NOT NULL DEFAULT 1,
            first_wrong TEXT NOT NULL DEFAULT '',
            last_wrong TEXT NOT NULL DEFAULT '',
            last_reviewed TEXT NOT NULL DEFAULT '',
            -- 是否掌握
            mastered INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        -- 提取的干净题目（纯文本，无手写）
        CREATE TABLE IF NOT EXISTS clean_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_name TEXT NOT NULL DEFAULT '',
            subject TEXT NOT NULL DEFAULT '',
            topic TEXT NOT NULL DEFAULT '',
            question_type TEXT NOT NULL DEFAULT '',
            difficulty TEXT NOT NULL DEFAULT '中',
            printed_text TEXT NOT NULL DEFAULT '',
            options TEXT NOT NULL DEFAULT '[]',
            source_image TEXT NOT NULL DEFAULT '',
            extracted_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS exam_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_name TEXT NOT NULL DEFAULT '',
            subject TEXT NOT NULL DEFAULT '',
            total_questions INTEGER NOT NULL DEFAULT 0,
            wrong_count INTEGER NOT NULL DEFAULT 0,
            score REAL,
            exam_date TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            raw_response TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS generated_pdfs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL DEFAULT '',
            question_count INTEGER NOT NULL DEFAULT 0,
            pdf_path TEXT NOT NULL DEFAULT '',
            question_ids TEXT NOT NULL DEFAULT '[]',
            generated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE INDEX IF NOT EXISTS idx_wq_subject ON wrong_questions(subject);
        CREATE INDEX IF NOT EXISTS idx_wq_topic ON wrong_questions(topic);
        CREATE INDEX IF NOT EXISTS idx_wq_mastered ON wrong_questions(mastered);
        CREATE INDEX IF NOT EXISTS idx_wq_last_wrong ON wrong_questions(last_wrong);
        CREATE INDEX IF NOT EXISTS idx_cq_subject ON clean_questions(subject);
        CREATE INDEX IF NOT EXISTS idx_cq_topic ON clean_questions(topic);
    """)
    conn.commit()
    conn.close()


def add_wrong_question(data: dict, original_image_bytes: bytes = None) -> int:
    """添加一道错题，如果已存在相同题目则更新统计"""
    conn = get_conn()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 查找是否已存在（按题目文本匹配）
    existing = conn.execute(
        "SELECT id, wrong_count, total_attempts FROM wrong_questions WHERE question_text = ? AND mastered = 0",
        (data.get("printed_text", ""),)
    ).fetchone()

    if existing:
        conn.execute("""
            UPDATE wrong_questions SET
                wrong_count = wrong_count + 1,
                total_attempts = total_attempts + 1,
                student_answer = ?,
                error_type = ?,
                error_detail = ?,
                last_wrong = ?,
                original_image = COALESCE(?, original_image)
            WHERE id = ?
        """, (
            data.get("student_answer", ""),
            data.get("error_type", ""),
            data.get("error_detail", ""),
            now,
            original_image_bytes,
            existing["id"]
        ))
        conn.commit()
        conn.close()
        return existing["id"]

    # 新题目
    cursor = conn.execute("""
        INSERT INTO wrong_questions (
            subject, topic, question_type, difficulty,
            question_text, student_answer, correct_answer,
            error_type, error_detail,
            original_image, first_wrong, last_wrong
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data.get("subject", ""),
        data.get("topic", ""),
        data.get("type", ""),
        data.get("difficulty", "中"),
        data.get("printed_text", ""),
        data.get("student_answer", ""),
        data.get("correct_answer", ""),
        data.get("error_type", ""),
        data.get("error_detail", ""),
        original_image_bytes,
        now, now
    ))
    conn.commit()
    qid = cursor.lastrowid
    conn.close()
    return qid


def get_wrong_questions(subject: str = None, topic: str = None, 
                        mastered: int = 0, limit: int = 50) -> list:
    """查询错题"""
    conn = get_conn()
    conditions = ["mastered = ?"]
    params = [mastered]

    if subject:
        conditions.append("subject = ?")
        params.append(subject)
    if topic:
        conditions.append("topic = ?")
        params.append(topic)

    sql = f"""
        SELECT id, subject, topic, question_type, difficulty,
               question_text, student_answer, correct_answer,
               error_type, error_detail, wrong_count, total_attempts,
               first_wrong, last_wrong
        FROM wrong_questions
        WHERE {' AND '.join(conditions)}
        ORDER BY wrong_count DESC, last_wrong DESC
        LIMIT ?
    """
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_mastered(question_id: int):
    """标记题目已掌握"""
    conn = get_conn()
    conn.execute(
        "UPDATE wrong_questions SET mastered = 1, last_reviewed = ? WHERE id = ?",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), question_id)
    )
    conn.commit()
    conn.close()


def get_stats(subject: str = None) -> dict:
    """获取错题统计"""
    conn = get_conn()
    
    if subject:
        where_clause = "WHERE subject = ?"
        params = (subject,)
    else:
        where_clause = ""
        params = ()

    total = conn.execute(f"SELECT COUNT(*) FROM wrong_questions {where_clause}", params).fetchone()[0]
    
    if subject:
        mastered = conn.execute(
            f"SELECT COUNT(*) FROM wrong_questions {where_clause} AND mastered = 1", params
        ).fetchone()[0]
    else:
        mastered = conn.execute(
            "SELECT COUNT(*) FROM wrong_questions WHERE mastered = 1"
        ).fetchone()[0]

    if subject:
        topics = conn.execute(f"""
            SELECT topic, COUNT(*) as cnt 
            FROM wrong_questions {where_clause} 
            GROUP BY topic ORDER BY cnt DESC
        """, params).fetchall()
    else:
        topics = conn.execute("""
            SELECT topic, COUNT(*) as cnt 
            FROM wrong_questions 
            GROUP BY topic ORDER BY cnt DESC
        """).fetchall()

    conn.close()
    return {
        "total": total,
        "mastered": mastered,
        "unmastered": total - mastered,
        "topics": [{"topic": r["topic"], "count": r["cnt"]} for r in topics]
    }


def get_questions_due_for_review(days: int = 7) -> list:
    """获取应该重新组卷的错题（超过 days 天未复习的未掌握题）"""
    conn = get_conn()
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    rows = conn.execute("""
        SELECT * FROM wrong_questions 
        WHERE mastered = 0 
          AND (last_wrong < ? OR last_reviewed < ? OR last_reviewed = '')
        ORDER BY wrong_count DESC, last_wrong ASC
    """, (cutoff, cutoff)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ========== 干净题目（纯文本提取） ==========

def save_clean_questions(exam_info: dict, questions: list, source_image: str = "") -> list:
    """批量保存提取的干净题目，自动去重"""
    conn = get_conn()
    ids = []
    for q in questions:
        text = q.get("printed_text", "")[:80]
        # 检查是否已存在
        existing = conn.execute(
            "SELECT id FROM clean_questions WHERE printed_text LIKE ? LIMIT 1",
            (text[:40] + "%",)
        ).fetchone()
        if existing:
            continue  # 跳过重复
        cursor = conn.execute("""
            INSERT INTO clean_questions (exam_name, subject, topic, question_type, difficulty,
                printed_text, options, source_image)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            exam_info.get("exam_name", ""),
            exam_info.get("subject", ""),
            q.get("topic", ""),
            q.get("type", ""),
            q.get("difficulty", "中"),
            q.get("printed_text", ""),
            json.dumps(q.get("options") or []),
            source_image
        ))
        ids.append(cursor.lastrowid)
    conn.commit()
    conn.close()
    return ids


def get_clean_questions(subject: str = None, limit: int = 50) -> list:
    """获取干净题目"""
    conn = get_conn()
    if subject:
        rows = conn.execute(
            "SELECT * FROM clean_questions WHERE subject = ? ORDER BY id DESC LIMIT ?",
            (subject, limit)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM clean_questions ORDER BY id DESC LIMIT ?",
            (limit,)
        ).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        d["options"] = json.loads(d.get("options", "[]"))
        result.append(d)
    return result


def get_clean_subjects() -> list:
    """获取已提取题目的学科列表"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT DISTINCT subject FROM clean_questions WHERE subject != '' ORDER BY subject"
    ).fetchall()
    conn.close()
    return [r[0] for r in rows]


def clear_clean_questions():
    """清空干净题库（提取新卷子前调用）"""
    conn = get_conn()
    conn.execute("DELETE FROM clean_questions")
    conn.commit()
    conn.close()
