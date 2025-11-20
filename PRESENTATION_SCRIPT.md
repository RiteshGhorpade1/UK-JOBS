# Video Presentation Script (3-4 Minutes)
## Information Retrieval System for Employment and Skill Development Opportunities for Youth

---

## SLIDE 1: Introduction & SDG (30 seconds)

**[Display: Title slide with SDG 8 logo and system screenshot]**

"Hello, I'm presenting my Information Retrieval System for Employment and Skill Development Opportunities for Youth, which directly addresses **UN Sustainable Development Goal 8: Decent Work and Economic Growth**.

SDG 8 aims to promote sustained, inclusive economic growth, full and productive employment, and decent work for all. Specifically, Target 8.6 focuses on substantially reducing the proportion of youth not in employment, education, or training by 2020 and beyond.

My system tackles this challenge by helping young job seekers efficiently discover relevant employment opportunities and skill development resources through intelligent search technology."

---

## SLIDE 2: Information Access Problem (45 seconds)

**[Display: Screenshots showing typical job search challenges]**

"The information access problem facing youth job seekers today is significant:

**First**, traditional job search platforms rely on simple keyword matching, which fails to capture semantic relevance. A search for 'software developer' might miss relevant postings titled 'application engineer' or 'programmer,' despite these roles being functionally similar.

**Second**, many systems present results in chronological order or by arbitrary priority, rather than by relevance to the user's search query. This forces users to manually assess dozens or hundreds of listings to find suitable positions.

**Third**, existing platforms typically don't explain why certain jobs are recommended or how results are ranked, leaving users uncertain about whether they've found the best available options.

These limitations create barriers to employment, particularly for young people who may lack experience navigating complex job markets. My system addresses these challenges through advanced information retrieval techniques."

---

## SLIDE 3: System Design & Architecture (90 seconds)

**[Display: System architecture diagram showing components]**

"Let me walk you through the design of my system, covering both the front-end and back-end implementation.

**Back-End Architecture:**

The system is built using **Flask 3.1.2** as the web framework with **SQLAlchemy** for database management. Job postings are stored in a **SQLite database** with 198 indexed documents covering diverse employment sectors including healthcare, engineering, education, and administration.

The core ranking algorithm uses **BM25** - specifically the Okapi BM25 variant - which is a probabilistic information retrieval model. The BM25 formula considers both term frequency and inverse document frequency, with tuning parameters k1=1.5 for term saturation and b=0.75 for document length normalization.

The indexing process builds an inverted index with 205 unique tokens, extracting terms from job titles, descriptions, and locations. Tokenization uses regex pattern matching to identify words of length 2 or greater, converting everything to lowercase for case-insensitive matching.

**Front-End Implementation:**

The user interface is built with **Jinja2 templates** and vanilla **JavaScript** for dynamic interactions. Key features include:

- Real-time search with 300-millisecond debouncing to prevent excessive API calls
- AJAX requests to the /search_jobs endpoint returning JSON responses
- Client-side pagination showing configurable results per page (8, 16, 32, 64, or 200)
- RAG status color-coding: green for excellent matches (score ≥ 3.0), orange for fair matches (1.5-2.99), and red for weak matches (< 1.5)
- Date range filtering and source selection
- Query term highlighting in results
- Direct links to official Gov.UK job and skills resources

The CSS implements a responsive design with light/dark theme support and gradient effects for visual appeal."

---

## SLIDE 4: System Demonstration (75 seconds)

**[Display: Live system walkthrough - record your screen]**

"Now let me demonstrate the key functionalities of the system:

**1. Welcome Interface:**
When users first access the system, they're greeted with a clear description explaining the BM25 ranking technology and available resources. Links to Gov.UK Find a Job and National Careers Service are prominently displayed.

**2. Search Functionality:**
Let me search for 'data analyst'... 
[Type and execute search]

You can see the system instantly returns ranked results. The top result has a BM25 score of 3.78 and is correctly identified as highly relevant with a green badge. The system found 5 matching jobs and is displaying the first 8 results on this page.

