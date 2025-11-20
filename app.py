# app.py
from flask import Flask, render_template, request, redirect, url_for, jsonify, abort
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os, re, math, logging, traceback, time

#  BM25: pip install rank-bm25
try:
    from rank_bm25 import BM25Okapi
    HAS_BM25 = True
except Exception:
    HAS_BM25 = False

app = Flask(__name__)
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# SQLite DB in project folder
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'todo.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("flask-app")

# ---------------- Models ----------------
class Todo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    def to_dict(self):
        return {"id": self.id, "title": self.title, "description": self.description or "", "completed": bool(self.completed), "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S")}

class JobPosting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(500), nullable=False)
    description = db.Column(db.Text, nullable=True)
    location = db.Column(db.String(200), nullable=True)
    source = db.Column(db.String(200), nullable=True)
    url = db.Column(db.String(1000), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    def to_dict(self):
        return {"id": self.id, "title": self.title, "description": self.description or "", "location": self.location or "", "source": self.source or "", "url": self.url or "", "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S")}

with app.app_context():
    db.create_all()

# ---------------- Index & ranking infra ----------------
MAX_INDEX_DOCS = 200
TOKEN_RE = re.compile(r"\w+", flags=re.UNICODE)

def tokenize(text):
    if not text:
        return []
    return [t for t in TOKEN_RE.findall(text.lower()) if len(t) > 1]

def build_job_index(limit=MAX_INDEX_DOCS):
    try:
        jobs = JobPosting.query.order_by(JobPosting.created_at.desc()).limit(limit).all()
        docs = [j.to_dict() for j in jobs]
        tokenized = [tokenize(f"{d['title']} {d['description']}") for d in docs]

        app.job_docs = docs
        app.job_docs_by_id = {d['id']: d for d in docs}
        app.job_tokenized = tokenized

        if HAS_BM25 and tokenized:
            try:
                app.job_bm25 = BM25Okapi(tokenized)
                app.job_use_bm25 = True
            except Exception:
                app.job_bm25 = None
                app.job_use_bm25 = False
        else:
            app.job_bm25 = None
            app.job_use_bm25 = False

        doc_term_tfs = []
        doc_freqs = {}
        for toks in tokenized:
            tf = {}
            for t in toks:
                tf[t] = tf.get(t, 0) + 1
            doc_term_tfs.append(tf)
            for t in set(toks):
                doc_freqs[t] = doc_freqs.get(t, 0) + 1

        N = max(1, len(tokenized))
        idf = {}
        for t, df in doc_freqs.items():
            idf[t] = math.log((N - df + 0.5) / (df + 0.5) + 1)

        app.job_doc_term_tfs = doc_term_tfs
        app.job_doc_freqs = doc_freqs
        app.job_idf = idf
        app.job_N_indexed = N

        logger.info(f"[jobs-search] built index: {len(docs)} docs, {len(doc_freqs)} tokens, bm25={'yes' if app.job_use_bm25 else 'no'}")
        return len(docs), len(doc_freqs), bool(app.job_use_bm25)
    except Exception:
        logger.exception("build_job_index failed")
        app.job_docs = []
        app.job_docs_by_id = {}
        app.job_tokenized = []
        app.job_bm25 = None
        app.job_use_bm25 = False
        app.job_doc_term_tfs = []
        app.job_doc_freqs = {}
        app.job_idf = {}
        app.job_N_indexed = 0
        return 0, 0, False


