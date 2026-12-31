@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
start "CrosswordIQ Backend" cmd /k "cd /d %~dp0 && .venv\Scripts\python -m uvicorn api:app --reload --host 127.0.0.1 --port 8000"
cd frontend
if not exist node_modules call npm.cmd install
npm.cmd run dev
