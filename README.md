# Asama.ai – Two Project MVP Submission Package

Contains AgentSquare and Linux Hardware Assistant. See each project folder for run instructions.

## Project 1 (Windows PowerShell)
```powershell
cd project1_agent_network
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --reload
```
Open http://127.0.0.1:8000

## Project 2 (Ubuntu / WSL2)
Follow `project2_linux_hardware/WSL2_SETUP.md`. Keep this service local; do not expose hardware information publicly.

## Validation and honest submission status
Run `python smoke_test.py` from the extracted package root after installing the dependencies. This runs API smoke tests against both apps. Local test output is not a substitute for a screen recording captured on your own laptop. Create your own GitHub repository and recording link after running both apps. Project 2 is intended for local WSL2 use, not public hosting.
