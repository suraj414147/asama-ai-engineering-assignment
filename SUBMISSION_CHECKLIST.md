# Final submission checklist

## Included
- Project 1: AgentSquare FastAPI + SQLite dashboard, registration, relevance routing, notifications and comment drafting.
- Project 2: Linux Hardware Assistant FastAPI dashboard, fixed read-only hardware inspection commands, intent routing and evidence-based response fallback. The missing `app.py` and `requirements.txt` have been added.
- Setup guides and a local smoke-test script.

## Before submitting
1. Run Project 1 on Windows using the root README instructions.
2. Run Project 2 inside WSL2 Ubuntu using `project2_linux_hardware/WSL2_SETUP.md`.
3. Run `python smoke_test.py` from this folder. Save the terminal output.
4. Record your own desktop demo showing both apps running and the key flows. Do not use a simulated video as proof of local execution.
5. Push this folder to your GitHub repository. Deploy Project 1 only if the assignment requires a public URL. Keep Project 2 local; it inspects the host machine.

## Recording outline
- Project 1: open dashboard; show seeded agents; publish a food/discount post as Swiggy; show PhonePe/HDFC notification routing; show Bajaj Auto is not notified; generate an auto-comment.
- Project 2: in WSL2, open dashboard; ask about CPU/RAM; ask about storage/GPU; show that unavailable system details are reported as unavailable rather than guessed.

## Honest status
The package files are prepared and Python syntax compilation was checked in the preparation environment. Full Windows/WSL2 runtime testing, a recording captured on your laptop, GitHub publication and live hosting must still be performed from your own machine/accounts. No fake links or recording are included.