def _recompute_idf_and_bm25():
    """Recompute IDF map and (re)init BM25 from current app.job_tokenized.
    This is a lightweight helper used by incremental index updates.
    """
    tokenized = getattr(app, "job_tokenized", [])
    doc_term_tfs = getattr(app, "job_doc_term_tfs", [])
    doc_freqs = getattr(app, "job_doc_freqs", {})
    N = max(1, len(tokenized))
    idf = {}
    for t, df in doc_freqs.items():
        idf[t] = math.log((N - df + 0.5) / (df + 0.5) + 1)
    app.job_idf = idf
    app.job_N_indexed = N
    # re-init BM25 if available
    if HAS_BM25 and tokenized:
        try:
            app.job_bm25 = BM25Okapi(tokenized)
            app.job_use_bm25 = True
        except Exception:
            app.job_bm25 = None
            app.job_use_bm25 = False
    else:
        app.job_bm25 = None
        app.job_use_bm25 = False


def add_job_to_index(job_dict, insert_at_top=True):
    """Incrementally add a job dict to the in-memory index.

    - `job_dict` must be a mapping with keys: `id`, `title`, `description`, `location`, `source`, `url`, `created_at`.
    - Keeps index size capped at `MAX_INDEX_DOCS` by dropping oldest docs.
    - Safe to call from external scripts inside `with app.app_context():`.
    Returns True if added, False if already present.
    """
    if not job_dict or 'id' not in job_dict:
        return False
    job_id = job_dict['id']
    # ensure index structures exist
    docs = getattr(app, 'job_docs', [])
    job_docs_by_id = getattr(app, 'job_docs_by_id', {})
    tokenized = getattr(app, 'job_tokenized', [])
    doc_term_tfs = getattr(app, 'job_doc_term_tfs', [])
    doc_freqs = getattr(app, 'job_doc_freqs', {})

    if job_id in job_docs_by_id:
        return False

    text = f"{job_dict.get('title','')} {job_dict.get('description','')}"
    toks = tokenize(text)
    tf = {}
    for t in toks:
        tf[t] = tf.get(t, 0) + 1

    # insert
    if insert_at_top:
        docs.insert(0, job_dict)
        tokenized.insert(0, toks)
        doc_term_tfs.insert(0, tf)
    else:
        docs.append(job_dict)
        tokenized.append(toks)
        doc_term_tfs.append(tf)

    job_docs_by_id[job_id] = job_dict

    # update doc_freqs (count once per doc)
    for t in set(toks):
        doc_freqs[t] = doc_freqs.get(t, 0) + 1

    # trim to MAX_INDEX_DOCS
    while len(docs) > MAX_INDEX_DOCS:
        removed = docs.pop()
        removed_id = removed.get('id')
        if removed_id in job_docs_by_id:
            del job_docs_by_id[removed_id]
        # remove last token vectors
        rem_toks = tokenized.pop()
        rem_set = set(rem_toks)
        for t in rem_set:
            doc_freqs[t] = doc_freqs.get(t, 1) - 1
            if doc_freqs[t] <= 0:
                del doc_freqs[t]
        doc_term_tfs.pop()

    # assign back
    app.job_docs = docs
    app.job_docs_by_id = job_docs_by_id
    app.job_tokenized = tokenized
    app.job_doc_term_tfs = doc_term_tfs
    app.job_doc_freqs = doc_freqs

    # recompute idf and bm25
    _recompute_idf_and_bm25()
    logger.info("[jobs-search] incremental index add id=%s; indexed_docs=%d", job_id, len(app.job_docs))
    return True


def remove_job_from_index(job_id):
    """Remove a job from the in-memory index by id. Returns True if removed."""
    job_docs_by_id = getattr(app, 'job_docs_by_id', {})
    if job_id not in job_docs_by_id:
        return False
    docs = getattr(app, 'job_docs', [])
    tokenized = getattr(app, 'job_tokenized', [])
    doc_term_tfs = getattr(app, 'job_doc_term_tfs', [])
    doc_freqs = getattr(app, 'job_doc_freqs', {})

    # find index
    idx = next((i for i, d in enumerate(docs) if d.get('id') == job_id), None)
    if idx is None:
        return False
    # remove
    docs.pop(idx)
    toks = tokenized.pop(idx)
    doc_term_tfs.pop(idx)
    for t in set(toks):
        doc_freqs[t] = doc_freqs.get(t, 1) - 1
        if doc_freqs[t] <= 0:
            del doc_freqs[t]
    if job_id in job_docs_by_id:
        del job_docs_by_id[job_id]

    app.job_docs = docs
    app.job_tokenized = tokenized
    app.job_doc_term_tfs = doc_term_tfs
    app.job_doc_freqs = doc_freqs

    _recompute_idf_and_bm25()
    logger.info("[jobs-search] incremental index remove id=%s; indexed_docs=%d", job_id, len(app.job_docs))
    return True

