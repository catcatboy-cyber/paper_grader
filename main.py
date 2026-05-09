"""
错题收集与智能组卷系统 - 命令行入口

用法：
  python main.py analyze <图片路径>          - 分析一张试卷
  python main.py stats [学科]               - 查看错题统计
  python main.py review [学科] [天数]        - 生成复习卷
  python main.py list [学科]                - 列出错题
  python main.py mastered <题目ID>          - 标记已掌握
  python main.py batch [目录]               - 批量分析目录下所有图片
"""
import sys
import os
import glob
from datetime import datetime

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import db
from analyzer import quick_analyze, analyze_paper
from pdf_gen import generate_review_pdf, batch_generate_by_subject, generate_answer_sheet


def cmd_analyze(args):
    """分析试卷"""
    if not args:
        print("用法: python main.py analyze <图片路径>")
        return
    
    image_path = args[0]
    if not os.path.exists(image_path):
        print(f"❌ 文件不存在: {image_path}")
        return
    
    quick_analyze(image_path)


def cmd_stats(args):
    """查看统计"""
    subject = args[0] if args else None
    stats = db.get_stats(subject)
    
    print("\n" + "=" * 40)
    print(f"📊 错题统计" + (f" - {subject}" if subject else ""))
    print("=" * 40)
    print(f"  总错题数: {stats['total']}")
    print(f"  已掌握:   {stats['mastered']}")
    print(f"  待复习:   {stats['unmastered']}")
    
    if stats["topics"]:
        print(f"\n📚 知识点分布:")
        for t in stats["topics"][:10]:
            bar = "█" * min(t["count"], 20)
            print(f"  {t['topic']:12s} {bar} {t['count']}")
    print()


def cmd_review(args):
    """生成复习卷"""
    subject = args[0] if args else None
    days = int(args[1]) if len(args) > 1 else 7
    
    print(f"正在生成复习卷 (学科: {subject or '全部'}, 超过 {days} 天未复习)...")
    path = generate_review_pdf(subject=subject, days_since_last=days)
    
    if path:
        print(f"\n生成完毕！")
        print(f"如果想生成答案页，运行: python main.py answer {path}")


def cmd_list(args):
    """列出错题"""
    subject = args[0] if args else None
    questions = db.get_wrong_questions(subject=subject, limit=50)
    
    if not questions:
        print("✅ 没有未掌握的错题！")
        return
    
    print(f"\n📋 错题列表（共 {len(questions)} 题，显示前50）:\n")
    for q in questions:
        topic = q.get('topic', '未知')
        text = q.get('question_text', '')[:50]
        cnt = q.get('wrong_count', 1)
        last = q.get('last_wrong', '')[:10]
        print(f"  [{q['id']:3d}] {topic:12s} ×{cnt} | {last} | {text}")


def cmd_mastered(args):
    """标记已掌握"""
    if not args:
        print("用法: python main.py mastered <题目ID>")
        return
    
    qid = int(args[0])
    db.mark_mastered(qid)
    print(f"✅ 题目 {qid} 已标记为掌握")


def cmd_batch(args):
    """批量分析"""
    if not args:
        print("用法: python main.py batch <目录路径>")
        return
    
    directory = args[0]
    if not os.path.isdir(directory):
        print(f"❌ 不是有效目录: {directory}")
        return
    
    # 找所有图片
    patterns = ["*.jpg", "*.jpeg", "*.png", "*.webp", "*.bmp"]
    images = []
    for pat in patterns:
        images.extend(glob.glob(os.path.join(directory, pat)))
        images.extend(glob.glob(os.path.join(directory, pat.upper())))
    
    images = sorted(set(images))
    
    if not images:
        print(f"❌ 目录中没有找到图片: {directory}")
        return
    
    print(f"📸 找到 {len(images)} 张图片\n")
    
    total_wrong = 0
    for i, img in enumerate(images, 1):
        print(f"[{i}/{len(images)}] {os.path.basename(img)}")
        try:
            result = analyze_paper(img)
            wrong_count = result.get("exam_info", {}).get("wrong_count", 0)
            total_wrong += wrong_count
            subject = result.get("exam_info", {}).get("subject", "?")
            print(f"         {subject} | 错 {wrong_count} 题")
        except Exception as e:
            print(f"         ❌ 分析失败: {e}")
        print()
    
    print(f"✅ 批量分析完成！共收集 {total_wrong} 道错题")


def cmd_answer(args):
    """为已有复习卷生成答案"""
    if not args:
        print("用法: python main.py answer <PDF路径>")
        return
    
    pdf_path = args[0]
    if not os.path.exists(pdf_path):
        print(f"❌ 文件不存在: {pdf_path}")
        return
    
    generate_answer_sheet(pdf_path)


def cmd_scheduler(args):
    """定时任务模式：检查是否有应复习的错题，有则自动组卷"""
    days = int(args[0]) if args else 7
    questions = db.get_questions_due_for_review(days=days)
    
    if not questions:
        print(f"[{datetime.now()}] ✅ 无需复习")
        return
    
    print(f"[{datetime.now()}] 📝 发现 {len(questions)} 题需要复习，正在组卷...")
    batch_generate_by_subject(days=days)
    print(f"[{datetime.now()}] ✅ 组卷完成")


COMMANDS = {
    "analyze": cmd_analyze,
    "stats": cmd_stats,
    "review": cmd_review,
    "list": cmd_list,
    "mastered": cmd_mastered,
    "batch": cmd_batch,
    "answer": cmd_answer,
    "schedule": cmd_scheduler,
}


def main():
    db.init_db()
    
    if len(sys.argv) < 2:
        print("""
╔══════════════════════════════════════════╗
║     📝 错题收集与智能组卷系统           ║
╚══════════════════════════════════════════╝

用法:
  python main.py analyze <图片路径>       分析一张试卷
  python main.py batch <目录路径>         批量分析目录下所有图片
  python main.py stats [学科]             查看错题统计
  python main.py list [学科]              列出所有错题
  python main.py review [学科] [天数]      生成复习卷PDF
  python main.py answer <PDF路径>         生成答案页
  python main.py mastered <题目ID>        标记已掌握
  python main.py schedule [天数]          定时检查并组卷

示例:
  python main.py analyze ./test_paper.jpg
  python main.py batch ./papers/
  python main.py review 数学 7
  python main.py stats
""")
        return
    
    cmd = sys.argv[1]
    args = sys.argv[2:]
    
    if cmd in COMMANDS:
        try:
            COMMANDS[cmd](args)
        except Exception as e:
            print(f"❌ 执行错误: {e}")
            import traceback
            traceback.print_exc()
    else:
        print(f"❌ 未知命令: {cmd}")
        print(f"可用命令: {', '.join(COMMANDS.keys())}")


if __name__ == "__main__":
    main()