Notice how the search terms 'data' and 'analyst' are highlighted in yellow in the job titles and descriptions, making it easy to see why each result was matched.

**3. Pagination:**
At the bottom, you can see pagination controls showing 'Page 1 of 1' since we have fewer than 8 results. Let me try a broader search... 'care'...
[Execute new search]

Now we see 'Showing 1-8 of 25 results' with active pagination buttons. I can click 'Next' to see more results, or change the page size dropdown to show 16 results per page instead.

**4. Score-Based Ranking:**
Look at the scores: the top results have scores of 1.997 (orange badges) indicating fair matches, while lower-ranked results would show red badges for weaker matches. This RAG color system helps users quickly assess result quality.

**5. Advanced Filtering:**
Users can filter by date range, selecting jobs posted within specific timeframes. The source dropdown allows filtering between indexed jobs and external resources.

**6. Retrieval Metadata:**
Each search returns not just results but also metadata including vocabulary suggestions and alternative skill development resources if no jobs are found.

This demonstrates a complete, user-friendly information retrieval system that makes job discovery efficient and transparent."

---

## SLIDE 5: Evaluation & Impact (45 seconds)

**[Display: Evaluation metrics table]**

"To validate system effectiveness, I implemented comprehensive evaluation metrics using five test queries with manual relevance judgments:

**Performance Metrics:**
- Mean Average Precision (MAP): **0.527**
- Mean NDCG@10: **0.542**
- Mean Precision@10: **0.300**
- Mean Recall@10: **0.590**

These metrics demonstrate good overall performance, with particularly strong results for specific queries like 'IT security' achieving perfect average precision of 1.000 and NDCG of 0.957.

**Data Quality Improvements:**
I performed systematic data cleaning, removing UI artifacts like 'Save to favourites' and 'Print this job' from 198 job descriptions. This reduced vocabulary size from 215 to 205 tokens and improved MAP by 39% - from 0.379 to 0.527.

**Real-World Impact:**
By providing relevant, ranked job results in under one second, the system reduces search time and cognitive load for young job seekers. The transparent scoring and color-coding builds user confidence, while integration with government resources ensures comprehensive support beyond just job listings."

---

## SLIDE 6: Conclusion & SDG Contribution (15 seconds)

**[Display: SDG 8 logo with system summary]**

"In conclusion, this Information Retrieval System directly contributes to SDG 8 by lowering barriers to employment for youth through intelligent search technology. By making job opportunities more discoverable and understandable, we move closer to the goal of decent work for all.

Thank you for watching this demonstration."

---

## PRESENTATION DELIVERY TIPS:

1. **Timing**: Practice to stay within 3-4 minutes. Speak clearly at moderate pace.

2. **Screen Recording**: 
   - Record actual system interaction during demonstration section
   - Show real searches with visible results
   - Demonstrate pagination and filtering live

3. **Visual Aids**:
   - Use the system's welcome screen for introduction
   - Show architecture diagram (can create in draw.io or similar)
   - Capture evaluation results from run_evaluation.py output
   - Display SDG 8 logo from UN website

4. **Emphasis Points**:
   - Pause after stating key metrics (MAP: 0.527)
   - Highlight the 39% improvement from data cleaning
   - Show color-coded scores clearly during demo

5. **File to Reference**:
   - Use screenshots from http://127.0.0.1:5001/jobs
   - Show evaluation output from terminal
   - Reference SDG8_Report.md for architecture details

---

## SCRIPT LENGTH CHECK:
- Slide 1: ~85 words (30 sec)
- Slide 2: ~125 words (45 sec)  
- Slide 3: ~240 words (90 sec)
- Slide 4: ~210 words (75 sec)
- Slide 5: ~125 words (45 sec)
- Slide 6: ~40 words (15 sec)

**Total: ~825 words = 3 minutes 40 seconds at moderate pace**

Perfect timing for 3-4 minute requirement!
