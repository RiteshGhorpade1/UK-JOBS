#!/usr/bin/env python3
"""scripts/test_retrieval_evaluation.py

Test harness for evaluating retrieval effectiveness with sample queries and relevance judgments.

Usage:
    python scripts/test_retrieval_evaluation.py
"""
import os
import sys

# Ensure repo root is importable
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import (
    app, 
    tokenize, 
    score_jobs_bm25, 
    score_jobs_tfidf,
    calculate_precision_at_k,
    calculate_recall_at_k,
    calculate_average_precision,
    calculate_ndcg_at_k
)

# Test queries with manually judged relevant documents (example data)
# In practice, you would collect these through user studies or expert judgments
TEST_QUERIES = [
    {
        "query": "data analyst",
        "relevant_docs": [102, 145, 191, 122, 116],  # Example relevant doc IDs
        "relevance_scores": {  # 0-5 scale (5=highly relevant)
            102: 5, 145: 4, 191: 4, 122: 3, 116: 3
        }
    },
    {
        "query": "software engineer python",
        "relevant_docs": [81, 98, 99, 100, 208],
        "relevance_scores": {
            81: 5, 98: 5, 99: 4, 100: 4, 208: 3
        }
    },
    {
        "query": "network engineer",
        "relevant_docs": [82, 85, 88, 181, 193],
        "relevance_scores": {
            82: 5, 85: 5, 88: 4, 181: 4, 193: 3
        }
    },
    {
        "query": "database administrator",
        "relevant_docs": [189, 222, 258],
        "relevance_scores": {
            189: 5, 222: 5, 258: 4
        }
    },
    {
        "query": "IT support technician",
        "relevant_docs": [111, 119, 139, 148, 179],
        "relevance_scores": {
            111: 5, 119: 5, 139: 4, 148: 4, 179: 3
        }
    }
]


def run_evaluation():
    """Run retrieval evaluation on test queries."""
    
    print("=" * 70)
    print("RETRIEVAL SYSTEM EVALUATION")
    print("=" * 70)
    
    with app.app_context():
        # Check which model is active
        use_bm25 = getattr(app, "job_use_bm25", False)
        model_name = "BM25" if use_bm25 else "TF-IDF"
        n_docs = getattr(app, "job_N_indexed", 0)
        
        print(f"\nRetrieval Model: {model_name}")
        print(f"Indexed Documents: {n_docs}")
        print(f"Test Queries: {len(TEST_QUERIES)}")
        print("-" * 70)
        
        # Aggregate metrics across all queries
        all_p10 = []
        all_r10 = []
        all_ap = []
        all_ndcg10 = []
        
        for i, test_case in enumerate(TEST_QUERIES, 1):
            query = test_case["query"]
            relevant_docs = set(test_case["relevant_docs"])
            relevance_scores = test_case["relevance_scores"]
            
            print(f"\nQuery {i}: '{query}'")
            print(f"  Relevant docs in collection: {len(relevant_docs)}")
            
            # Tokenize and score
            tokens = tokenize(query)
            if use_bm25:
                scored_pairs = score_jobs_bm25(tokens, top_k=100)
            else:
                scored_pairs = score_jobs_tfidf(tokens, top_k=100)
            
            # Convert to results format expected by evaluation functions
            results = []
            for doc_id, score in scored_pairs:
                doc = app.job_docs_by_id.get(doc_id)
                if doc:
                    results.append({"score": float(score), "doc": doc})
            
            # Calculate metrics
            p_at_10 = calculate_precision_at_k(results, relevant_docs, k=10)
            r_at_10 = calculate_recall_at_k(results, relevant_docs, k=10)
            avg_precision = calculate_average_precision(results, relevant_docs)
            ndcg_at_10 = calculate_ndcg_at_k(results, relevance_scores, k=10)
            
            all_p10.append(p_at_10)
            all_r10.append(r_at_10)
            all_ap.append(avg_precision)
            all_ndcg10.append(ndcg_at_10)
            
            # Show top-10 results
            print(f"  Top-10 Results:")
            for rank, result in enumerate(results[:10], 1):
                doc_id = result['doc']['id']
                title = result['doc']['title'][:60]
                score = result['score']
                is_relevant = "✓" if doc_id in relevant_docs else " "
                rel_score = relevance_scores.get(doc_id, 0)
                print(f"    {rank:2d}. [{is_relevant}] (score={score:.3f}, rel={rel_score}) {title}")
            
            # Display metrics
            print(f"\n  Metrics:")
            print(f"    Precision@10: {p_at_10:.3f}")
            print(f"    Recall@10:    {r_at_10:.3f}")
            print(f"    Avg Precision: {avg_precision:.3f}")
            print(f"    NDCG@10:      {ndcg_at_10:.3f}")
        
        # Calculate and display aggregate metrics
        print("\n" + "=" * 70)
        print("AGGREGATE METRICS (Mean across all queries)")
        print("=" * 70)
        print(f"Mean Precision@10:       {sum(all_p10) / len(all_p10):.3f}")
        print(f"Mean Recall@10:          {sum(all_r10) / len(all_r10):.3f}")
        print(f"Mean Average Precision:  {sum(all_ap) / len(all_ap):.3f}")
        print(f"Mean NDCG@10:            {sum(all_ndcg10) / len(all_ndcg10):.3f}")
        print("=" * 70)
        
        # Additional analysis
        print("\n" + "=" * 70)
        print("EVALUATION SUMMARY")
        print("=" * 70)
        print(f"✓ Total queries tested: {len(TEST_QUERIES)}")
        print(f"✓ Average relevant docs per query: {sum(len(t['relevant_docs']) for t in TEST_QUERIES) / len(TEST_QUERIES):.1f}")
        print(f"✓ Retrieval model: {model_name}")
        
        # Interpretation guide
        print("\nInterpretation Guide:")
        print("  Precision@10: What fraction of top-10 results are relevant")
        print("  Recall@10:    What fraction of all relevant docs appear in top-10")
        print("  Avg Precision: Overall quality considering ranking position")
        print("  NDCG@10:      Quality accounting for graded relevance (0-5 scale)")
        print("\nNote: These metrics are based on manual relevance judgments.")
        print("      Update TEST_QUERIES with your own judgments for accurate evaluation.")
        print("=" * 70)


