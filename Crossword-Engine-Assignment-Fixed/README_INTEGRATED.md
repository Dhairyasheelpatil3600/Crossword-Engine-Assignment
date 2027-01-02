# CrosswordIQ — integrated full-stack project

This folder combines the supplied Python crossword engine with a React/Vite frontend and a FastAPI bridge.

## Requirements
- Python 3.10+
- Node.js 18+ (LTS recommended)
- Internet connection for the first dependency installation

## Windows quick start
1. Extract the project ZIP.
2. Open the extracted `CrosswordIQ-main` folder in VS Code.
3. Double-click `START_WINDOWS.bat` (or run it from Command Prompt).
4. The API starts at `http://127.0.0.1:8000`; the frontend starts at `http://localhost:5173`.
5. Open `http://localhost:5173` in Chrome.

If you prefer two terminals:

**Terminal 1 — backend**
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
```
If PowerShell blocks activation, use ` .venv\Scripts\python.exe -m pip install -r requirements.txt` and `.venv\Scripts\python.exe -m uvicorn api:app --reload --host 127.0.0.1 --port 8000`.

**Terminal 2 — frontend**
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

## What is connected
- Dashboard metrics and training history read the Python backend's JSON output.
- News page reads article batches under `data/news/`.
- Puzzle list reads generated puzzle JSON files under `data/puzzles/`.
- Crossword play loads a real generated puzzle and checks guesses through the API. Answer strings are not sent to the browser.
- Persona page documents the actual three backend personas.
- Analytics page displays real training scores and strategy-change log.
- Dashboard buttons call the existing five-round training and three-puzzle final pipelines.

## News data and generation
The supplied backend contains one dated article batch: `data/news/2026-12-26.json`. Training needs five distinct dated files, and final generation needs three additional unseen dates. Add real articles in the JSON format documented in `README.md`. Do not reuse the same date across training and final evaluation. Historical NewsAPI access may require a paid NewsAPI plan; the app does not fabricate missing news.

The supplied repository is a JSON-file-backed engine, not a SQL database. Puzzle files, news batches, and logs are stored under `data/`. The API is a wrapper around that existing engine; it does not replace its creator/player/learning logic.

## API
- `GET /api/health`
- `GET /api/dashboard`
- `GET /api/news`
- `GET /api/puzzles`
- `GET /api/puzzles/latest`
- `GET /api/puzzles/{puzzle_id}`
- `POST /api/puzzles/{puzzle_id}/check/{word_id}`
- `POST /api/train` with `{"days":[five dates]}`
- `POST /api/final` with `{"days":[three dates]}`
- Interactive API docs: `http://127.0.0.1:8000/docs`

## Assignment commands and validation
Use the commands in the original `README.md` to run training/final generation from a terminal. Each final JSON is checked with the included `check_puzzle.py` validator.
