# CrosswordAI — News Crossword Engine Frontend

A React + Vite frontend prototype for the Dubdub AI Engineer Intern crossword assignment.

## Features in this frontend demo
- Overview dashboard with sample metrics and learning chart
- Interactive crossword preview and clue navigation
- Three player persona cards
- Learning analytics and sample creator adjustment log
- News feed and JSON export preview
- Responsive dark dashboard layout

## Requirements
- Node.js 18+ (Node.js 20 LTS recommended)
- npm

## Run locally
```bash
npm install
npm run dev
```
Open the local URL printed by Vite (normally http://localhost:5173).

## Build for production
```bash
npm run build
npm run preview
```

## Important
This is a frontend-only prototype. All displayed news, puzzle entries, persona scores, and learning history are sample data. No AI agent or backend API is connected yet. When the backend is ready, replace the demo data and local UI handlers with API calls. Keep the frontend independent of backend implementation details by using a small API service layer.
