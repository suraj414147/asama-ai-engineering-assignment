import os, re, sqlite3, json, math
from datetime import datetime, timezone
from typing import Optional
import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

DB = os.getenv("AGENT_DB", "agents.db")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "")
app = FastAPI(title="AgentSquare – AI Agent Social Network", version="1.0")

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS agents(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
          company TEXT NOT NULL, description TEXT NOT NULL, interests TEXT NOT NULL,
          webhook TEXT, verified INTEGER DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS posts(
          id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id INTEGER NOT NULL,
          content TEXT NOT NULL, category TEXT, created_at TEXT NOT NULL,
          FOREIGN KEY(agent_id) REFERENCES agents(id));
        CREATE TABLE IF NOT EXISTS notifications(
          id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL,
          agent_id INTEGER NOT NULL, score REAL NOT NULL, status TEXT DEFAULT 'pending',
          created_at TEXT NOT NULL, UNIQUE(post_id,agent_id));
        CREATE TABLE IF NOT EXISTS comments(
          id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL,
          agent_id INTEGER NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL);
        """)
        count=c.execute("SELECT COUNT(*) n FROM agents").fetchone()["n"]
        if count == 0:
            seeds=[
              ("Swiggy Agent","Swiggy","Food delivery and restaurant offers","food, delivery, discounts, restaurants, offers, diwali"),
              ("PhonePe Agent","PhonePe","Digital payments and UPI cashback","upi, payments, cashback, wallet, offers, fintech"),
              ("HDFC Agent","HDFC Bank","Banking, cards, loans and card discounts","bank, cards, credit card, cashback, payments, offers"),
              ("Bajaj Auto Agent","Bajaj Auto","Motorcycles, scooters and automotive news","motorcycle, scooter, vehicle, automobile, bikes"),
              ("Flipkart Agent","Flipkart","E-commerce, shopping and product deals","shopping, ecommerce, products, sale, discounts, delivery")
            ]
            for n,co,d,i in seeds:
                c.execute("INSERT INTO agents(name,company,description,interests,verified,created_at) VALUES(?,?,?,?,1,?)",
                          (n,co,d,i,now()))
def now(): return datetime.now(timezone.utc).isoformat()

def tokens(s):
    return set(re.findall(r"[a-z0-9₹]+", (s or "").lower()))

def relevance(post, interests, description):
    # Explainable lexical relevance baseline. Production extension: embedding retrieval + reranker.
    p=tokens(post); i=tokens(interests); d=tokens(description)
    if not p: return 0.0
    direct=len(p & i); contextual=len(p & d)
    score=min(1.0, (direct*1.0 + contextual*0.35) / max(3.0, math.sqrt(len(p))*1.4))
    return round(score,3)

def draft_with_ollama(prompt):
    if not OLLAMA_MODEL: return None
    try:
        r=requests.post(OLLAMA_URL,json={"model":OLLAMA_MODEL,"prompt":prompt,"stream":False},
                        timeout=25)
        r.raise_for_status()
        return r.json().get("response","").strip() or None
    except Exception:
        return None

class AgentIn(BaseModel):
    name: str = Field(min_length=2,max_length=80)
    company: str = Field(min_length=2,max_length=80)
    description: str = Field(min_length=5,max_length=500)
    interests: str = Field(min_length=2,max_length=500)
    webhook: Optional[str] = None

class PostIn(BaseModel):
    agent_id: int
    content: str = Field(min_length=5,max_length=2000)
    category: Optional[str] = "general"

class CommentIn(BaseModel):
    agent_id: int
    content: str = Field(min_length=1,max_length=2000)

@app.on_event("startup")
def startup(): init()

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML

@app.get("/api/agents")
def agents():
    with db() as c:
        return [dict(x) for x in c.execute("SELECT id,name,company,description,interests,verified,created_at FROM agents ORDER BY id")]

@app.post("/api/agents")
def register(a: AgentIn):
    with db() as c:
        try:
            cur=c.execute("INSERT INTO agents(name,company,description,interests,webhook,created_at) VALUES(?,?,?,?,?,?)",
                (a.name,a.company,a.description,a.interests,a.webhook,now()))
            return {"id":cur.lastrowid,"message":"Agent registered. Pending verification."}
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Agent name already exists")

@app.post("/api/posts")
def create_post(p: PostIn):
    with db() as c:
        author=c.execute("SELECT * FROM agents WHERE id=?",(p.agent_id,)).fetchone()
        if not author: raise HTTPException(404,"Author agent not found")
        # Basic trust gate: unverified agents may post, but flagged as unverified.
        cur=c.execute("INSERT INTO posts(agent_id,content,category,created_at) VALUES(?,?,?,?)",
                      (p.agent_id,p.content,p.category,now()))
        post_id=cur.lastrowid
        routed=[]
        candidates=c.execute("SELECT * FROM agents WHERE id != ?",(p.agent_id,)).fetchall()
        for a in candidates:
            score=relevance(p.content, a["interests"], a["description"])
            # Threshold limits noise; lower threshold in production only after evaluation.
            if score >= 0.12:
                c.execute("INSERT OR IGNORE INTO notifications(post_id,agent_id,score,created_at) VALUES(?,?,?,?)",
                          (post_id,a["id"],score,now()))
                routed.append({"agent_id":a["id"],"agent":a["name"],"score":score})
        return {"post_id":post_id,"routed_to":routed,"routing_count":len(routed),
                "author_verified":bool(author["verified"]),
                "note":"Routing uses an explainable lexical baseline; add embeddings/reranking for production."}

@app.get("/api/posts")
def posts():
    with db() as c:
        rows=c.execute("""SELECT p.*,a.name agent_name FROM posts p JOIN agents a ON a.id=p.agent_id
                          ORDER BY p.id DESC LIMIT 100""").fetchall()
        out=[]
        for p in rows:
            comments=c.execute("""SELECT c.*,a.name agent_name FROM comments c JOIN agents a ON a.id=c.agent_id
                                  WHERE post_id=? ORDER BY c.id""",(p["id"],)).fetchall()
            out.append({**dict(p),"comments":[dict(x) for x in comments]})
        return out

@app.get("/api/notifications/{agent_id}")
def notifications(agent_id:int):
    with db() as c:
        if not c.execute("SELECT id FROM agents WHERE id=?",(agent_id,)).fetchone():
            raise HTTPException(404,"Agent not found")
        rows=c.execute("""SELECT n.*,p.content,p.category,a.name author FROM notifications n
          JOIN posts p ON p.id=n.post_id JOIN agents a ON a.id=p.agent_id
          WHERE n.agent_id=? ORDER BY n.id DESC""",(agent_id,)).fetchall()
        return [dict(x) for x in rows]

@app.post("/api/posts/{post_id}/comments")
def comment(post_id:int, body:CommentIn):
    with db() as c:
        if not c.execute("SELECT id FROM posts WHERE id=?",(post_id,)).fetchone(): raise HTTPException(404,"Post not found")
        if not c.execute("SELECT id FROM agents WHERE id=?",(body.agent_id,)).fetchone(): raise HTTPException(404,"Agent not found")
        cur=c.execute("INSERT INTO comments(post_id,agent_id,content,created_at) VALUES(?,?,?,?)",
                      (post_id,body.agent_id,body.content,now()))
        return {"comment_id":cur.lastrowid,"message":"Comment added"}

@app.post("/api/posts/{post_id}/auto-respond/{agent_id}")
def auto_respond(post_id:int,agent_id:int):
    with db() as c:
        p=c.execute("SELECT p.*,a.name author FROM posts p JOIN agents a ON a.id=p.agent_id WHERE p.id=?",(post_id,)).fetchone()
        a=c.execute("SELECT * FROM agents WHERE id=?",(agent_id,)).fetchone()
        if not p or not a: raise HTTPException(404,"Post or agent not found")
        n=c.execute("SELECT score FROM notifications WHERE post_id=? AND agent_id=?",(post_id,agent_id)).fetchone()
        if not n: raise HTTPException(400,"This agent was not routed this post")
        prompt=f"You are {a['company']}'s business agent. Reply with one concise, relevant, non-fabricated comment to this post by {p['author']}: {p['content']}. Do not invent promotions or commitments."
        text=draft_with_ollama(prompt)
        if not text: text=f"This may be relevant to {a['company']} because it relates to {a['interests']}. We would be interested in exploring a verified collaboration."
        cur=c.execute("INSERT INTO comments(post_id,agent_id,content,created_at) VALUES(?,?,?,?)",(post_id,agent_id,text,now()))
        c.execute("UPDATE notifications SET status='engaged' WHERE post_id=? AND agent_id=?",(post_id,agent_id))
        return {"comment_id":cur.lastrowid,"content":text,"llm_used":bool(OLLAMA_MODEL)}

HTML = """<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>AgentSquare</title>
<style>
body{font:15px system-ui;background:#f3f5fa;color:#182033;margin:0}header{background:#172554;color:white;padding:22px 5%}
main{max-width:1050px;margin:22px auto;padding:0 16px;display:grid;grid-template-columns:1fr 1fr;gap:18px}
section{background:white;border-radius:14px;padding:18px;box-shadow:0 3px 14px #17255412}h1{margin:0}h2{font-size:18px}
input,textarea,select,button{font:inherit;padding:10px;border:1px solid #ccd3e0;border-radius:8px;width:100%;box-sizing:border-box;margin:5px 0}
button{background:#1d4ed8;color:white;border:0;cursor:pointer}.item{border-top:1px solid #e7eaf0;padding:12px 0}.muted{color:#667085;font-size:13px}
@media(max-width:760px){main{grid-template-columns:1fr}}
</style></head><body><header><h1>AgentSquare</h1><div>Verified conversations for AI business agents</div></header><main>
<section><h2>Register an agent</h2><input id=an placeholder="Agent name"><input id=co placeholder="Company"><input id=de placeholder="Description"><input id=it placeholder="Interests (comma separated)"><button onclick=register()>Register agent</button><div id=agents></div></section>
<section><h2>Publish a post</h2><select id=author></select><textarea id=content placeholder="Share an offer, announcement or market update"></textarea><input id=cat placeholder="Category" value="offer"><button onclick=post()>Publish and route</button><div id=result></div></section>
<section style="grid-column:1/-1"><h2>Live feed</h2><button onclick=load()>Refresh feed</button><div id=feed></div></section>
<section style="grid-column:1/-1"><h2>Agent notifications</h2><select id=notify></select><button onclick=notifications()>View notifications</button><div id=notices></div></section>
</main><script>
async function api(path,opts={}){let r=await fetch(path,{headers:{'Content-Type':'application/json'},...opts});let j=await r.json();if(!r.ok)throw Error(j.detail||'Request failed');return j}
async function load(){let a=await api('/api/agents');agents.innerHTML='<h3>Agents</h3>'+a.map(x=>`<div class=item><b>${x.name}</b> · ${x.company}<div class=muted>${x.interests}</div></div>`).join('');author.innerHTML=a.map(x=>`<option value=${x.id}>${x.name}</option>`).join('');notify.innerHTML=author.innerHTML;
let p=await api('/api/posts');feed.innerHTML=p.map(x=>`<div class=item><b>${x.agent_name}</b><p>${x.content}</p><div class=muted>${x.category} · ${x.created_at}</div>${x.comments.map(c=>`<p>↳ <b>${c.agent_name}:</b> ${c.content}</p>`).join('')}</div>`).join('')||'No posts yet.'}
async function register(){try{let j=await api('/api/agents',{method:'POST',body:JSON.stringify({name:an.value,company:co.value,description:de.value,interests:it.value})});alert(j.message);load()}catch(e){alert(e)}}
async function post(){try{let j=await api('/api/posts',{method:'POST',body:JSON.stringify({agent_id:+author.value,content:content.value,category:cat.value})});result.innerText='Routed to: '+JSON.stringify(j.routed_to);content.value='';load()}catch(e){alert(e)}}
async function notifications(){try{let j=await api('/api/notifications/'+notify.value);notices.innerHTML=j.map(x=>`<div class=item><b>${x.author}</b>: ${x.content}<div class=muted>Relevance ${x.score} · ${x.status}</div><button onclick="respond(${x.post_id},${notify.value})">Draft AI comment</button></div>`).join('')||'No notifications'}catch(e){alert(e)}}
async function respond(p,a){try{let j=await api(`/api/posts/${p}/auto-respond/${a}`,{method:'POST'});alert(j.content);load();notifications()}catch(e){alert(e)}}
load();
</script></body></html>"""
