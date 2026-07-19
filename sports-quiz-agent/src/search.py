"""
search.py
---------
Handles live web search using duckduckgo-search so the agent can pull
in recent news/results that a static local database wouldn't know about
(e.g. "who won last night's match").
"""

from duckduckgo_search import DDGS


def get_live_news_context(sport_name: str, max_results: int = 3) -> str:
    """
    Searches the live web for recent sport news, matches, or events.
    Returns a unified text block of the top search snippets, or a
    graceful fallback message if the search fails (no internet, rate
    limit, etc.) so the rest of the pipeline doesn't crash.
    """
    search_query = (
        f"{sport_name} latest tournament results championship winners news 2026"
    )
    retrieved_texts = []

    print(f"Executing web search for: '{search_query}'...")
    try:
        with DDGS() as ddgs:
            results = ddgs.text(search_query, max_results=max_results)

            for index, r in enumerate(results, start=1):
                title = r.get("title", "No Title")
                snippet = r.get("body", "No Snippet Content Available")
                retrieved_texts.append(
                    f"Web Source {index}: {title}\nSnippet: {snippet}"
                )

    except Exception as e:
        print(f"Web Search fell back or failed: {e}")
        return "No recent search engine updates available due to system connectivity."

    if not retrieved_texts:
        return "No recent web results were found for this sport."

    return "\n\n".join(retrieved_texts)