# expose helpers on app object for external scripts
app.add_job_to_index = add_job_to_index
app.remove_job_from_index = remove_job_from_index

with app.app_context():
    build_job_index()

# scoring helpers
def score_jobs_bm25(query_tokens, top_k=50):
    if not getattr(app, "job_use_bm25", False) or not query_tokens:
        return []
    try:
        scores = app.job_bm25.get_scores(query_tokens)
        pairs = []
        for idx, sc in enumerate(scores):
            if sc <= 0:
                continue
            doc_id = app.job_docs[idx]['id']
            pairs.append((doc_id, float(sc)))
        pairs.sort(key=lambda it: (-it[1], -it[0]))
        return pairs[:top_k]
    except Exception:
        logger.exception("BM25 scoring failed")
        return []

def score_jobs_tfidf(query_tokens, top_k=50):
    if not query_tokens:
        return []
    try:
        scores = {}
        for q in query_tokens:
            w = app.job_idf.get(q, 0.0)
            for doc_idx, tfmap in enumerate(app.job_doc_term_tfs):
                tf = tfmap.get(q, 0)
                if tf:
                    doc_id = app.job_docs[doc_idx]['id']
                    scores[doc_id] = scores.get(doc_id, 0.0) + tf * w
        pairs = [(doc_id, sc) for doc_id, sc in scores.items() if sc > 0]
        pairs.sort(key=lambda it: (-it[1], -it[0]))
        return pairs[:top_k]
    except Exception:
        logger.exception("TF-IDF scoring failed")
        return []

def is_ajax(req):
    return req.headers.get('X-Requested-With') == 'XMLHttpRequest'

# ---------------- Evaluation Metrics ----------------
def calculate_precision_at_k(results, relevant_doc_ids, k=10):
    """Calculate Precision@K for a result set.
    
    Args:
        results: List of dicts with 'doc' key containing doc info
        relevant_doc_ids: Set or list of doc IDs considered relevant
        k: Top K results to consider
    Returns:
        float: Precision@K value
    """
    if not results or k <= 0:
        return 0.0
    top_k = results[:k]
    relevant_retrieved = sum(1 for r in top_k if r.get('doc', {}).get('id') in relevant_doc_ids)
    return relevant_retrieved / k

def calculate_recall_at_k(results, relevant_doc_ids, k=10):
    """Calculate Recall@K for a result set.
    
    Args:
        results: List of dicts with 'doc' key
        relevant_doc_ids: Set or list of doc IDs considered relevant
        k: Top K results to consider
    Returns:
        float: Recall@K value
    """
    if not relevant_doc_ids:
        return 0.0
    top_k = results[:k]
    relevant_retrieved = sum(1 for r in top_k if r.get('doc', {}).get('id') in relevant_doc_ids)
    return relevant_retrieved / len(relevant_doc_ids)

def calculate_average_precision(results, relevant_doc_ids):
    """Calculate Average Precision (AP) for a result set.
    
    Args:
        results: List of dicts with 'doc' key, ordered by relevance
        relevant_doc_ids: Set or list of doc IDs considered relevant
    Returns:
        float: Average Precision value
    """
    if not relevant_doc_ids:
        return 0.0
    
    precisions = []
    relevant_count = 0
    
    for i, result in enumerate(results, 1):
        if result.get('doc', {}).get('id') in relevant_doc_ids:
            relevant_count += 1
            precision = relevant_count / i
            precisions.append(precision)
    
    return sum(precisions) / len(relevant_doc_ids) if precisions else 0.0

