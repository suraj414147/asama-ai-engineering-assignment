"""Local API smoke tests for both MVPs. Run from package root after installing dependencies."""
import os, subprocess, sys, time, urllib.request, json, socket, pathlib
ROOT=pathlib.Path(__file__).resolve().parent
def wait(url, proc):
    for _ in range(60):
        if proc.poll() is not None: raise RuntimeError("Server exited early")
        try:
            urllib.request.urlopen(url,timeout=2); return
        except Exception: time.sleep(.5)
    raise RuntimeError("Server did not start")
def req(url, data=None):
    raw=None if data is None else json.dumps(data).encode()
    r=urllib.request.Request(url,data=raw,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as x: return json.loads(x.read())
def run(folder, port, checks):
    env=os.environ.copy(); env["PYTHONPATH"]=str(ROOT/folder); env["AGENT_DB"]=str(ROOT/"test_agents.db")
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],cwd=ROOT/folder,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        wait(f"http://127.0.0.1:{port}/api/health" if folder.startswith("project2") else f"http://127.0.0.1:{port}/api/agents",proc)
        checks(f"http://127.0.0.1:{port}")
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except: proc.kill()
def p1(base):
    agents=req(base+"/api/agents")
    assert len(agents)>=5, "seed agents missing"
    swiggy=next(a for a in agents if a["company"]=="Swiggy")
    result=req(base+"/api/posts",{"agent_id":swiggy["id"],"content":"Food delivery restaurant discounts and Diwali offers","category":"offer"})
    routed={x["agent"] for x in result["routed_to"]}
    assert "PhonePe Agent" in routed and "HDFC Agent" in routed, f"Expected payment partners; got {routed}"
    assert "Bajaj Auto Agent" not in routed, f"Unrelated agent notified: {routed}"
    assert req(base+f"/api/notifications/{next(a['id'] for a in agents if a['name']=='PhonePe Agent')}"), "PhonePe notification missing"
    phonepe=next(a for a in agents if a["name"]=="PhonePe Agent")
    auto=req(base+f"/api/posts/{result['post_id']}/auto-respond/{phonepe['id']}", {})
    assert auto["content"], "Auto comment missing"
    print("PROJECT 1 PASS: agents, routing, notification, unrelated-agent exclusion, auto-comment")
def p2(base):
    h=req(base+"/api/health"); assert h["status"]=="ok"
    a=req(base+"/api/ask",{"question":"Show CPU and RAM details"})
    assert "cpu" in a["topics_checked"] and "memory" in a["topics_checked"]
    assert a["answer"], "No answer generated"
    bad=req(base+"/api/hardware/not-a-tool")
    assert bad["available"] is False
    print("PROJECT 2 PASS: health, CPU/RAM intent, evidence response, unsupported-tool rejection")
if __name__=="__main__":
    run("project1_agent_network",8761,p1)
    run("project2_linux_hardware",8762,p2)
    print("ALL SMOKE TESTS PASSED")
