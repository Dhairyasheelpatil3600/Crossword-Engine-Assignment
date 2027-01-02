# CrosswordIQ — Self-Improving News Crossword Engine

The repository contains the original assignment engine plus an integrated React frontend and FastAPI backend.

## Quick start (Windows)
Read **README_INTEGRATED.md** and run `START_WINDOWS.bat`. The frontend opens at `http://localhost:5173` and the API at `http://127.0.0.1:8000/docs`.

## Original assignment pipeline
The creator builds exactly-eight-entry connected 9×9 puzzles from dated news. The player simulates sports, entertainment and current-affairs personas. The learning controller adjusts creator strategy after each of five training rounds. The final command generates three unseen-date puzzles and validates them.

## Manual commands
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python main.py train --days YYYY-MM-DD YYYY-MM-DD YYYY-MM-DD YYYY-MM-DD YYYY-MM-DD
python main.py final --days YYYY-MM-DD YYYY-MM-DD YYYY-MM-DD
python main.py validate data/puzzles/final-1.json data/puzzles/final-2.json data/puzzles/final-3.json
python -m unittest discover -s tests -v
```

## News data
Place real dated article batches at `data/news/YYYY-MM-DD.json`. Format and assignment details are described below in this file's previous README history and in `README_INTEGRATED.md`. The repository currently includes a dated news batch for 2026-12-26 and a sample puzzle for UI testing. The sample puzzle is not a substitute for the required five training rounds and three final unseen-date runs. Do not fabricate article batches or change their publication dates to make a run pass. The NewsAPI account must permit access to each requested historical date; otherwise supply genuine article JSON files in the documented format.

## Architecture
- `agents/`: creator and persona player agents
- `engine/`: news ingestion, candidate extraction, clue generation, grid construction and orchestration
- `learning/`: feedback analysis and adaptive strategy optimizer
- `evaluation/`: persona score evaluation
- `api.py`: FastAPI adapter for the frontend
- `frontend/`: React/Vite application
- `data/news/`, `data/puzzles/`, `data/logs/`: JSON-backed persistence

**Storage note:** The supplied backend is file/JSON-backed; it does not include a relational database. The frontend and API are connected to this existing storage and engine rather than inventing a separate database.

## Fast API + frontend deployment
- Backend start command: `uvicorn api:app --host 0.0.0.0 --port $PORT`
- Configure `NEWSAPI_KEY` only in the hosting provider's secret environment settings if live historical NewsAPI access is available.
- Frontend build command: `cd frontend && npm install && npm run build`
- Set `VITE_API_URL` in the frontend build environment to `https://YOUR-BACKEND-HOST/api`.
- Training and final evaluation run as background jobs. The frontend polls `/api/jobs/{job_id}` for progress.
- LLM clue generation and LLM player simulation are disabled by default for fast deterministic runs. Enable with `CROSSWORDIQ_ENABLE_LLM_CLUES=true` or `CROSSWORDIQ_ENABLE_LLM_SIMULATION=true` only when needed.