def calculate_ndcg_at_k(results, relevance_scores, k=10):
    """Calculate NDCG@K (Normalized Discounted Cumulative Gain).
    
    Args:
        results: List of dicts with 'doc' key
        relevance_scores: Dict mapping doc_id -> relevance score (0-5 scale)
        k: Top K results to consider
    Returns:
        float: NDCG@K value
    """
    if not results or k <= 0:
        return 0.0
    
    top_k = results[:k]
    
    # DCG: sum of (relevance / log2(position+1))
    dcg = 0.0
    for i, result in enumerate(top_k, 1):
        doc_id = result.get('doc', {}).get('id')
        rel = relevance_scores.get(doc_id, 0)
        dcg += rel / math.log2(i + 1)
    
    # IDCG: ideal DCG (perfect ranking)
    ideal_rels = sorted(relevance_scores.values(), reverse=True)[:k]
    idcg = sum(rel / math.log2(i + 1) for i, rel in enumerate(ideal_rels, 1))
    
    return dcg / idcg if idcg > 0 else 0.0

# ---------------- Jobs page & search ----------------
@app.route('/jobs', methods=['GET'])
def jobs_index():
    try:
        q = request.args.get('q','').strip()
        location_filter = request.args.get('location','').strip().lower()
        index_info = {"n_docs": getattr(app, "job_N_indexed", 0), "n_tokens": len(getattr(app, "job_doc_freqs", {})), "bm25": bool(getattr(app, "job_use_bm25", False))}
        if q:
            tokens = [t for t in TOKEN_RE.findall(q.lower()) if len(t) > 1]
            if not tokens:
                return render_template('jobs.html', jobs=[], results=[], q=q, index_info=index_info)
            if getattr(app, "job_use_bm25", False):
                pairs = score_jobs_bm25(tokens, top_k=200)
            else:
                pairs = score_jobs_tfidf(tokens, top_k=200)
            results=[]
            for doc_id, score in pairs:
                doc = app.job_docs_by_id.get(doc_id)
                if not doc: continue
                if location_filter and location_filter not in (doc.get('location') or '').lower(): continue
                results.append({"score": float(score), "doc": doc})
            return render_template('jobs.html', jobs=[], results=results, q=q, index_info=index_info)
        jobs = JobPosting.query.order_by(JobPosting.created_at.desc()).limit(50).all()
        return render_template('jobs.html', jobs=jobs, results=None, q=None, index_info=index_info)
    except Exception:
        logger.exception("jobs_index failed")
        return render_template('jobs.html', jobs=[], results=[], q=None, index_info={"n_docs":0,"n_tokens":0,"bm25":False})

@app.route('/jobs/add', methods=['GET','POST'])
def jobs_add():
    if request.method == 'POST':
        title = request.form.get('title','').strip()
        description = request.form.get('description','').strip()
        location = request.form.get('location','').strip()
        source = request.form.get('source','').strip()
        url = request.form.get('url','').strip()
        if title:
            jp = JobPosting(title=title, description=description or None, location=location or None, source=source or None, url=url or None)
            db.session.add(jp); db.session.commit()
            build_job_index()
            return redirect(url_for('jobs_index'))
    return render_template('jobs_add.html')

