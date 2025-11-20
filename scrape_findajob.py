# scrape_findajob.py
# Usage: source .venv/bin/activate
#        python scrape_findajob.py --max 200
import requests, time, argparse, re
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlencode
from app import app, db, JobPosting, build_job_index  # reuses your app models
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("scrape_findajob")

BASE = "https://findajob.dwp.gov.uk"
SEARCH_PATH = "/search"

HEADERS = {
    "User-Agent":  "Mozilla/5.0 (compatible; FriendlyResearchBot/1.0)",
    "Accept-Language": "en-GB,en;q=0.9"
}
# polite delay (seconds) between requests
DELAY = 1

def fetch(url, session):
    try:
        r = session.get(url, timeout=15, headers=HEADERS)
        r.raise_for_status()
        return r.text
    except Exception as e:
        logger.warning("Failed to fetch %s: %s", url, e)
        return None

def parse_search_page(html):
    """Return list of job detail URLs found on a search results page"""
    soup = BeautifulSoup(html, "html.parser")
    links = []
    # the search results contain links like <a href="/details/12345">
    for a in soup.select("a[href^='/details/']"):
        href = a.get("href")
        if href:
            links.append(urljoin(BASE, href.split("?")[0]))
    # dedupe while preserving order
    seen = set(); out = []
    for u in links:
        if u not in seen:
            seen.add(u); out.append(u)
    return out

def parse_job_page(html, url):
    soup = BeautifulSoup(html, "html.parser")
    # selectors based on the find a job layout — tolerant fallbacks
    title_el = soup.find(["h1","h2"])
    title = title_el.get_text(strip=True) if title_el else ""

    # The description area often inside <div class="job-description"> or similar
    desc_el = soup.select_one("[data-testid='job-description'], .job-description, #description")
    if not desc_el:
        # fallback: pick big article/main text
        main = soup.find("main") or soup
        desc_el = main
    # get visible text, preserve newlines
    description = "\n".join([p.get_text(" ", strip=True) for p in desc_el.select("p,li,div")]) if desc_el else ""

    # location
    loc = ""
    loc_el = soup.find(lambda tag: tag.name in ("span","div") and "location" in (tag.get("class") or []) )
    if not loc_el:
        # fallback: look for text "Location" label
        label = soup.find(text=re.compile(r"Location", re.I))
        if label and label.parent:
            sibling = label.parent.find_next_sibling()
            if sibling:
                loc = sibling.get_text(strip=True)
    else:
        loc = loc_el.get_text(strip=True)

    # created/posted date
    created_at = None
    date_el = soup.find(text=re.compile(r"Added|Posted|Published|Date", re.I))
    if date_el:
        # try to get a date near this text
        parent = date_el.parent
        if parent:
            txt = parent.get_text(" ", strip=True)
            m = re.search(r"\d{1,2}\s\w+\s\d{4}|\d{4}-\d{2}-\d{2}", txt)
            if m:
                created_at = m.group(0)

    return {
        "title": title,
        "description": description,
        "location": loc,
        "source": "findajob",
        "url": url,
        "created_at": created_at
    }

