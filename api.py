from __future__ import annotations
import json, os, threading, uuid
from pathlib import Path
from typing import Any
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from engine.pipeline import run_training, run_final
from learning.adaptive_optimizer import strategy_from_dict
from check_puzzle import check

ROOT = Path(__file__).resolve().parent
DATA, PUZZLES, LOGS = ROOT / "data", ROOT / "data/puzzles", ROOT / "data/logs"
app = FastAPI(title="CrosswordIQ API", version="1.1.0")
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,https://crosswordiq-frontend.onrender.com").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

_jobs, _lock = {}, threading.Lock()
class AnswerIn(BaseModel): guess: str
class TrainingIn(BaseModel): days: list[str]
class FinalIn(BaseModel): days: list[str]

def read_json(path: Path, fallback: Any):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError): return fallback

def puzzle_files(): return sorted(PUZZLES.glob("*.json")) if PUZZLES.exists() else []

def safe_puzzle(raw):
    words = [{**{k:v for k,v in w.items() if k != "answer"}, "answer_length":len(str(w.get("answer","")))} for w in raw.get("words",[])]
    grid = ["".join("#" if c == "#" else "." for c in row) for row in raw.get("grid",[])]
    return {"puzzle_id":raw.get("puzzle_id"),"news_date":raw.get("news_date"),"grid":grid,"words":words,"plays":raw.get("plays",[])}

def progress(job_id, phase, current, total, day, scores):
    with _lock:
        job = _jobs.get(job_id)
        if job:
            job.update(status="running", phase=phase, current=current, total=total,
                       percent=round(current/total*100), news_date=day, scores=scores,
                       message=f"{phase.title()} {current}/{total} completed")

def _run_training(job_id, days):
    try:
        key = os.getenv("NEWSAPI_KEY", "")
        _, log = run_training(days, str(DATA/"news"), str(DATA), key,
                              lambda phase, cur, total, day, scores: progress(job_id, phase, cur, total, day, scores))
        with _lock: _jobs[job_id].update(status="completed", percent=100, current=5, total=5, result={"completed_rounds":len(log)})
    except Exception as exc:
        with _lock: _jobs[job_id].update(status="failed", error=str(exc), message=str(exc))

def _run_final(job_id, days):
    try:
        strategy_path = LOGS/"final_strategy.json"
        if not strategy_path.exists(): raise ValueError("Run five training rounds first.")
        strategy = strategy_from_dict(read_json(strategy_path, {}))
        paths = run_final(days, strategy, str(DATA/"news"), str(DATA), os.getenv("NEWSAPI_KEY",""),
                          lambda phase, cur, total, day, scores: progress(job_id, phase, cur, total, day, scores))
        with _lock: _jobs[job_id].update(status="completed", percent=100, current=3, total=3,
                                          result={"puzzles":[p.stem for p in paths]})
    except Exception as exc:
        with _lock: _jobs[job_id].update(status="failed", error=str(exc), message=str(exc))

@app.get("/")
def root(): return {"service":"CrosswordIQ API","status":"running","health":"/api/health","api_docs":"/docs"}
@app.get("/api/health")
def health(): return {"status":"ok","service":"CrosswordIQ API"}

@app.get("/api/dashboard")
def dashboard():
    log=read_json(LOGS/"improvement_log.json", [])
    scores=[]
    for row in log:
        s=row.get("scores",{})
        scores.append({"round":f"R{row.get('round',len(scores)+1)}","sports":s.get("sports_fan",0),
                       "entertainment":s.get("entertainment_fan",0),"affairs":s.get("current_affairs_fan",0)})
    files=puzzle_files()
    return {"training_rounds":len(log),"puzzles_generated":len(files),"scores":scores,
            "improvement_log":log,"latest_puzzle":files[-1].stem if files else None,
            "strategy":read_json(LOGS/"final_strategy.json",{})}

@app.get("/api/puzzles")
def puzzles():
    return [{"puzzle_id":read_json(f,{}).get("puzzle_id",f.stem),"news_date":read_json(f,{}).get("news_date"),
             "word_count":len(read_json(f,{}).get("words",[])),"plays":read_json(f,{}).get("plays",[])} for f in puzzle_files()]
@app.get("/api/puzzles/latest")
def latest():
    files=puzzle_files()
    finals=sorted((p for p in files if p.stem.startswith("final-")),key=lambda p:p.stem)
    candidates=finals or [p for p in files if p.stem!="sample"]
    if not candidates: raise HTTPException(404,"No generated puzzle is available.")
    return safe_puzzle(read_json(candidates[-1],{}))
@app.get("/api/puzzles/{puzzle_id}")
def get_puzzle(puzzle_id: str):
    path=PUZZLES/f"{puzzle_id}.json"
    if not path.exists(): raise HTTPException(404,"Puzzle not found")
    return safe_puzzle(read_json(path,{}))
@app.post("/api/puzzles/{puzzle_id}/check/{word_id}")
def check_answer(puzzle_id: str, word_id: str, body: AnswerIn):
    path=PUZZLES/f"{puzzle_id}.json"
    if not path.exists(): raise HTTPException(404,"Puzzle not found")
    raw=read_json(path,{})
    word=next((w for w in raw.get("words",[]) if w.get("id")==word_id),None)
    if not word: raise HTTPException(404,"Clue not found")
    guess="".join(ch for ch in body.guess.upper() if ch.isalpha())
    correct=bool(guess and guess==word.get("answer",""))
    return {"correct":correct,"word_id":word_id,"message":"Correct!" if correct else "Not quite. Try again."}
@app.get("/api/news")
def news():
    rows=[]
    for f in sorted((DATA/"news").glob("*.json")):
        raw=read_json(f,{})
        for a in raw.get("articles",[]): rows.append({k:a.get(k,"") for k in ("title","url","published_date","topic","source_name","description")})
    return rows

@app.post("/api/train", status_code=202)
def train(body: TrainingIn, background: BackgroundTasks):
    if len(body.days)!=5 or len(set(body.days))!=5: raise HTTPException(400,"Provide exactly five unique training dates.")
    with _lock:
        if any(j.get("status") in {"queued","running"} for j in _jobs.values()):
            raise HTTPException(409,"A job is already running.")
        job_id=uuid.uuid4().hex[:12]
        _jobs[job_id]={"job_id":job_id,"kind":"training","status":"queued","percent":0,"current":0,"total":5,"message":"Training queued"}
    background.add_task(_run_training,job_id,body.days)
    return {"job_id":job_id,"status":"queued"}

@app.post("/api/final", status_code=202)
def final(body: FinalIn, background: BackgroundTasks):
    if len(body.days)!=3 or len(set(body.days))!=3: raise HTTPException(400,"Provide exactly three unique final dates.")
    with _lock:
        if any(j.get("status") in {"queued","running"} for j in _jobs.values()):
            raise HTTPException(409,"A job is already running.")
        job_id=uuid.uuid4().hex[:12]
        _jobs[job_id]={"job_id":job_id,"kind":"final","status":"queued","percent":0,"current":0,"total":3,"message":"Final evaluation queued"}
    background.add_task(_run_final,job_id,body.days)
    return {"job_id":job_id,"status":"queued"}

@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    with _lock:
        job=_jobs.get(job_id)
        if not job: raise HTTPException(404,"Job not found. Jobs reset when the service restarts.")
        return dict(job)
