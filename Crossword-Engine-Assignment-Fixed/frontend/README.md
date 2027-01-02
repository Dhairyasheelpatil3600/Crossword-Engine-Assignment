# CrosswordIQ frontend

React + Vite frontend connected to the FastAPI backend.

## Run locally
1. Start the backend from the repository root: `uvicorn api:app --reload --port 8000`
2. In `frontend/`, run `npm install`
3. Copy `.env.example` to `.env` and set `VITE_API_URL=http://127.0.0.1:8000/api`
4. Run `npm run dev`

## Production
Set `VITE_API_URL` to the deployed backend's `/api` URL in the frontend hosting environment, then rebuild/redeploy the frontend. Do not hardcode a deployment hostname in source.