@app.route('/search_jobs')
def search_jobs():
    try:
        q = request.args.get('q','').strip()
        if not q:
            return jsonify({"status":"ok","q":q,"results":[],"skills":[]})
        try:
            size = int(request.args.get('size',200))
        except Exception:
            size = 200
        size = max(1, min(200, size))
        # date filters
        def parse_date(s):
            try:
                return datetime.strptime(s, "%Y-%m-%d")
            except Exception:
                return None
        date_from = parse_date(request.args.get('date_from','').strip())
        date_to = parse_date(request.args.get('date_to','').strip())
        if date_to:
            date_to = datetime.combine(date_to.date(), datetime.max.time())
        location_filter = request.args.get('location','').strip().lower()
        scope = request.args.get('scope','jobs').strip().lower()

        tokens = [t for t in TOKEN_RE.findall(q.lower()) if len(t) > 1]
        if not tokens:
            return jsonify({"status":"ok","q":q,"results":[],"skills":[]})

        if getattr(app, "job_use_bm25", False):
            pairs = score_jobs_bm25(tokens, top_k=size)
        else:
            pairs = score_jobs_tfidf(tokens, top_k=size)

        results=[]
        matched_docs=[]
        for doc_id, score in pairs:
            doc = app.job_docs_by_id.get(doc_id)
            if not doc: continue
            # parse doc date
            try:
                doc_dt = datetime.strptime(doc.get('created_at','1970-01-01 00:00:00'), "%Y-%m-%d %H:%M:%S")
            except Exception:
                doc_dt = None
            if date_from and doc_dt and doc_dt < date_from: continue
            if date_to and doc_dt and doc_dt > date_to: continue
            if location_filter and location_filter not in (doc.get('location') or '').lower(): continue
            results.append({"score": float(score), "doc": doc})
            matched_docs.append(doc)

        skills=[]
        if scope in ('skills','both'):
            STOPWORDS = {"and","or","the","a","an","to","of","in","on","for","with","at","by","as","is","are","be","from","that","this","you","your","our","we","they","their","role","jobs","job","experience","skills","apply","responsibilities","will"}
            token_counts={}
            for doc in matched_docs:
                txt = f"{doc.get('title','')} {doc.get('description','')}"
                toks = tokenize(txt)
                seen=set()
                for t in toks:
                    if t in STOPWORDS or t.isdigit(): continue
                    if t in seen: continue
                    seen.add(t)
                    token_counts[t] = token_counts.get(t, 0) + 1
            top_tokens = sorted(token_counts.items(), key=lambda it: (-it[1], it[0]))[:12]
            skills = [t for t,c in top_tokens if len(t)>2]

        # Enhanced response with scoring details and retrieval metadata
        retrieval_info = {
            "model": "BM25" if getattr(app, "job_use_bm25", False) else "TF-IDF",
            "indexed_docs": getattr(app, "job_N_indexed", 0),
            "vocabulary_size": len(getattr(app, "job_doc_freqs", {})),
            "query_tokens": tokens,
            "filters_applied": {
                "location": location_filter if location_filter else None,
                "date_from": date_from.strftime("%Y-%m-%d") if date_from else None,
                "date_to": date_to.strftime("%Y-%m-%d") if date_to else None
            }
        }

        # Add score statistics
        if results:
            scores = [r['score'] for r in results]
            retrieval_info["score_stats"] = {
                "min": min(scores),
                "max": max(scores),
                "mean": sum(scores) / len(scores),
                "results_count": len(results)
            }

        skills_url = "https://www.gov.uk/career-skills-and-training"
        # include skills_url when no job results found for the query
        if len(results) == 0:
            return jsonify({"status":"ok","q":q,"results":results,"skills":skills,"skills_url":skills_url,"retrieval_info":retrieval_info})
        return jsonify({"status":"ok","q":q,"results":results,"skills":skills,"retrieval_info":retrieval_info})
    except Exception:
        logger.exception("search_jobs failed")
        return jsonify({"status":"error","message":"Internal server error"}), 500

@app.route('/reindex', methods=['GET','POST'])
def reindex():
    try:
        n_docs, n_tokens, used_bm25 = build_job_index()
        return jsonify({"status":"ok","n_docs":n_docs,"n_tokens":n_tokens,"bm25":used_bm25})
    except Exception:
        logger.exception("reindex failed")
        return jsonify({"status":"error","message":"reindex failed"}), 500


