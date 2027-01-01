from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from engine.pipeline import run_training, run_final
from learning.adaptive_optimizer import strategy_from_dict
from check_puzzle import check

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
PUZZLES = DATA / 'puzzles'
LOGS = DATA / 'logs'
app = FastAPI(title='CrosswordIQ API', version='1.0.0')
@app.get("/")
def root():
    return {
        "service": "CrosswordIQ API",
        "status": "running",
        "message": "The backend is online. The React frontend is a separate deployment and is not served at this address yet.",
        "health": "/api/health",
        "api_docs": "/docs",
        "dashboard": "/api/dashboard",
        "puzzles": "/api/puzzles",
        "news": "/api/news"
    }

app.add_middleware(CORSMiddleware, allow_origins=[
    'http://localhost:5173',
    'http://127.0.0.1:5173',
    'https://crosswordiq-frontend.onrender.com'
], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

class AnswerIn(BaseModel):
    guess: str

class TrainingIn(BaseModel):
    days: list[str]

class FinalIn(BaseModel):
    days: list[str]


def read_json(path: Path, fallback: Any):
    try: return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError): return fallback

def puzzle_files(): return sorted(PUZZLES.glob('*.json')) if PUZZLES.exists() else []
def safe_puzzle(raw: dict):
    # Never expose the answer field or the private article context to the browser.
    words=[]
    for w in raw.get('words', []):
        words.append({**{k:v for k,v in w.items() if k != 'answer'}, 'answer_length': len(str(w.get('answer', '')))})
    grid=[''.join('#' if c == '#' else '.' for c in row) for row in raw.get('grid', [])]
    return {'puzzle_id':raw.get('puzzle_id'), 'news_date':raw.get('news_date'), 'grid':grid, 'words':words, 'plays':raw.get('plays',[])}

@app.get('/api/health')
def health(): return {'status':'ok','service':'CrosswordIQ API'}

@app.get('/api/dashboard')
def dashboard():
    log=read_json(LOGS/'improvement_log.json', [])
    scores=[]
    for row in log:
        s=row.get('scores', {})
        scores.append({'round':f"R{row.get('round', len(scores)+1)}", 'sports':s.get('sports_fan',0), 'entertainment':s.get('entertainment_fan',0), 'affairs':s.get('current_affairs_fan',0)})
    files=puzzle_files()
    return {'training_rounds':len(log),'puzzles_generated':len(files),'scores':scores,'improvement_log':log,'latest_puzzle':files[-1].stem if files else None,'strategy':read_json(LOGS/'final_strategy.json', {})}

@app.get('/api/puzzles')
def puzzles():
    out=[]
    for f in puzzle_files():
        raw=read_json(f,{})
        out.append({'puzzle_id':raw.get('puzzle_id',f.stem),'news_date':raw.get('news_date'),'word_count':len(raw.get('words',[])),'plays':raw.get('plays',[])})
    return out

@app.get('/api/assignment/readiness')
def assignment_readiness():
    """Report real final-puzzle validation without inventing or altering results."""
    expected_dates = ['2026-12-27', '2026-12-28', '2026-12-31']
    expected_personas = {'sports_fan', 'entertainment_fan', 'current_affairs_fan'}
    reports = []
    for index, expected_date in enumerate(expected_dates, 1):
        path = PUZZLES / f'final-{index}.json'
        if not path.exists():
            reports.append({'puzzle_id': f'final-{index}', 'expected_date': expected_date,
                            'exists': False, 'valid': False, 'errors': ['Puzzle file is missing.']})
            continue
        raw = read_json(path, {})
        try:
            errors = check(raw)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            errors = [f'Validator could not inspect puzzle: {type(exc).__name__}: {exc}']
        plays = raw.get('plays', [])
        personas = {p.get('persona') for p in plays if isinstance(p, dict)}
        if raw.get('news_date') != expected_date:
            errors.append(f"Expected news_date {expected_date}, found {raw.get('news_date')}.")
        if personas != expected_personas:
            errors.append('Missing genuine play records for one or more required personas.')
        for play in plays:
            if play.get('persona') in expected_personas and not 5 <= int(play.get('words_solved', 0)) <= 6:
                errors.append(f"{play.get('persona')} solved {play.get('words_solved', 0)}/8; target is 5–6.")
        reports.append({'puzzle_id': raw.get('puzzle_id', f'final-{index}'),
                        'expected_date': expected_date, 'actual_date': raw.get('news_date'),
                        'exists': True, 'valid': not errors, 'errors': errors})
    ready = all(item['valid'] for item in reports)
    return {'ready_for_submission': ready, 'required_dates': expected_dates,
            'puzzles': reports,
            'note': 'This endpoint reports stored data only; it does not fabricate persona plays or validate article contents.'}