def interactive_relevance_judgment():
    """Interactive mode to help create relevance judgments for new queries."""
    print("\n" + "=" * 70)
    print("INTERACTIVE RELEVANCE JUDGMENT MODE")
    print("=" * 70)
    print("This tool helps you create relevance judgments for evaluation.\n")
    
    query = input("Enter a test query (or press Enter to skip): ").strip()
    if not query:
        print("Skipped.")
        return
    
    with app.app_context():
        use_bm25 = getattr(app, "job_use_bm25", False)
        tokens = tokenize(query)
        
        if use_bm25:
            scored_pairs = score_jobs_bm25(tokens, top_k=20)
        else:
            scored_pairs = score_jobs_tfidf(tokens, top_k=20)
        
        results = []
        for doc_id, score in scored_pairs:
            doc = app.job_docs_by_id.get(doc_id)
            if doc:
                results.append({"score": float(score), "doc": doc})
        
        print(f"\nTop-20 results for '{query}':\n")
        relevant_ids = []
        relevance_scores = {}
        
        for rank, result in enumerate(results[:20], 1):
            doc_id = result['doc']['id']
            title = result['doc']['title'][:70]
            score = result['score']
            
            print(f"{rank:2d}. (ID={doc_id}, score={score:.3f})")
            print(f"    {title}")
            
            judgment = input("    Relevance (0-5, or Enter to skip): ").strip()
            if judgment and judgment.isdigit():
                rel = int(judgment)
                if 1 <= rel <= 5:
                    relevant_ids.append(doc_id)
                    relevance_scores[doc_id] = rel
        
        # Generate code snippet
        if relevant_ids:
            print("\n" + "-" * 70)
            print("Add this to TEST_QUERIES in the script:")
            print("-" * 70)
            print("    {")
            print(f'        "query": "{query}",')
            print(f'        "relevant_docs": {relevant_ids},')
            print(f'        "relevance_scores": {relevance_scores}')
            print("    },")
            print("-" * 70)


def main():
    """Main entry point."""
    import argparse
    parser = argparse.ArgumentParser(description="Evaluate retrieval system effectiveness")
    parser.add_argument('--interactive', '-i', action='store_true', 
                       help='Interactive mode to create relevance judgments')
    args = parser.parse_args()
    
    if args.interactive:
        interactive_relevance_judgment()
    else:
        run_evaluation()


if __name__ == '__main__':
    main()