@app.route('/ingest_job', methods=['POST'])
def ingest_job():
    """HTTP endpoint to ingest a single job JSON into the running server's in-memory index.

    Expected body: JSON object with keys similar to JobPosting.to_dict().
    If `id` is not provided, a temporary negative id will be generated.
    """
    try:
        payload = request.get_json(force=True)
        if not payload or not isinstance(payload, dict):
            return jsonify({"status":"error","message":"expected JSON object"}), 400

        # basic normalization
        job = {
            "id": payload.get("id") or None,
            "title": (payload.get("title") or payload.get("name") or "").strip(),
            "description": payload.get("description") or "",
            "location": payload.get("location") or "",
            "source": payload.get("source") or payload.get("site") or "ingest",
            "url": payload.get("url") or "",
            "created_at": payload.get("created_at") or ""
        }

        if not job["title"] and not job["url"]:
            return jsonify({"status":"error","message":"job must include a title or url"}), 400

        # assign temp id if missing
        if job["id"] is None:
            job["id"] = -int(time.time() * 1000)

        added = app.add_job_to_index(job)
        return jsonify({"status":"ok","added":bool(added),"id":job["id"]})
    except Exception:
        logger.exception("ingest_job failed")
        return jsonify({"status":"error","message":"internal error"}), 500

@app.route('/', methods=['GET'])
def root_redirect():
    return redirect(url_for('jobs_index'))

# Todo handlers (unchanged)
@app.route('/todo', methods=['GET'])
def todo_index():
    tasks = Todo.query.order_by(Todo.created_at.desc()).all()
    return render_template('index.html', tasks=tasks)

@app.route('/add', methods=['POST'])
def add_task():
    title = request.form.get('title','').strip()
    description = request.form.get('description','').strip()
    if not title:
        if is_ajax(request):
            return jsonify({"status":"error","message":"Title required"}), 400
        return redirect(url_for('todo_index'))
    task = Todo(title=title, description=description or None)
    db.session.add(task); db.session.commit()
    if is_ajax(request):
        return jsonify({"status":"ok","task": task.to_dict()})
    return redirect(url_for('todo_index'))

@app.route('/toggle/<int:task_id>', methods=['POST'])
def toggle_task(task_id):
    task = Todo.query.get_or_404(task_id)
    task.completed = not task.completed
    db.session.commit()
    if is_ajax(request):
        return jsonify({"status":"ok","task_id": task.id, "completed": task.completed})
    return redirect(url_for('todo_index'))

@app.route('/delete/<int:task_id>', methods=['POST'])
def delete_task(task_id):
    task = Todo.query.get_or_404(task_id)
    db.session.delete(task)
    db.session.commit()
    if is_ajax(request):
        return jsonify({"status":"ok","task_id": task_id})
    return redirect(url_for('todo_index'))

@app.route('/edit/<int:task_id>', methods=['GET','POST'])
def edit_task(task_id):
    task = Todo.query.get_or_404(task_id)
    if request.method == 'POST':
        title = request.form.get('title','').strip()
        description = request.form.get('description','').strip()
        if title:
            task.title = title
            task.description = description or None
            db.session.commit()
            return redirect(url_for('todo_index'))
    return render_template('edit.html', task=task)

@app.route('/task/<int:task_id>', methods=['GET'])
def get_task(task_id):
    task = Todo.query.get_or_404(task_id)
    return jsonify({"status":"ok","task": task.to_dict()})

if __name__ == '__main__':
    # allow overriding host/port/debug via environment for flexibility
    host = os.environ.get('FLASK_HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', os.environ.get('FLASK_RUN_PORT', '5001')))
    debug = os.environ.get('FLASK_DEBUG', '1').lower() in ('1', 'true', 'yes')
    logger.info(f"Starting Flask app on {host}:{port} (debug={debug})")
    app.run(debug=debug, host=host, port=port)
