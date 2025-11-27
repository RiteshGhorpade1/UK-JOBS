
## About This Project

This is a job search system that uses BM25 ranking to help people find relevant UK government jobs. Instead of just matching keywords, it ranks results by how well they match your search query. Built with Flask and SQLite.

## Contents
- [What it does](#what-it-does)
- [Setup](#installation)
- [Running](#running-the-application)
- [Features](#system-features)

## What it does

The system searches through 198 UK government job listings and ranks them using BM25 algorithm. Features include:

- **BM25 Ranking**: Better than simple keyword matching - considers term frequency and document length
- **Score Display**: Shows relevance scores so you know how good the match is
- **Color Coding**: Green/orange/red badges show match quality at a glance
- **Job Coverage**: Healthcare, engineering, education, admin, and other sectors

---


## Tech Stack
### Backend

- **Flask 3.1.2**: Web framework
- **SQLAlchemy**: Database ORM
- **SQLite**: Database with 198 jobs
- **BM25**: Search ranking algorithm
- **In-memory index**: Built at startup for fast searches

**Main endpoints:**
- `/jobs` - Search page
- `/search_jobs` - API for getting results
- `/reindex` - Rebuild search index

### Frontend

- **Jinja2 templates**: HTML rendering
- **JavaScript**: AJAX search (updates without page reload)
- **CSS**: Custom styling

**Features:**
- Live search as you type
- Pagination with adjustable page size
- Color-coded scores (green = best, orange = okay, red = weak)
- Date filtering
- Search term highlighting
- Links to Gov.UK job services

---

## Prerequisites
Before installing, ensure you have:

- **Python 3.8+** installed
- **pip** (Python package manager)
- **Virtual environment** support (`venv` module)
- **Operating System**: Linux/macOS/Windows (tested on Ubuntu/WSL)

---

## Installation

1. **Go to project folder:**
   ```bash
   cd "Information Retrieval System for Employment and Skill Development Opportunities for Youth"
   ```

2. **Create virtual environment:**
   ```bash
   python3 -m venv .venv
   ```

3. **Activate it:**
   
   Linux/Mac:
   ```bash
   source .venv/bin/activate
   ```
   
   Windows:
   ```bash
   .venv\Scripts\activate
   ```

4. **Install packages:**
   ```bash
   pip install -r requirements.txt
   ```

5. **Check database:**
   Make sure `todo.db` file exists with job data.

---


## Running the Application

**Basic run:**
```bash
source .venv/bin/activate
python app.py
```
Open browser to: **http://127.0.0.1:5001/jobs**

**Run in background:**
```bash
source .venv/bin/activate
nohup python app.py > flask.log 2>&1 &
```

**Stop server:**
```bash
pkill -9 -f "python app.py"
```

**Run evaluation:**
```bash
source .venv/bin/activate
python scripts/run_evaluation.py
```

---

## System Features

**Search:**
- Type your query and results appear in real-time
- BM25 ranks jobs by relevance
- Shows scores with color badges
- Highlights your search terms in results

**Pagination:**
- Choose page size (8, 16, 32, 64, or 200 results)
- Navigation buttons (first, previous, next, last)

**Filters:**
- Date range filter
- Adjustable result size

**Links:**
- Gov.UK Find a Job portal
- National Careers Service

---


## Troubleshooting

- **Connection refused**: Make sure Flask is running on port 5001
- **Module not found**: Activate virtual environment and run `pip install -r requirements.txt`
- **No results**: Visit `http://127.0.0.1:5001/reindex` to rebuild index
- **Slow search**: Try reducing page size
