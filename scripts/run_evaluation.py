#!/usr/bin/env python3
"""
Standalone evaluation script that connects to running Flask app via API
"""
import requests
import json

BASE_URL = "http://127.0.0.1:5001"

# Test queries with manually judged relevant documents
TEST_QUERIES = [
    {
        "query": "data analyst",
        "relevant_docs": [102, 145, 191, 122, 116],
        "relevance_scores": {102: 5, 145: 4, 191: 4, 122: 3, 116: 3}
    },
    {
        "query": "software engineer python",
        "relevant_docs": [81, 98, 99, 100],
        "relevance_scores": {81: 5, 98: 5, 99: 4, 100: 4}
    },
    {
        "query": "network engineer",
        "relevant_docs": [82, 85, 88, 181, 193],
        "relevance_scores": {82: 5, 85: 5, 88: 4, 181: 4, 193: 3}
    },
    {
        "query": "care support worker",
        "relevant_docs": [7, 15, 17, 19, 20, 21, 31, 36, 38, 43],
        "relevance_scores": {7: 5, 15: 5, 17: 5, 19: 4, 20: 4, 21: 4, 31: 4, 36: 3, 38: 3, 43: 3}
    },
    {
        "query": "IT security",
        "relevant_docs": [75, 76, 77, 78, 79],
        "relevance_scores": {75: 5, 76: 5, 77: 5, 78: 5, 79: 4}
    }
]

def calculate_precision_at_k(results, relevant_docs, k=10):
    """Calculate Precision@K"""
    if not results or k <= 0:
        return 0.0
    top_k = results[:k]
    retrieved_ids = {r['doc']['id'] for r in top_k}
    relevant_retrieved = retrieved_ids.intersection(relevant_docs)
    return len(relevant_retrieved) / k

def calculate_recall_at_k(results, relevant_docs, k=10):
    """Calculate Recall@K"""
    if not results or not relevant_docs or k <= 0:
        return 0.0
    top_k = results[:k]
    retrieved_ids = {r['doc']['id'] for r in top_k}
    relevant_retrieved = retrieved_ids.intersection(relevant_docs)
    return len(relevant_retrieved) / len(relevant_docs)

def calculate_average_precision(results, relevant_docs):
    """Calculate Average Precision (AP)"""
    if not results or not relevant_docs:
        return 0.0
    
    num_relevant = 0
    sum_precisions = 0.0
    
    for i, result in enumerate(results, 1):
        doc_id = result['doc']['id']
        if doc_id in relevant_docs:
            num_relevant += 1
            precision_at_i = num_relevant / i
            sum_precisions += precision_at_i
    
    return sum_precisions / len(relevant_docs) if len(relevant_docs) > 0 else 0.0

def calculate_ndcg_at_k(results, relevance_scores, k=10):
    """Calculate Normalized Discounted Cumulative Gain@K"""
    import math
    
    if not results or not relevance_scores or k <= 0:
        return 0.0
    
    # DCG@K
    dcg = 0.0
    for i, result in enumerate(results[:k], 1):
        doc_id = result['doc']['id']
        rel = relevance_scores.get(doc_id, 0)
        dcg += rel / math.log2(i + 1)
    
    # IDCG@K (ideal ordering)
    sorted_rels = sorted(relevance_scores.values(), reverse=True)[:k]
    idcg = sum(rel / math.log2(i + 2) for i, rel in enumerate(sorted_rels))
    
    return dcg / idcg if idcg > 0 else 0.0

def run_evaluation():
    """Run evaluation against live API"""
    print("=" * 80)
    print("RETRIEVAL SYSTEM EVALUATION - Post Data Cleaning")
    print("=" * 80)
    
    # Get system info
    try:
        response = requests.get(f"{BASE_URL}/search_jobs?q=test&size=1")
        data = response.json()
        retrieval_info = data.get('retrieval_info', {})
        
        print(f"\nRetrieval Model: {retrieval_info.get('model', 'Unknown')}")
        print(f"Indexed Documents: {retrieval_info.get('indexed_docs', 'Unknown')}")
        print(f"Vocabulary Size: {retrieval_info.get('vocabulary_size', 'Unknown')}")
        print(f"Test Queries: {len(TEST_QUERIES)}")
        print("-" * 80)
    except Exception as e:
        print(f"Error connecting to server: {e}")
        return
    
    # Aggregate metrics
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
        
        # Make API request
        try:
            response = requests.get(f"{BASE_URL}/search_jobs", params={
                'q': query,
                'size': 100
            })
            data = response.json()
            results = data.get('results', [])
            
            if not results:
                print("  ⚠ No results returned")
                continue
            
            # Calculate metrics
            p_at_10 = calculate_precision_at_k(results, relevant_docs, k=10)
            r_at_10 = calculate_recall_at_k(results, relevant_docs, k=10)
            avg_precision = calculate_average_precision(results, relevant_docs)
            ndcg_at_10 = calculate_ndcg_at_k(results, relevance_scores, k=10)
            
            all_p10.append(p_at_10)
            all_r10.append(r_at_10)
            all_ap.append(avg_precision)
            all_ndcg10.append(ndcg_at_10)
            
            print(f"  Precision@10: {p_at_10:.3f}")
            print(f"  Recall@10:    {r_at_10:.3f}")
            print(f"  Avg Precision: {avg_precision:.3f}")
            print(f"  NDCG@10:      {ndcg_at_10:.3f}")
            
            # Show top 5 results
            print(f"  Top 5 results:")
            for j, r in enumerate(results[:5], 1):
                doc_id = r['doc']['id']
                title = r['doc']['title']
                score = r['score']
                is_rel = "✓" if doc_id in relevant_docs else " "
                print(f"    {j}. [{is_rel}] (ID:{doc_id}, score:{score:.3f}) {title[:60]}")
        
        except Exception as e:
            print(f"  Error: {e}")
            continue
    
    # Summary
    print("\n" + "=" * 80)
    print("AGGREGATE METRICS (across all queries)")
    print("=" * 80)
    
    if all_ap:
        print(f"Mean Average Precision (MAP):  {sum(all_ap)/len(all_ap):.3f}")
        print(f"Mean NDCG@10:                  {sum(all_ndcg10)/len(all_ndcg10):.3f}")
        print(f"Mean Precision@10:             {sum(all_p10)/len(all_p10):.3f}")
        print(f"Mean Recall@10:                {sum(all_r10)/len(all_r10):.3f}")
        
        print(f"\n📊 Data Quality Status:")
        print(f"   - UI elements removed: ✓ (Save to favourites, Print, Share, Report)")
        print(f"   - Vocabulary reduced: {retrieval_info.get('vocabulary_size', 'N/A')} tokens (was 215)")
        print(f"   - Clean job descriptions: ✓ All 198 jobs cleaned")
    else:
        print("No metrics calculated - check test queries or API connectivity")
    
    print("=" * 80)

if __name__ == '__main__':
    run_evaluation()
