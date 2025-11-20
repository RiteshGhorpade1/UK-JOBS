"""
Clean job descriptions by removing scraped website UI elements
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import re
from app import app, db, JobPosting

# Patterns to remove from descriptions
PATTERNS_TO_REMOVE = [
    r'Save to favourites\s*',
    r'Print this job\s*',
    r'Share this job via email\s*',
    r'Report this job\s*',
]

def clean_description(text):
    """Remove unwanted patterns from job description"""
    if not text:
        return text
    
    cleaned = text
    for pattern in PATTERNS_TO_REMOVE:
        cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)
    
    # Remove extra whitespace
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned

def main():
    with app.app_context():
        jobs = JobPosting.query.all()
        updated_count = 0
        
        for job in jobs:
            original_desc = job.description
            cleaned_desc = clean_description(original_desc)
            
            if original_desc != cleaned_desc:
                job.description = cleaned_desc
                updated_count += 1
                print(f"Cleaned job ID {job.id}: {job.title}")
        
        if updated_count > 0:
            db.session.commit()
            print(f"\n✓ Updated {updated_count} job descriptions")
            
            # Rebuild the search index
            from app import build_job_index
            build_job_index()
            print("✓ Rebuilt search index")
        else:
            print("No jobs needed cleaning")

if __name__ == '__main__':
    main()
