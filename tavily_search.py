from tavily import TavilyClient
import os

api_key = os.getenv("TAVILY_API_KEY")
if not api_key:
    raise ValueError("TAVILY_API_KEY is not set.")

client = TavilyClient(api_key=api_key)

def search_web(query, max_results=5):
    response = client.search(
        query=query,
        search_depth="advanced",
        max_results=max_results
    )

    results = []
    for r in response.get("results", []):
        results.append({
            "title": r.get("title", "No title"),
            "url": r.get("url", ""),
            "content": r.get("content", "")
        })

    return results