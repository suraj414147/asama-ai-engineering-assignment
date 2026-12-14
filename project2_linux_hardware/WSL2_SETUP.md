# Run on Windows 10 using WSL2 Ubuntu

Open PowerShell as Administrator: `wsl --install -d Ubuntu` and restart if requested.

In Ubuntu:
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip pciutils util-linux
cd ~/Asama_AI_Engineering_Submission/project2_linux_hardware
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```
Open http://127.0.0.1:8000 in Windows browser. Only fixed read-only commands are executed; user input is never passed to a shell.