def scrape(max_jobs=200, query=None, location=None, live=False, ingest_url=None, url_override=None, cookies=None):
    session = requests.Session()
    fetched = 0
    seen = set()
    page = 1
    # If cookies string provided, set Cookie header
    if cookies:
        # cookies expected as 'name=value; name2=value2'
        session.headers.update({'Cookie': cookies})
    while fetched < max_jobs:
        # ensure search uses explicit `w=` parameter (empty as requested)
        params = {"q": query or "", "page": page, "w": ""}
        if location:
            params["where"] = location
        if url_override and page == 1:
            # use the provided full URL for the first page
            search_url = url_override
        else:
            search_url = BASE + SEARCH_PATH + "?" + urlencode(params)
        logger.info("Fetching search page %s", search_url)
        html = fetch(search_url, session)
        if not html:
            logger.warning("No html for search page; stopping.")
            break
        job_links = parse_search_page(html)
        if not job_links:
            logger.info("No job links found on page %d; stopping.", page)
            break
        new_found = 0
        for jl in job_links:
            if fetched >= max_jobs:
                break
            if jl in seen:
                continue
            seen.add(jl)
            logger.info("Fetching job detail %s", jl)
            detail_html = fetch(jl, session)
            if not detail_html:
                time.sleep(DELAY); continue
            job = parse_job_page(detail_html, jl)
            if ingest_url:
                # POST job JSON to running server ingest endpoint
                jp_dict = {
                    "title": job["title"] or "No title",
                    "description": job["description"] or "",
                    "location": job["location"] or "",
                    "source": job["source"],
                    "url": job["url"],
                    "created_at": job.get("created_at") or ""
                }
                try:
                    r = session.post(ingest_url, json=jp_dict, timeout=15)
                    if r.status_code == 200:
                        try:
                            body = r.json()
                            if body.get('status') == 'ok' and body.get('added'):
                                fetched += 1; new_found += 1
                                logger.info("Ingested job via HTTP url=%s", jl)
                            else:
                                logger.debug("Ingest endpoint returned: %s", body)
                        except Exception:
                            logger.debug("Ingest endpoint returned non-json status %s", r.status_code)
                    else:
                        logger.warning("Ingest POST failed %s -> %s", ingest_url, r.status_code)
                except Exception as e:
                    logger.warning("Failed to POST to ingest url %s: %s", ingest_url, e)
            elif live:
                # Build a minimal job dict and add to in-memory index only
                temp_id = -int(time.time() * 1000) - fetched
                jp_dict = {
                    "id": temp_id,
                    "title": job["title"] or "No title",
                    "description": job["description"] or "",
                    "location": job["location"] or "",
                    "source": job["source"],
                    "url": job["url"],
                    "created_at": job.get("created_at") or ""
                }
                with app.app_context():
                    added = app.add_job_to_index(jp_dict)
                    if added:
                        fetched += 1; new_found += 1
                        logger.info("Live-indexed job id=%s title=%s", jp_dict['id'], jp_dict['title'][:60])
                    else:
                        logger.debug("Already indexed: %s", jl)
            else:
                # Save to DB
                with app.app_context():
                    # avoid duplicates by URL
                    existing = JobPosting.query.filter_by(url=jl).first()
                    if existing:
                        logger.debug("Already in DB: %s", jl)
                    else:
                        jp = JobPosting(
                            title=job["title"] or "No title",
                            description=job["description"] or None,
                            location=job["location"] or None,
                            source=job["source"],
                            url=job["url"]
                        )
                        db.session.add(jp); db.session.commit()
                        fetched += 1; new_found += 1
                        logger.info("Inserted job id=%s title=%s", jp.id, jp.title[:60])
            time.sleep(DELAY)
        if new_found == 0:
            logger.info("No new jobs on page %d; stopping.", page)
            break
        page += 1
    logger.info("Finished scraping. Total fetched=%d", fetched)
    # If nothing was fetched for the provided query, suggest the gov.uk skills page
    if fetched == 0:
        skills_url = "https://www.gov.uk/career-skills-and-training"
        if query:
            logger.info("No jobs found for query '%s'. See skills page: %s", query, skills_url)
        else:
            logger.info("No jobs found. See skills page: %s", skills_url)
        print(f"No jobs found for '{query or ''}'. See: {skills_url}")
    # rebuild index
    with app.app_context():
        build_job_index()
    return fetched

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--max", type=int, default=200, help="max jobs to scrape")
    parser.add_argument("--q", type=str, default="", help="query term")
    parser.add_argument("--loc", type=str, default="", help="location")
    parser.add_argument("--live", action="store_true", help="Don't write to DB; add jobs to in-memory index only")
    parser.add_argument("--ingest-url", type=str, default="", help="HTTP endpoint to POST job JSON to (e.g. http://127.0.0.1:5001/ingest_job)")
    parser.add_argument("--url", type=str, default="", help="Full search page URL to start from (overrides q/loc for first page)")
    parser.add_argument("--cookies", type=str, default="", help="Cookies to send with requests (format: 'name=value; name2=value2')")
    args = parser.parse_args()
    scrape(max_jobs=args.max, query=args.q, location=args.loc, live=args.live, ingest_url=(args.ingest_url or None), url_override=(args.url or None), cookies=(args.cookies or None))
    # If ingest-url was provided, pass it via environment or separate call.