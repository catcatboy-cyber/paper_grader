"""
错题收集系统 - Web 界面
"""
import os, sys, uuid, json
from datetime import datetime
from flask import Flask, render_template_string, request, jsonify, send_file
from werkzeug.utils import secure_filename

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db
from analyzer import analyze_paper
from extractor import extract_printed_questions, extract_questions_text_only
from config import PDF_OUTPUT_DIR, DB_PATH
from settings_mgr import load_settings, save_settings, DEFAULT_SETTINGS
from cleaner import clean_handwriting

app = Flask(__name__)
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)

# ═══════════════════════════════════════════
# 前端 HTML（内联，单文件部署）
# ═══════════════════════════════════════════
HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>错题收集系统</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f5f7fa;color:#333;min-height:100vh}
.header{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:#fff;padding:16px 30px;display:flex;justify-content:space-between;align-items:center}
.header h1{font-size:20px}
.header .stats{font-size:13px;opacity:.9}
.container{max-width:1100px;margin:0 auto;padding:20px}
.tabs{display:flex;gap:0;margin-bottom:20px;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,.06)}
.tab{flex:1;padding:12px 8px;cursor:pointer;text-align:center;font-size:13px;transition:all .2s;border-bottom:3px solid transparent;background:#fff;color:#666;user-select:none}
.tab:hover{color:#667eea;background:#f8f9ff}
.tab.active{color:#667eea;border-bottom-color:#667eea;font-weight:600;background:#f8f9ff}
.tab-content{display:none}
.tab-content.active{display:block}
.upload-card{background:#fff;border-radius:16px;padding:50px 30px;text-align:center;cursor:pointer;transition:all .3s;border:3px dashed #ddd;margin-bottom:16px}
.upload-card:hover,.upload-card.drag{border-color:#667eea;background:#f8f9ff}
.upload-card .icon{font-size:42px;margin-bottom:8px}
.upload-card .title{font-size:16px;font-weight:600;color:#333;margin-bottom:4px}
.upload-card .hint{font-size:12px;color:#aaa}
.upload-card input{display:none}
.status{display:none;background:#fff;border-radius:16px;padding:24px;margin-bottom:16px;box-shadow:0 2px 8px rgba(0,0,0,.04)}
.status.show{display:flex;align-items:center;justify-content:center;gap:12px;min-height:120px}
.status.done{display:block}
.spinner{width:28px;height:28px;border:3px solid #e0e0e0;border-top-color:#667eea;border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.cards{display:flex;gap:16px;flex-wrap:wrap;margin-bottom:20px}
.card{flex:1;min-width:130px;padding:16px;border-radius:12px;text-align:center}
.card.c-subject{background:#e8f0fe}
.card.c-total{background:#fef7e0}
.card.c-wrong{background:#fce8e6}
.card.c-score{background:#e6f4ea}
.card .label{font-size:11px;color:#888;margin-bottom:4px}
.card .value{font-size:26px;font-weight:700}
.card.c-subject b{color:#1a73e8}
.card.c-wrong b{color:#ea4335}
.card.c-score b{color:#34a853}
.wrong-list h3{font-size:16px;color:#ea4335;margin-bottom:12px}
.wrong-item{background:#fff5f5;border-left:4px solid #ea4335;padding:14px 16px;margin-bottom:10px;border-radius:0 10px 10px 0}
.wrong-item .meta{display:flex;gap:10px;margin-bottom:6px;flex-wrap:wrap}
.wrong-item .tag{font-size:11px;padding:2px 8px;border-radius:10px}
.tag-topic{background:#e8f0fe;color:#1a73e8}
.tag-type{background:#fef7e0;color:#e37400}
.tag-error{background:#fce8e6;color:#ea4335}
.wrong-item .qtext{font-size:14px;margin:6px 0;color:#555}
.wrong-item .answers{display:flex;gap:16px;font-size:13px;margin-top:6px}
.wrong-item .stu{color:#ea4335}
.wrong-item .cor{color:#34a853;font-weight:600}
.wrong-item .why{font-size:12px;color:#999;margin-top:4px;font-style:italic}
.suggestion{background:#e8f5e9;border-radius:10px;padding:14px 18px;margin-top:14px;font-size:13px}
.suggestion strong{color:#2e7d32}
.btn{padding:8px 18px;border:none;border-radius:8px;cursor:pointer;font-size:13px;font-weight:500;transition:all .2s;text-decoration:none;display:inline-block}
.btn-primary{background:#667eea;color:#fff}.btn-primary:hover{background:#5a6fd6}
.btn-outline{background:#fff;color:#667eea;border:1.5px solid #667eea}.btn-outline:hover{background:#f0f2ff}
.btn-green{background:#34a853;color:#fff}
.btn-red{background:#ea4335;color:#fff;font-size:11px;padding:4px 10px}
.btn-sm{font-size:11px;padding:4px 10px}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin:16px 0}
.toast{position:fixed;bottom:24px;right:24px;padding:12px 20px;border-radius:10px;color:#fff;font-size:13px;z-index:999;opacity:0;transition:opacity .3s;pointer-events:none}
.toast.show{opacity:1}
.toast.success{background:#34a853}
.toast.error{background:#ea4335}
.panel{background:#fff;border-radius:16px;padding:24px;margin-bottom:16px;box-shadow:0 2px 8px rgba(0,0,0,.04)}
.panel h3{font-size:16px;margin-bottom:10px}
.panel .desc{font-size:12px;color:#888;margin-bottom:14px}
.panel .row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.panel select{padding:8px 12px;border:1px solid #ddd;border-radius:8px;font-size:13px;min-width:120px}
.panel input[type=number]{width:56px;padding:6px;border:1px solid #ddd;border-radius:6px;text-align:center}
.extract-output{background:#fafafa;border-radius:10px;padding:18px;font-size:14px;line-height:1.8;max-height:480px;overflow-y:auto}
.extract-output .qh{font-weight:700;color:#764ba2;font-size:14px;margin:14px 0 4px}
.extract-output .qb{margin-left:10px;margin-bottom:8px}
.extract-output .qo{margin-left:20px;color:#666;font-size:13px}
.db-table{width:100%;border-collapse:collapse;font-size:13px}
.db-table th{background:#f5f5f5;padding:10px;text-align:left;font-weight:600;font-size:12px}
.db-table td{padding:8px 10px;border-bottom:1px solid #f0f0f0}
.db-table tr:hover td{background:#fafafa}
.empty{text-align:center;padding:50px;color:#ccc}.empty .icon{font-size:42px}
.form-row{margin:8px 0}.form-row label{display:block;font-size:13px;color:#888;margin-bottom:4px}.form-row input{width:100%;padding:8px 10px;border:1px solid #ddd;border-radius:6px;font-size:14px;box-sizing:border-box}.form-row input:focus{outline:none;border-color:#4a90d9}
.modal{position:fixed;top:0;left:0;width:100%;height:100%;z-index:1000;display:flex;align-items:center;justify-content:center}.modal-overlay{position:absolute;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,.5)}.modal-body{position:relative;background:#fff;border-radius:12px;padding:20px;max-width:90vw;max-height:90vh;box-shadow:0 8px 32px rgba(0,0,0,.2)}
.btn-close-x{position:absolute;top:-6px;right:-6px;width:20px;height:20px;border-radius:50%;background:#ea4335;color:#fff;border:none;font-size:12px;cursor:pointer;line-height:18px;text-align:center;padding:0}
.result-msg{font-size:13px;padding:10px;border-radius:8px;margin-top:12px}
.result-msg.success{background:#e8f5e9;color:#2e7d32}
.result-msg.error{background:#fce8e6;color:#c62828}
.result-msg a{color:#667eea;font-weight:600}
.bar-wrap{display:flex;align-items:center;gap:8px;margin:5px 0}
.bar-wrap .bar-label{width:100px;font-size:12px;text-align:right}
.bar-wrap .bar-track{flex:1;height:18px;background:#f0f0f0;border-radius:9px;overflow:hidden}
.bar-wrap .bar-fill{height:100%;background:linear-gradient(90deg,#667eea,#764ba2);border-radius:9px;transition:width .3s}
.bar-wrap .bar-val{font-size:12px;font-weight:600;width:24px}
</style>
</head>
<body>
<div class="header">
  <h1>📝 错题收集系统</h1>
  <div class="stats">待复习: <span id="unmastered">--</span> | 已掌握: <span id="mastered">--</span></div>
</div>

<div class="container">
  <div class="tabs">
    <div class="tab active" onclick="switchTab('upload')">📤 批改试卷</div>
    <div class="tab" onclick="switchTab('extract')">📝 提取题目</div>
    <div class="tab" onclick="switchTab('db')">📋 错题库</div>
    <div class="tab" onclick="switchTab('review')">📄 组卷</div>
    <div class="tab" onclick="switchTab('stats')">📊 统计</div>
    <div class="tab" onclick="switchTab('settings')">⚙ 设置</div>
    <div class="tab" onclick="switchTab('gallery')">🖼 图库</div>
  </div>

  <!-- ═══ 批改 Tab ═══ -->
  <div id="tab-upload" class="tab-content active">
    <div class="upload-card" id="dropZone">
      <div class="icon">📸</div>
      <div class="title">上传试卷 — AI 自动批改</div>
      <div class="hint">点击选择或拖拽图片 | 识别手写答案 → 判断对错 → 记录错题</div>
      <input type="file" id="fileInput" accept="image/*" multiple>
    </div>
    <div id="uploadStatus" class="status"></div>
  </div>

  <!-- ═══ 提取 Tab ═══ -->
  <div id="tab-extract" class="tab-content">
    <div class="upload-card" id="dropZone2">
      <div class="icon">🧹</div>
      <div class="title">上传试卷 — 穿透手写提取纯题目</div>
      <div class="hint">无视所有手写笔迹 | 只输出印刷题目原文 | 自动替换旧题库</div>
      <input type="file" id="extractInput" accept="image/*">
    </div>
    <div id="extractStatus" class="status"></div>
    <div style="text-align:right;margin-top:8px">
      <button class="btn btn-outline btn-sm" style="color:#ea4335;border-color:#ea4335" onclick="if(confirm('确定清空题库？')){fetch('/api/clear-clean',{method:'POST'}).then(function(){E('extractStatus').innerHTML='<div class=\'empty\'><div class=\'icon\'>🧹</div><p>题库已清空，请上传新试卷</p></div>';toast('题库已清空')})}">🗑 手动清空题库</button>
    </div>
  </div>

  <!-- ═══ 错题库 Tab ═══ -->
  <div id="tab-db" class="tab-content">
    <div class="row" style="margin-bottom:14px">
      <select id="dbSubject" onchange="loadDB()"><option value="">全部学科</option></select>
      <button class="btn btn-outline btn-sm" onclick="loadDB()">刷新</button>
    </div>
    <div id="dbContent"></div>
  </div>

  <!-- ═══ 组卷 Tab ═══ -->
  <div id="tab-review" class="tab-content">
    <div class="panel">
      <h3>📝 从提取的干净题目生成试卷</h3>
      <div class="desc">纯文本排版 PDF，清晰无手写</div>
      <div class="row">
        <select id="cleanSubject"><option value="">全部学科</option></select>
        <label style="font-size:13px;color:#666;display:flex;align-items:center;gap:4px;cursor:pointer">
          <input type="checkbox" id="wrongOnly" checked style="width:16px;height:16px;cursor:pointer"> 只生成错题
        </label>
        <button class="btn btn-primary" onclick="generateCleanPDF()">📝 生成试卷 PDF</button>
        <button class="btn btn-outline" onclick="generateImagePDF()">🖼 生成图片版 PDF</button>
      </div>
      <div id="cleanPDFMsg"></div>
    </div>
    <div class="panel">
      <h3>📄 从错题库生成复习卷</h3>
      <div class="desc">基于批改过的错题，针对性复习</div>
      <div class="row">
        <select id="reviewSubject"><option value="">全部学科</option></select>
        <label style="font-size:13px;color:#666">超过 <input type="number" id="reviewDays" value="7" min="1" max="365"> 天未复习</label>
        <button class="btn btn-primary" onclick="generateReviewPDF()">生成复习卷 PDF</button>
      </div>
      <div id="reviewPDFMsg"></div>
    </div>
  </div>

  <!-- ═══ 统计 Tab ═══ -->
  <div id="tab-stats" class="tab-content">
    <div id="statsContent"></div>
  </div>

  <!-- ═══ 设置 Tab ═══ -->
  <div id="tab-settings" class="tab-content">
    <div id="settingsContent"><div class="empty"><div class="icon">⚙</div><p>加载中...</p></div></div>
  </div>

  <!-- ═══ 图库 Tab ═══ -->
  <div id="tab-gallery" class="tab-content">
    <div id="galleryContent"><div class="empty"><div class="icon">🖼</div><p>加载中...</p></div></div>
  </div>

  <!-- ═══ 裁剪弹窗 ═══ -->
  <div id="cropModal" class="modal" style="display:none">
    <div class="modal-overlay" onclick="closeCrop()"></div>
    <div class="modal-body">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
        <h3 style="margin:0">✂ 裁剪题目</h3>
        <button onclick="closeCrop()" style="background:none;border:none;font-size:20px;cursor:pointer">×</button>
      </div>
      <p class="hint" style="margin-bottom:12px">在图上拖拽选择一道题的区域，点「保存」</p>
      <div style="position:relative;overflow:auto;max-height:70vh;background:#f0f0f0;border-radius:8px">
        <canvas id="cropCanvas" style="cursor:crosshair;display:block;max-width:100%"></canvas>
      </div>
      <div style="display:flex;gap:8px;margin-top:12px;justify-content:flex-end">
        <button class="btn btn-outline" onclick="resetCrop()">🔄 重置选区</button>
        <button class="btn btn-primary" onclick="doCrop()">💾 保存裁剪</button>
      </div>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
var E=id=>document.getElementById(id)
function toast(msg,type){
  var t=E('toast');t.textContent=msg;t.className='toast '+(type||'success')+' show'
  setTimeout(function(){t.classList.remove('show')},3000)
}
function esc(s){s=String(s||'');return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}

// === Tabs ===
function switchTab(name){
  var map={upload:'批改',extract:'提取',db:'错题库',review:'组卷',stats:'统计',settings:'设置',gallery:'图库'}
  var tabs=document.querySelectorAll('.tab')
  for(var i=0;i<tabs.length;i++){tabs[i].classList.toggle('active',tabs[i].textContent.indexOf(map[name])>-1)}
  var cs=document.querySelectorAll('.tab-content')
  for(var j=0;j<cs.length;j++){cs[j].classList.remove('active')}
  E('tab-'+name).classList.add('active')
  if(name==='db')loadDB()
  if(name==='stats')loadStats()
  if(name==='settings')loadSettings()
  if(name==='gallery')loadGallery()
  if(name==='review'){loadReviewSubjects();loadCleanSubjects()}
}

// === Upload Zone Setup ===
function setupZone(zoneId, inputId, handler){
  var dz=E(zoneId), inp=E(inputId)
  dz.addEventListener('click',function(e){if(e.target!==inp)inp.click()})
  inp.addEventListener('change',function(){handler(inp.files);inp.value=''})
  dz.addEventListener('dragover',function(e){e.preventDefault();dz.classList.add('drag')})
  dz.addEventListener('dragleave',function(){dz.classList.remove('drag')})
  dz.addEventListener('drop',function(e){e.preventDefault();dz.classList.remove('drag');handler(e.dataTransfer.files)})
}
setupZone('dropZone','fileInput',handleUpload)
setupZone('dropZone2','extractInput',handleExtract)

// === Upload Handler ===
function handleUpload(files){
  if(!files.length)return
  var s=E('uploadStatus');s.className='status show';s.innerHTML='<div class="spinner"></div><span>AI 正在分析试卷...</span>'
  var fd=new FormData()
  for(var i=0;i<files.length;i++)fd.append('files',files[i])
  fetch('/api/upload',{method:'POST',body:fd}).then(function(r){return r.json()}).then(function(d){
    if(d.error)throw new Error(d.error)
    renderUploadResult(d);updateStats();toast('分析完成！')
  }).catch(function(e){
    s.className='status show';s.innerHTML='<div style="color:#ea4335;text-align:center;width:100%">❌ '+e.message+'</div>'
    toast(e.message,'error')
  })
}

function renderUploadResult(d){
  var s=E('uploadStatus'),exam=d.exam_info||{},qs=d.questions||[],wr=[]
  for(var i=0;i<qs.length;i++){if(qs[i].is_wrong)wr.push(qs[i])}
  s.className='status done'
  var h='<div class="cards">'
  h+='<div class="card c-subject"><div class="label">学科</div><div class="value"><b>'+esc(exam.subject||'?')+'</b></div></div>'
  h+='<div class="card c-total"><div class="label">总题数</div><div class="value">'+(exam.total_questions||0)+'</div></div>'
  h+='<div class="card c-wrong"><div class="label">错题</div><div class="value"><b>'+(exam.wrong_count||wr.length)+'</b></div></div>'
  if(exam.score)h+='<div class="card c-score"><div class="label">得分</div><div class="value">'+exam.score+'</div></div>'
  h+='</div>'
  if(wr.length){
    h+='<div class="wrong-list"><h3>❌ 错题 ('+wr.length+'题)</h3>'
    for(var j=0;j<wr.length;j++){
      var q=wr[j]
      h+='<div class="wrong-item">'
      h+='<div class="meta"><span class="tag tag-topic">'+esc(q.topic||'?')+'</span><span class="tag tag-type">'+esc(q.type||'?')+'</span><span class="tag tag-error">'+esc(q.error_type||'?')+'</span></div>'
      h+='<div class="qtext">📖 '+esc((q.printed_text||'').substring(0,120))+'</div>'
      h+='<div class="answers"><span class="stu">❌ '+esc(q.student_answer||'')+'</span><span class="cor">✅ '+esc(q.correct_answer||'')+'</span></div>'
      h+='<div class="why">💡 '+esc(q.error_detail||'')+'</div></div>'
    }
    h+='</div>'
  }else{h+='<div style="text-align:center;padding:20px;color:#34a853;font-size:18px">🎉 全部正确！</div>'}
  if(d.suggestion)h+='<div class="suggestion"><strong>💡 建议：</strong>'+esc(d.suggestion)+'</div>'
  s.innerHTML=h
}

// === Extract Handler ===
function handleExtract(files){
  if(!files.length)return
  var s=E('extractStatus');s.className='status show';s.innerHTML='<div class="spinner"></div><span>AI 正在穿透手写提取纯题目...</span>'
  var fd=new FormData();fd.append('file',files[0])
  fetch('/api/extract',{method:'POST',body:fd}).then(function(r){return r.json()}).then(function(d){
    if(d.error)throw new Error(d.error)
    renderExtractResult(d);toast('提取完成！已入库 '+d.saved_count+' 题')
  }).catch(function(e){
    s.className='status show';s.innerHTML='<div style="color:#ea4335;text-align:center;width:100%">❌ '+e.message+'</div>'
    toast(e.message,'error')
  })
}

function renderExtractResult(d){
  var s=E('extractStatus'),exam=d.exam_info||{},qs=d.questions||[]
  s.className='status done'
  var h='<div class="cards">'
  h+='<div class="card c-subject"><div class="label">学科</div><div class="value"><b>'+esc(exam.subject||'?')+'</b></div></div>'
  h+='<div class="card c-total"><div class="label">提取题目</div><div class="value">'+qs.length+'</div></div>'
  if(d.saved_count)h+='<div class="card c-score"><div class="label">已入库</div><div class="value"><b>'+d.saved_count+'</b></div></div>'
  h+='</div>'
  h+='<div class="actions">'
  h+='<a href="'+d.txt_url+'" download class="btn btn-outline btn-sm">📥 下载 TXT</a>'
  h+='<button class="btn btn-primary btn-sm" onclick="switchTab(\'review\');E(\'cleanSubject\').value=\''+esc(exam.subject||'')+'\'">📄 生成试卷 PDF</button>'
  h+='<button class="btn btn-outline btn-sm" style="color:#ea4335;border-color:#ea4335" onclick="if(confirm(\'确定清除当前题库？\'))fetch(\'/api/clear-clean\',{method:\'POST\'}).then(function(){E(\'extractStatus\').innerHTML=\'<div class="empty"><div class="icon">🧹</div><p>题库已清空</p></div>\'})">🗑 清空题库</button>'
  h+='</div>'
  h+='<div class="extract-output">'
  h+='<p style="font-size:15px;font-weight:700;color:#333">📝 '+esc(exam.exam_name||exam.subject||'试卷')+'</p>'
  h+='<p style="font-size:11px;color:#999;margin-bottom:10px">共提取 '+qs.length+' 道题（手写痕迹已排除）</p>'
  for(var i=0;i<qs.length;i++){
    var q=qs[i]
    h+='<div class="qh">'+(i+1)+'. ['+esc(q.type||'')+'] '+esc(q.topic||'')+'</div>'
    h+='<div class="qb">'+esc(q.printed_text||'')+'</div>'
    if(q.options&&q.options.length){h+='<div class="qo">';for(var j=0;j<q.options.length;j++)h+=esc(q.options[j])+'<br>';h+='</div>'}
  }
  h+='</div>'
  s.innerHTML=h
}

// === DB ===
function loadDB(){
  var s=E('dbSubject').value||''
  fetch('/api/questions?subject='+encodeURIComponent(s)).then(function(r){return r.json()}).then(renderDB)
}
function renderDB(data){
  var el=E('dbContent')
  if(!data.length){el.innerHTML='<div class="empty"><div class="icon">📭</div><p>暂无错题</p></div>';return}
  var h='<table class="db-table"><thead><tr><th>ID</th><th>学科</th><th>知识点</th><th>类型</th><th>题目</th><th>次数</th><th>最近</th><th>操作</th></tr></thead><tbody>'
  for(var i=0;i<data.length;i++){
    var q=data[i]
    h+='<tr><td>'+q.id+'</td><td>'+esc(q.subject)+'</td><td>'+esc(q.topic)+'</td><td>'+esc(q.question_type)+'</td>'
    h+='<td style="max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+esc((q.question_text||'').substring(0,50))+'</td>'
    h+='<td style="color:#ea4335;font-weight:600">'+q.wrong_count+'</td><td style="font-size:11px;color:#999">'+(q.last_wrong||'').substring(0,10)+'</td>'
    h+='<td><button class="btn btn-red btn-sm" onclick="markMastered('+q.id+')">已掌握</button></td></tr>'
  }
  h+='</tbody></table>';el.innerHTML=h
}
function markMastered(id){
  if(!confirm('确定标记此题已掌握？'))return
  fetch('/api/questions/'+id+'/mastered',{method:'POST'}).then(function(r){return r.json()}).then(function(d){toast(d.message);loadDB();updateStats()})
}

// === Review PDF ===
function generateReviewPDF(){
  var s=E('reviewSubject').value,d=E('reviewDays').value,m=E('reviewPDFMsg')
  m.className='result-msg';m.innerHTML='<div class="spinner" style="display:inline-block;vertical-align:middle;margin-right:8px"></div>生成中...'
  fetch('/api/review?subject='+encodeURIComponent(s)+'&days='+d).then(function(r){return r.json()}).then(function(d){
    if(d.error)throw new Error(d.error)
    m.className='result-msg success';m.innerHTML='✅ 已生成！<br><a href="/api/pdf/'+d.filename+'" target="_blank">📥 下载 PDF</a>'
    toast('复习卷已生成')
  }).catch(function(e){m.className='result-msg error';m.innerHTML='❌ '+e.message;toast(e.message,'error')})
}
function generateCleanPDF(){
  var s=E('cleanSubject').value,wrongOnly=E('wrongOnly').checked?'1':'0',m=E('cleanPDFMsg')
  m.className='result-msg';m.innerHTML='<div class="spinner" style="display:inline-block;vertical-align:middle;margin-right:8px"></div>排版中...'
  fetch('/api/review-clean?subject='+encodeURIComponent(s)+'&wrong_only='+wrongOnly).then(function(r){return r.json()}).then(function(d){
    if(d.error)throw new Error(d.error)
    m.className='result-msg success';m.innerHTML='✅ 试卷已生成！<br><a href="/api/pdf/'+d.filename+'" target="_blank">📥 下载 PDF</a>'
    toast('试卷已生成')
  }).catch(function(e){m.className='result-msg error';m.innerHTML='❌ '+e.message;toast(e.message,'error')})
}

function generateImagePDF(){
  var s=E('cleanSubject').value,wrongOnly=E('wrongOnly').checked?'1':'0',m=E('cleanPDFMsg')
  m.className='result-msg';m.innerHTML='<div class="spinner" style="display:inline-block;vertical-align:middle;margin-right:8px"></div>生成图片版中...'
  fetch('/api/review-image?subject='+encodeURIComponent(s)+'&wrong_only='+wrongOnly).then(function(r){return r.json()}).then(function(d){
    if(d.error)throw new Error(d.error)
    m.className='result-msg success';m.innerHTML='✅ 图片版试卷已生成！<br><a href="/api/pdf/'+d.filename+'" target="_blank">📥 下载 PDF</a>'
    toast('图片版试卷已生成')
  }).catch(function(e){m.className='result-msg error';m.innerHTML='❌ '+e.message;toast(e.message,'error')})
}

// === Stats ===
function loadStats(){fetch('/api/stats').then(function(r){return r.json()}).then(renderStats)}
function renderStats(d){
  var el=E('statsContent')
  var h='<div class="cards">'
  h+='<div class="card c-subject"><div class="label">总错题</div><div class="value">'+d.total+'</div></div>'
  h+='<div class="card c-score"><div class="label">已掌握</div><div class="value"><b>'+d.mastered+'</b></div></div>'
  h+='<div class="card c-wrong"><div class="label">待复习</div><div class="value"><b>'+d.unmastered+'</b></div></div>'
  h+='</div>'
  if(d.topics&&d.topics.length){
    h+='<h4 style="margin-bottom:10px">📚 知识点分布</h4>'
    for(var i=0;i<d.topics.length;i++){
      var t=d.topics[i],pct=Math.min(100,t.count*25)
      h+='<div class="bar-wrap"><div class="bar-label">'+esc(t.topic)+'</div><div class="bar-track"><div class="bar-fill" style="width:'+pct+'%"></div></div><div class="bar-val">'+t.count+'</div></div>'
    }
  }
  el.innerHTML=h
}

// === Subjects ===
function loadReviewSubjects(){
  fetch('/api/stats').then(function(r){return r.json()}).then(function(d){
    var opts=['<option value="">全部学科</option>']
    if(d.topics){var seen={};for(var i=0;i<d.topics.length;i++){var t=d.topics[i].topic;if(!seen[t]){seen[t]=1;opts.push('<option>'+esc(t)+'</option>')}}}
    E('reviewSubject').innerHTML=opts.join('');E('dbSubject').innerHTML=opts.join('')
  })
}
function loadCleanSubjects(){
  fetch('/api/clean-subjects').then(function(r){return r.json()}).then(function(d){
    var opts=['<option value="">全部学科</option>']
    for(var i=0;i<d.length;i++)opts.push('<option>'+esc(d[i])+'</option>')
    E('cleanSubject').innerHTML=opts.join('')
  })
}

// === Stats header ===
function updateStats(){
  fetch('/api/stats').then(function(r){return r.json()}).then(function(d){
    E('unmastered').textContent=d.unmastered;E('mastered').textContent=d.mastered
  })
}

// === Settings ===
function loadSettings(){
  var s=E('settingsContent');
  s.innerHTML='<div class="empty"><div class="icon">⚙</div><p>加载中...</p></div>';
  fetch('/api/settings').then(function(r){return r.json()}).then(function(d){
    var h='<div class="card" style="max-width:640px;margin:16px auto">';
    h+='<h3>⚙ 模型设置</h3>';
    h+='<p class="hint">为不同任务配置独立的 AI 模型（留空则使用默认配置）</p>';
    var tasks=[{key:'extraction',label:'试卷识别','emoji':'🧹'},{key:'grading',label:'试卷批改','emoji':'📝'},{key:'generation',label:'试卷生成','emoji':'📄'}];
    for(var i=0;i<tasks.length;i++){
      var t=tasks[i];
      var v=d[t.key]||{};
      h+='<div class="card" style="margin:12px 0;border-left:3px solid #4a90d9">';
      h+='<h4>'+t.emoji+' '+t.label+'</h4>';
      h+='<div class="form-row">';
      h+='<label>API Key</label>';
      h+='<input type="password" id="sk_'+t.key+'" value="'+(v.api_key||'')+'" placeholder="留空使用默认">';
      h+='</div>';
      h+='<div class="form-row">';
      h+='<label>Base URL</label>';
      h+='<input type="text" id="su_'+t.key+'" value="'+(v.base_url||'')+'" placeholder="https://...">';
      h+='</div>';
      h+='<div class="form-row">';
      h+='<label>Model</label>';
      h+='<input type="text" id="sm_'+t.key+'" value="'+(v.model||'')+'" placeholder="model-name">';
      h+='</div>';
      h+='</div>';
    }
    h+='<div style="display:flex;gap:8px;margin-top:12px">';
    h+='<button class="btn btn-primary" onclick="saveSettings()">💾 保存设置</button>';
    h+='<button class="btn btn-outline" onclick="if(confirm(\'恢复默认设置？\')){fetch(\'/api/settings/reset\',{method:\'POST\'}).then(function(r){return r.json()}).then(loadSettings)}">🔄 恢复默认</button>';
    h+='</div>';
    h+='</div>';
    s.innerHTML=h;
  });
}

function saveSettings(){
  var tasks=['extraction','grading','generation'];
  var data={};
  for(var i=0;i<tasks.length;i++){
    var t=tasks[i];
    data[t]={};
    var ak=E('sk_'+t).value.trim();
    if(ak&&ak.indexOf('****')===-1)data[t].api_key=ak;
    var bu=E('su_'+t).value.trim();
    if(bu)data[t].base_url=bu;
    var md=E('sm_'+t).value.trim();
    if(md)data[t].model=md;
  }
  fetch('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
    .then(function(r){return r.json()}).then(function(){toast('设置已保存')});
}

function loadGallery(){
  fetch('/api/gallery').then(function(r){return r.json()}).then(function(images){
    var s=E('galleryContent');
    if(!images||!images.length){s.innerHTML='<div class="empty"><div class="icon">🖼</div><p>还没有上传过图片</p></div>';return}
    var h='';
    for(var i=0;i<images.length;i++){
      var img=images[i];
      h+='<div class="card" style="margin:12px 0">';
      h+='<div style="display:flex;gap:16px;align-items:flex-start">';
      h+='<div style="flex:0 0 200px"><img src="'+img.url+'" style="width:100%;border-radius:6px;border:1px solid #ddd"></div>';
      h+='<div style="flex:1">';
      h+='<div style="font-size:12px;color:#888">'+img.time+' | '+img.name+'</div>';
      // Cropped images
      if(img.crops&&img.crops.length){
        h+='<div style="margin-top:8px">';
        h+='<div style="font-size:12px;color:#888;margin-bottom:4px">裁剪题目：</div>';
        h+='<div style="display:flex;gap:6px;flex-wrap:wrap">';
        for(var j=0;j<img.crops.length;j++){
          var cp=img.crops[j];
          var cfname=cp.split('/').pop();
          h+='<div style="position:relative;text-align:center;border:1px solid #eee;border-radius:6px;padding:4px;background:#fafafa">';
          h+='<img src="'+cp+'" style="max-width:140px;max-height:110px;border-radius:4px">';
          h+='<div style="margin-top:3px;display:flex;gap:4px;justify-content:center">';
          h+='<button class="btn btn-outline btn-sm" style="font-size:11px;padding:2px 6px" onclick="cleanCrop(\''+cfname+'\')">🧹 清除手写</button>';
          h+='<button class="btn-close-x" onclick="deleteCrop(\''+img.filename+'\','+j+')" title="删除">×</button>';
          h+='</div></div>';
        }
        h+='</div></div>';
      }
      h+='<div style="margin-top:8px;display:flex;gap:6px">';
      h+='<button class="btn btn-outline btn-sm" onclick="openCrop(\''+img.filename+'\',\''+img.url+'\')">✂ 裁剪题目</button>';
      h+='<button class="btn btn-outline btn-sm" onclick="cleanImage(\''+img.filename+'\')">🧹 清除全图手写</button>';
      h+='</div>';
      h+='</div></div></div>';
    }
    // Global action: generate PDF from all crops
    h+='<div style="text-align:center;margin:20px 0">';
    h+='<button class="btn btn-primary" style="font-size:16px;padding:12px 32px" onclick="generateImagePDF()">📄 用裁剪图组卷</button>';
    h+='<div style="font-size:12px;color:#888;margin-top:4px">将所有裁剪的题目图片合成一份 PDF 试卷</div>';
    h+='<div id="cleanPDFMsg"></div>';
    h+='</div>';
    s.innerHTML=h;
  });
}

function cleanCrop(fname){
  var btn=event.target;btn.disabled=true;btn.textContent='清洗...';
  fetch('/api/clean/'+encodeURIComponent(fname)+'?inplace=1',{method:'POST'}).then(function(r){return r.json()}).then(function(d){
    if(d.error){toast(d.error,'error');btn.disabled=false;btn.textContent='🧹 清除手写';return}
    toast('清洗完成')
    loadGallery()
  });
}

function cleanImage(fname){
  var btn=event.target;btn.disabled=true;btn.textContent='清洗中...';
  fetch('/api/clean/'+encodeURIComponent(fname),{method:'POST'}).then(function(r){return r.json()}).then(function(d){
    if(d.error){toast(d.error,'error');btn.disabled=false;btn.textContent='🧹 清除手写';return}
    toast('清洗完成');
    loadGallery();
  });
}

var cropState={fname:null,img:null,x1:0,y1:0,x2:0,y2:0,dragging:false}

function openCrop(fname,url){
  cropState.fname=fname
  cropState.img=new Image()
  cropState.img.onload=function(){
    var c=E('cropCanvas'),w=cropState.img.width,h=cropState.img.height
    c.width=w;c.height=h
    var ctx=c.getContext('2d')
    ctx.drawImage(cropState.img,0,0)
    E('cropModal').style.display='flex'
    cropState.x1=cropState.y1=cropState.x2=cropState.y2=0
  }
  cropState.img.src=url
}

function closeCrop(){E('cropModal').style.display='none';cropState.fname=null}

function resetCrop(){
  cropState.x1=cropState.y1=cropState.x2=cropState.y2=0
  var c=E('cropCanvas'),ctx=c.getContext('2d')
  ctx.drawImage(cropState.img,0,0)
}

function doCrop(){
  var x1=cropState.x1,y1=cropState.y1,x2=cropState.x2,y2=cropState.y2
  if(x1===x2||y1===y2){toast('请先在图上拖拽选区','error');return}
  var x=Math.min(x1,x2),y=Math.min(y1,y2),w=Math.abs(x2-x1),h=Math.abs(y2-y1)
  if(w<20||h<20){toast('选区太小','error');return}
  // Scale coordinates relative to image
  var c=E('cropCanvas')
  var scaleX=cropState.img.width/c.width,scaleY=cropState.img.height/c.height
  var sx=Math.round(x*scaleX),sy=Math.round(y*scaleY),sw=Math.round(w*scaleX),sh=Math.round(h*scaleY)
  
  fetch('/api/crop',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({filename:cropState.fname,x:sx,y:sy,w:sw,h:sh})})
    .then(function(r){return r.json()}).then(function(d){
      if(d.error){toast(d.error,'error');return}
      toast('题目已裁剪')
      closeCrop()
      loadGallery()
    })
}

function deleteCrop(fname,idx){
  if(!confirm('删除这个裁剪？'))return
  fetch('/api/crop-delete',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({filename:fname,index:idx})})
    .then(function(r){return r.json()}).then(function(d){loadGallery()})
}

// Canvas crop events
E('cropCanvas').addEventListener('mousedown',function(e){
  var r=this.getBoundingClientRect()
  cropState.x1=e.clientX-r.left;cropState.y1=e.clientY-r.top
  cropState.dragging=true
})
E('cropCanvas').addEventListener('mousemove',function(e){
  if(!cropState.dragging)return
  var r=this.getBoundingClientRect()
  var x=e.clientX-r.left,y=e.clientY-r.top
  var ctx=this.getContext('2d')
  ctx.drawImage(cropState.img,0,0)
  ctx.strokeStyle='#ff4444';ctx.lineWidth=2;ctx.setLineDash([6,4])
  ctx.strokeRect(cropState.x1,cropState.y1,x-cropState.x1,y-cropState.y1)
  ctx.setLineDash([])
})
E('cropCanvas').addEventListener('mouseup',function(e){
  cropState.dragging=false
  var r=this.getBoundingClientRect()
  cropState.x2=e.clientX-r.left;cropState.y2=e.clientY-r.top
})

window.onload=function(){updateStats();loadReviewSubjects();loadCleanSubjects()}
</script>
</body>
</html>"""

# ═══════════════════════════════════════════
# API 路由
# ═══════════════════════════════════════════

@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/api/upload", methods=["POST"])
def api_upload():
    if "files" not in request.files:
        return jsonify({"error": "没有选择文件"}), 400
    files = request.files.getlist("files")
    if not files or not files[0].filename:
        return jsonify({"error": "空文件"}), 400
    results = []
    for f in files:
        if not f.filename: continue
        fname = f"{uuid.uuid4().hex}_{secure_filename(f.filename)}"
        path = os.path.join(UPLOAD_DIR, fname)
        f.save(path)
        try:
            results.append(analyze_paper(path))
        except Exception as e:
            results.append({"error": str(e)})
    return jsonify(results[0] if len(results) == 1 else results)


@app.route("/api/extract", methods=["POST"])
def api_extract():
    if "file" not in request.files:
        return jsonify({"error": "没有选择文件"}), 400
    f = request.files["file"]
    if not f.filename: return jsonify({"error": "空文件"}), 400
    
    # 清除上次提取的旧题目，避免新旧混在一起
    db.clear_clean_questions()
    
    fname = f"{uuid.uuid4().hex}_{secure_filename(f.filename)}"
    path = os.path.join(UPLOAD_DIR, fname)
    f.save(path)
    try:
        data = extract_printed_questions(path)
        text = extract_questions_text_only(path)
        exam_info = data.get("exam_info", {})
        questions = data.get("questions", [])
        saved_ids = db.save_clean_questions(exam_info, questions, source_image=path)
        txt_name = fname.rsplit(".", 1)[0] + "_questions.txt"
        txt_path = os.path.join(UPLOAD_DIR, txt_name)
        with open(txt_path, "w", encoding="utf-8") as fout:
            fout.write(text)
        data["text"] = text
        data["txt_url"] = f"/api/cleaned/{txt_name}"
        data["saved_count"] = len(saved_ids)
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/questions")
def api_questions():
    subject = request.args.get("subject", "")
    return jsonify(db.get_wrong_questions(subject=subject or None, limit=200))


@app.route("/api/questions/<int:qid>/mastered", methods=["POST"])
def api_mastered(qid):
    db.mark_mastered(qid)
    return jsonify({"message": "已标记为掌握", "id": qid})


@app.route("/api/stats")
def api_stats():
    return jsonify(db.get_stats())


@app.route("/api/review")
def api_review():
    subject = request.args.get("subject") or None
    days = int(request.args.get("days", 7))
    from pdf_gen import generate_review_pdf
    path = generate_review_pdf(subject=subject, days_since_last=days)
    if not path:
        return jsonify({"error": "没有需要复习的错题"})
    return jsonify({"filename": os.path.basename(path)})


@app.route("/api/review-clean")
def api_review_clean():
    subject = request.args.get("subject") or None
    wrong_only = request.args.get("wrong_only", "1") == "1"
    from pdf_gen import generate_clean_question_pdf
    path = generate_clean_question_pdf(subject=subject, wrong_only=wrong_only)
    if not path:
        return jsonify({"error": "没有可用的题目"})
    return jsonify({"filename": os.path.basename(path)})


@app.route("/api/review-image")
def api_review_image():
    """Generate image-based PDF using cropped question images"""
    from pdf_gen import generate_image_question_pdf
    subject = request.args.get("subject") or None
    
    # Collect cropped images from uploads directory
    import glob
    image_paths = []
    for fname in sorted(os.listdir(UPLOAD_DIR)):
        if '_crop_' in fname and fname.lower().endswith(('.jpg','.jpeg','.png','.webp')):
            image_paths.append(os.path.join(UPLOAD_DIR, fname))
    
    if not image_paths:
        return jsonify({"error": "请先去图库裁剪题目（✂ 裁剪题目）"})
    
    path = generate_image_question_pdf(image_paths, subject=subject)
    return jsonify({"filename": os.path.basename(path)})


@app.route("/api/clean-subjects")
def api_clean_subjects():
    return jsonify(db.get_clean_subjects())


@app.route("/api/clear-clean", methods=["POST"])
def api_clear_clean():
    db.clear_clean_questions()
    return jsonify({"message": "题库已清空"})


@app.route("/api/settings", methods=["GET", "POST"])
def api_settings():
    if request.method == "POST":
        data = request.get_json()
        save_settings(data)
        return jsonify({"message": "ok"})
    else:
        # Hide api_key for security
        settings = load_settings()
        for task in settings:
            masked = settings[task].get("api_key", "")
            if masked:
                settings[task]["api_key"] = masked[:8] + "****" if len(masked) > 8 else ""
        return jsonify(settings)


@app.route("/api/settings/reset", methods=["POST"])
def api_settings_reset():
    save_settings({})
    return jsonify(load_settings())


@app.route("/api/cleaned/<filename>")
def serve_cleaned(filename):
    path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(path):
        return "Not found", 404
    mt = "text/plain; charset=utf-8" if filename.endswith(".txt") else "image/jpeg"
    return send_file(path, mimetype=mt)


@app.route("/api/pdf/<filename>")
def serve_pdf(filename):
    path = os.path.join(PDF_OUTPUT_DIR, filename)
    if not os.path.exists(path):
        return "Not found", 404
    return send_file(path, mimetype="application/pdf")


@app.route("/api/gallery")
def api_gallery():
    """列出所有上传的图片"""
    images = []
    for fname in sorted(os.listdir(UPLOAD_DIR), reverse=True):
        if not fname.lower().endswith(('.jpg','.jpeg','.png','.webp','.bmp')):
            continue
        fpath = os.path.join(UPLOAD_DIR, fname)
        # Skip txt and cleaned images, and crop sub-images
        if '_cleaned' in fname or fname.endswith('.txt') or '_crop_' in fname:
            continue
        stat = os.stat(fpath)
        display_name = fname.split('_', 1)[-1] if '_' in fname else fname
        # Find crop images for this original
        base = fname.rsplit('.', 1)[0]
        crops = []
        crop_pattern = f"{base}_crop_"
        for cf in sorted(os.listdir(UPLOAD_DIR)):
            if cf.startswith(crop_pattern) and cf.lower().endswith(('.jpg','.jpeg','.png','.webp')):
                crops.append(f"/api/cleaned/{cf}")
        images.append({
            "filename": fname,
            "name": display_name[:50],
            "url": f"/api/cleaned/{fname}",
            "crops": crops,
            "time": datetime.fromtimestamp(stat.st_mtime).strftime("%m-%d %H:%M"),
            "size": stat.st_size,
        })
        if len(images) >= 50:
            break
    return jsonify(images)


@app.route("/api/clean/<filename>", methods=["POST"])
def api_clean(filename):
    """清除图片中的手写痕迹"""
    fpath = os.path.join(UPLOAD_DIR, secure_filename(filename))
    if not os.path.exists(fpath):
        return jsonify({"error": "文件不存在"}), 404
    try:
        inplace = request.args.get("inplace", "0") == "1"
        cleaned_path = clean_handwriting(fpath)
        if inplace:
            # Replace original with cleaned version
            import shutil
            shutil.move(cleaned_path, fpath)
            cleaned_path = fpath
        return jsonify({"cleaned": True, "path": cleaned_path})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/crop", methods=["POST"])
def api_crop():
    """裁剪图片指定区域"""
    data = request.get_json()
    fname = secure_filename(data.get("filename", ""))
    fpath = os.path.join(UPLOAD_DIR, fname)
    if not os.path.exists(fpath):
        return jsonify({"error": "文件不存在"}), 404
    try:
        x, y, w, h = data["x"], data["y"], data["w"], data["h"]
        from PIL import Image as PILImage
        img = PILImage.open(fpath)
        cropped = img.crop((x, y, x + w, y + h))
        base = fname.rsplit(".", 1)[0]
        # Find next crop index
        import glob
        existing = glob.glob(os.path.join(UPLOAD_DIR, f"{base}_crop_*.jpg"))
        idx = len(existing) + 1
        crop_name = f"{base}_crop_{idx}.jpg"
        crop_path = os.path.join(UPLOAD_DIR, crop_name)
        cropped.save(crop_path, "JPEG", quality=95)
        return jsonify({"crop": crop_name, "url": f"/api/cleaned/{crop_name}"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/crop-delete", methods=["POST"])
def api_crop_delete():
    """删除指定裁剪图片"""
    data = request.get_json()
    fname = secure_filename(data.get("filename", ""))
    idx = data.get("index", 0)
    base = fname.rsplit(".", 1)[0] if "." in fname else fname
    # Find all crops for this file and delete the one at index
    import glob
    crops = sorted(glob.glob(os.path.join(UPLOAD_DIR, f"{base}_crop_*.jpg")))
    if 0 <= idx < len(crops):
        os.remove(crops[idx])
        return jsonify({"deleted": True})
    return jsonify({"error": "找不到该裁剪"}), 404


if __name__ == "__main__":
    db.init_db()
    print(f"\n  错题系统: http://127.0.0.1:5050\n")
    app.run(host="0.0.0.0", port=5050, debug=False)
