
## Title and Description

A comprehensive job search portal that helps young job seekers efficiently discover relevant employment opportunities and skill development resources through intelligent BM25-based ranking technology. This system directly addresses **UN Sustainable Development Goal 8: Decent Work and Economic Growth** by lowering barriers to employment for youth.

## Table of Contents
- [Project Overview](#project-overview)
- [Architecture Decisions](#architecture-decisions)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Running the Application](#running-the-application)
- [System Features](#system-features)
- [Evaluation Metrics](#evaluation-metrics)

## Project Overview

This Information Retrieval System addresses the critical challenge facing youth job seekers: traditional job search platforms rely on simple keyword matching and lack intelligent ranking. Our system implements advanced information retrieval techniques to:

- **Intelligent Ranking**: Uses BM25 (Okapi BM25) probabilistic ranking model with k1=1.5 and b=0.75 parameters
- **Semantic Relevance**: Captures job relevance beyond exact keyword matches
- **Transparent Scoring**: Color-coded RAG status (Red/Amber/Green) shows match quality
- **Comprehensive Coverage**: 198 indexed job postings across healthcare, engineering, education, and administration sectors

### SDG 8 Contribution

**Target 8.6**: Substantially reduce the proportion of youth not in employment, education, or training (NEET) by providing accessible, intelligent job search technology.

---


## Architecture Decisions
### Back-End Architecture

**Framework & Database**
- **Flask 3.1.2**: Lightweight Python web framework
- **SQLAlchemy**: ORM for database management
- **SQLite**: Embedded database storing 198 job postings
- **Python 3.x**: Core programming language

**Information Retrieval Engine**
- **BM25 Algorithm**: Okapi BM25 with parameters:
  - `k1 = 1.5` (term saturation control)
  - `b = 0.75` (document length normalization)
- **Inverted Index**: 205 unique tokens extracted from titles, descriptions, and locations
- **Tokenization**: Regex pattern matching for words ≥ 2 characters, lowercase normalized
- **Optional**: `rank_bm25` package with fallback to custom TF-IDF implementation

**API Endpoints**
- `/jobs` - Main search interface (GET)
- `/search_jobs` - JSON API for AJAX queries (GET)
- `/reindex` - Rebuild in-memory index (POST/GET)

### Front-End Architecture

**Template Engine & Styling**
- **Jinja2**: Server-side template rendering
- **Vanilla JavaScript**: Client-side interactivity (no frameworks)
- **CSS3**: Responsive design with light/dark theme support
- **AJAX**: Asynchronous search requests

**Key Features**
- **Real-time Search**: 300ms debouncing prevents excessive API calls
- **Client-Side Pagination**: Configurable page sizes (8, 16, 32, 64, 200)
- **RAG Status Color-Coding**:
  -  Green: Excellent match (score ≥ 3.0)
  -  Orange: Fair match (score 1.5-2.99)
  -  Red: Weak match (score < 1.5)
- **Date Range Filtering**: Filter jobs by posting date
- **Query Highlighting**: Search terms highlighted in yellow
- **External Resources**: Links to Gov.UK Find a Job and National Careers Service

**Responsive Design**
- Mobile-friendly layout
- Gradient backgrounds and shadows
- Interactive hover effects
- Accessible color contrast

---

## Prerequisites
Before installing, ensure you have:

- **Python 3.8+** installed
- **pip** (Python package manager)
- **Virtual environment** support (`venv` module)
- **Operating System**: Linux/macOS/Windows (tested on Ubuntu/WSL)

---

## Installation
### 1. Navigate to Project Directory

```bash
cd "/home/hp/projects/Information Retrieval System for Employment and Skill Development Opportunities for Youth"
```

### 2. Create Virtual Environment (if not exists)

```bash
python3 -m venv .venv
```

### 3. Activate Virtual Environment

**Linux/macOS:**
```bash
source .venv/bin/activate
```

**Windows:**
```bash
.venv\Scripts\activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

**Key Dependencies:**
- Flask 3.1.2
- SQLAlchemy 2.0.36
- rank-bm25 0.2.2 (optional, with fallback)

### 5. Verify Database

Ensure `todo.db` exists in the project root with `JobPosting` table containing indexed jobs.

---


## Running the Application
### Method 1: Standard Run (Foreground)

```bash
source .venv/bin/activate
python app.py
```

Access at: **http://127.0.0.1:5001/jobs**

### Method 2: Background Process

```bash
source .venv/bin/activate
nohup python app.py > flask.log 2>&1 &
```

Server runs in background. Check logs:
```bash
tail -f flask.log
```

### Method 3: Quick One-Liner (with Evaluation)

```bash
cd "/home/hp/projects/Information Retrieval System for Employment and Skill Development Opportunities for Youth" && source .venv/bin/activate && nohup python app.py > flask.log 2>&1 & sleep 5 && python scripts/run_evaluation.py
```

### Stopping the Server

```bash
pkill -9 -f "python app.py"
```

### Running Evaluation Only

```bash
source .venv/bin/activate
python scripts/run_evaluation.py
```

**Output includes:**
- Mean Average Precision (MAP)
- NDCG@10
- Precision@10 and Recall@10
- Per-query analysis with top results

---

## System Features
### Search Functionality

**Query Processing**
1. User enters search terms (e.g., "data analyst")
2. 300ms debounce prevents excessive requests
3. AJAX request sent to `/search_jobs` endpoint
4. BM25 scoring ranks all 198 documents
5. Top 200 results returned with scores
6. Client-side pagination applied

**Result Display**
- Job title (linked to external URL if available)
- Location and source
- Description excerpt with highlighted search terms
- BM25 score with color-coded badge
- Posted date

### Pagination

- **Page Sizes**: 8, 16, 32, 64, or 200 results per page
- **Controls**: First, Previous, Next, Last buttons
- **Status**: "Showing 1-8 of 25 results" metadata
- **Performance**: Client-side pagination for instant navigation

### Filtering Options

- **Date Range**: Filter by job posting date (from/to)
- **Source Selection**: Indexed jobs only or both sources
- **Results Size**: Control number of visible results

### External Resources

- **Gov.UK Find a Job**: Official government job portal
- **National Careers Service**: Skills and career guidance

---


## Troubleshooting
**Issue**: "Connection refused" error
- **Solution**: Ensure Flask server is running on port 5001

**Issue**: "Module not found" errors
- **Solution**: Activate virtual environment and reinstall dependencies

**Issue**: No search results
- **Solution**: Run `/reindex` endpoint to rebuild index

**Issue**: Slow search performance
- **Solution**: Reduce result size or check database query optimization