@app.get('/api/puzzles/latest')
def latest():
    # Prefer assignment final outputs over the UI-only sample puzzle.
    fs = puzzle_files()
    final_files = sorted(
        (p for p in fs if p.stem.startswith('final-')),
        key=lambda p: p.stem
    )
    candidates = final_files or [p for p in fs if p.stem != 'sample']
    if not candidates:
        raise HTTPException(404, 'No generated puzzle is available. Add dated news and generate a puzzle first.')
    return safe_puzzle(read_json(candidates[-1], {}))

@app.get('/api/puzzles/{puzzle_id}')
def get_puzzle(puzzle_id: str):
    path=PUZZLES/f'{puzzle_id}.json'
    if not path.exists(): raise HTTPException(404,'Puzzle not found')
    return safe_puzzle(read_json(path,{}))

@app.post('/api/puzzles/{puzzle_id}/check/{word_id}')
def check_answer(puzzle_id: str, word_id: str, body: AnswerIn):
    path=PUZZLES/f'{puzzle_id}.json'
    if not path.exists(): raise HTTPException(404,'Puzzle not found')
    raw=read_json(path,{})
    word=next((w for w in raw.get('words',[]) if w.get('id')==word_id),None)
    if not word: raise HTTPException(404,'Clue not found')
    guess=''.join(ch for ch in body.guess.upper() if ch.isalpha())
    return {'correct':bool(guess and guess==word['answer']), 'word_id':word_id, 'message':'Correct!' if guess==word['answer'] else 'Not quite. Try again.'}

@app.get('/api/news')
def news():
    rows=[]
    for f in sorted((DATA/'news').glob('*.json')):
        raw=read_json(f,{})
        for a in raw.get('articles',[]):
            rows.append({k:a.get(k,'') for k in ('title','url','published_date','topic','source_name','description')})
    return rows

@app.post('/api/train')
def train(body: TrainingIn):
    if len(body.days)!=5: raise HTTPException(400,'Provide exactly five training dates.')
    try:
        strategy, log=run_training(body.days, str(DATA/'news'), str(DATA))
        return {'completed_rounds':len(log),'log':log,'strategy':strategy.__dict__}
    except Exception as e: raise HTTPException(400,str(e))

@app.post('/api/final')
def final(body: FinalIn):
    if len(body.days)!=3: raise HTTPException(400,'Provide exactly three final dates.')
    try:
        strategy_path=LOGS/'final_strategy.json'
        if not strategy_path.exists(): raise ValueError('Run five training rounds first.')
        strategy=strategy_from_dict(read_json(strategy_path,{}))
        paths=run_final(body.days,strategy,str(DATA/'news'),str(DATA))
        result=[]
        for p in paths:
            raw=read_json(p,{})
            errors=check(raw)
            result.append({'puzzle_id':raw.get('puzzle_id'),'news_date':raw.get('news_date'),'valid':not errors,'errors':errors})
        return {'puzzles':result}
    except Exception as e: raise HTTPException(400,str(e))
