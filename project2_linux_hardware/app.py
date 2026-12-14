import os, re, subprocess
from typing import Optional
import requests
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

OLLAMA_MODEL=os.getenv("OLLAMA_MODEL","")
OLLAMA_URL=os.getenv("OLLAMA_URL","http://localhost:11434/api/generate")
app=FastAPI(title="Linux Hardware Assistant",version="1.0")
TOOLS={
 "cpu":["lscpu"],
 "memory":["free","-h"],
 "storage":["lsblk","-o","NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT,ROTA,TRAN"],
 "pci":["lspci"],
 "kernel":["uname","-a"],
}
KEYWORDS={
 "cpu":("cpu","processor","core","thread"),
 "memory":("ram","memory"),
 "storage":("disk","ssd","nvme","storage","drive"),
 "pci":("gpu","graphics","nvidia","amd","device","pci"),
 "kernel":("kernel","linux","operating system","os","system version"),
}
def collect(topic:str):
    if topic not in TOOLS: return {"topic":topic,"available":False,"output":"","error":"Unsupported topic"}
    try:
        result=subprocess.run(TOOLS[topic],capture_output=True,text=True,timeout=8,check=False,shell=False)
        if result.returncode:
            return {"topic":topic,"available":False,"output":"","error":(result.stderr or "Command unavailable").strip()[:500]}
        return {"topic":topic,"available":True,"output":result.stdout[:12000],"error":None}
    except FileNotFoundError:
        return {"topic":topic,"available":False,"output":"","error":f"Required command '{TOOLS[topic][0]}' is not installed"}
    except subprocess.TimeoutExpired:
        return {"topic":topic,"available":False,"output":"","error":"Inspection command timed out"}
def detect_topics(question:str):
    q=question.lower()
    found=[topic for topic,words in KEYWORDS.items() if any(re.search(r"\b"+re.escape(w)+r"\b",q) for w in words)]
    return found or ["cpu","memory","storage","pci","kernel"]
def answer_from_evidence(question, evidence):
    usable=[f"{e['topic'].upper()}:\n{e['output']}" for e in evidence if e["available"]]
    unavailable=[f"{e['topic']}: {e['error']}" for e in evidence if not e["available"]]
    if OLLAMA_MODEL and usable:
        prompt=("Answer using ONLY the collected Linux evidence. Do not guess missing specifications. "
                "If a fact is absent, say it is unavailable.\n\nQuestion: "+question+"\n\nEvidence:\n"+"\n\n".join(usable))
        try:
            r=requests.post(OLLAMA_URL,json={"model":OLLAMA_MODEL,"prompt":prompt,"stream":False},timeout=25)
            r.raise_for_status()
            generated=r.json().get("response","").strip()
            if generated: return generated
        except Exception: pass
    parts=["Collected read-only Linux hardware evidence:"]
    for e in evidence:
        parts.append(f"\n[{e['topic'].upper()}]")
        parts.append(e["output"].strip() if e["available"] else f"Unavailable: {e['error']}")
    parts.append("\nNote: WSL2 is virtualized and may hide physical motherboard, RAM-slot, maximum-RAM and GPU details. No missing values are guessed.")
    if unavailable: parts.append("\nUnavailable tools: "+", ".join(unavailable))
    return "\n".join(parts)

class AskIn(BaseModel):
    question:str=Field(min_length=3,max_length=1000)

@app.get("/",response_class=HTMLResponse)
def home(): return HTML
@app.get("/api/health")
def health(): return {"status":"ok","available_tools":list(TOOLS.keys()),"environment":"Linux recommended (WSL2 supported)"}
@app.get("/api/hardware/{topic}")
def hardware(topic:str):
    if topic not in TOOLS: return {"topic":topic,"available":False,"error":"Unsupported topic","allowed_topics":list(TOOLS)}
    return collect(topic)
@app.post("/api/ask")
def ask(body:AskIn):
    topics=detect_topics(body.question)
    evidence=[collect(t) for t in topics]
    return {"question":body.question,"topics_checked":topics,"evidence":evidence,"answer":answer_from_evidence(body.question,evidence),"ollama_used":bool(OLLAMA_MODEL)}

HTML="""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Linux Hardware Assistant</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6fb;color:#182033;font:15px system-ui}header{background:#172554;color:white;padding:24px max(5%,calc((100% - 1000px)/2))}main{max-width:1000px;margin:26px auto;padding:0 16px}.panel{background:white;border-radius:14px;padding:20px;box-shadow:0 4px 18px #17255412}textarea,button{width:100%;font:inherit;border-radius:9px;padding:12px;margin-top:10px}textarea{border:1px solid #cbd5e1;min-height:110px}button{border:0;background:#1d4ed8;color:white;cursor:pointer;font-weight:600}.result{white-space:pre-wrap;overflow-wrap:anywhere;background:#0f172a;color:#e2e8f0;border-radius:10px;padding:16px;margin-top:16px}.muted{color:#64748b;font-size:13px}</style></head><body><header><h1>Linux Hardware Assistant</h1><div>Evidence-based answers from fixed, read-only Linux inspection tools</div></header><main><section class="panel"><h2>Ask about your hardware</h2><p class="muted">Examples: How much RAM is available? What CPU and cores do I have? Show SSD and GPU information.</p><textarea id="question" placeholder="Ask a hardware question..."></textarea><button id="ask">Inspect and answer</button><div id="status" class="muted"></div><div id="result" class="result" hidden></div></section></main><script>
const btn=document.getElementById('ask');btn.addEventListener('click',async()=>{const q=document.getElementById('question').value.trim();if(q.length<3){alert('Please enter a question (at least 3 characters).');return}btn.disabled=true;document.getElementById('status').textContent='Collecting hardware evidence...';try{const r=await fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q})});const d=await r.json();if(!r.ok)throw Error(d.detail||'Request failed');const out=document.getElementById('result');out.hidden=false;out.textContent=d.answer;document.getElementById('status').textContent='Checked: '+d.topics_checked.join(', ')}catch(e){document.getElementById('status').textContent='Error: '+e.message}finally{btn.disabled=false}});
</script></body></html>"""
