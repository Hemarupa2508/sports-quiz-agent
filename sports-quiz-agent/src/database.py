"""
database.py
-----------
Handles all interactions with our local vector database (ChromaDB).
Responsible for:
  1. Initializing a persistent ChromaDB client (data survives restarts).
  2. Loading offline sports facts from data/sports_facts.json and
     converting them into vector embeddings for semantic search.
  3. Querying the database for facts relevant to a given sport.
"""

# --- Optional fix for older/broken sqlite3 builds (common on some
# Linux distros and Streamlit Cloud). Safe to leave in even if you
# don't need it locally. Requires `pip install pysqlite3-binary`.
try:
    __import__("pysqlite3")
    import sys
    sys.modules["sqlite3"] = sys.modules.pop("pysqlite3")
except ImportError:
    pass

import os
import json

try:
    import chromadb
    from chromadb.utils import embedding_functions
    CHROMA_AVAILABLE = True
except Exception as exc:
    chromadb = None
    embedding_functions = None
    CHROMA_AVAILABLE = False
    CHROMA_IMPORT_ERROR = exc

COLLECTION_NAME = "sports_history"
DEFAULT_JSON_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "sports_facts.json",
)


def _load_facts_from_json(json_file_path: str = DEFAULT_JSON_PATH):
    """Loads sports facts from the local JSON file."""
    if not os.path.exists(json_file_path):
        return []

    with open(json_file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _query_local_facts(sport: str, query_text: str, n_results: int = 2):
    """Falls back to a simple keyword-based search over the local JSON facts."""
    facts_list = _load_facts_from_json()
    matching_facts = []
    normalized_sport = sport.lower()
    normalized_query = query_text.lower()

    for item in facts_list:
        if item.get("sport", "").lower() != normalized_sport:
            continue

        fact_text = item.get("fact", "")
        fact_lower = fact_text.lower()
        if not normalized_query or any(term in fact_lower for term in normalized_query.split()):
            matching_facts.append(fact_text)

    if not matching_facts:
        matching_facts = [
            item.get("fact", "")
            for item in facts_list
            if item.get("sport", "").lower() == normalized_sport
        ]

    return matching_facts[:n_results]


def get_chroma_client():
    """Initializes and returns a persistent ChromaDB client saving to disk."""
    if not CHROMA_AVAILABLE:
        return None
    return chromadb.PersistentClient(path="./chroma_db")


def _get_collection(client):
    """Fetches (or creates) the sports_history collection with a
    consistent embedding function so queries and inserts always match."""
    if not CHROMA_AVAILABLE or client is None:
        return None

    embedding_fn = embedding_functions.DefaultEmbeddingFunction()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn,
    )


def setup_and_populate_db(json_file_path: str = DEFAULT_JSON_PATH):
    """
    Reads the offline JSON facts, creates a collection, and populates it.
    Safe to call multiple times -- it skips re-inserting if data already
    exists, so this can run every time the app starts up.
    """
    if not CHROMA_AVAILABLE:
        print("ChromaDB is unavailable in this environment; using local JSON facts instead.")
        return None

    client = get_chroma_client()
    collection = _get_collection(client)

    if collection.count() > 0:
        print(f"Database already populated with {collection.count()} facts.")
        return collection

    if not os.path.exists(json_file_path):
        print(f"Error: Raw fact data file not found at {json_file_path}")
        return collection

    facts_list = _load_facts_from_json(json_file_path)

    documents, metadata_list, ids = [], [], []
    for idx, item in enumerate(facts_list):
        documents.append(item["fact"])
        # Storing metadata lets us filter queries by sport later.
        metadata_list.append({"sport": item["sport"]})
        ids.append(f"fact_{idx}")

    collection.add(documents=documents, metadatas=metadata_list, ids=ids)
    print(f"Successfully vectorized and stored {len(documents)} facts.")
    return collection


def query_historic_facts(sport: str, query_text: str, n_results: int = 2):
    """
    Queries ChromaDB for historic documents relating to a sport.
    Filters results so we only get facts tagged with the selected sport.
    """
    if not CHROMA_AVAILABLE:
        return _query_local_facts(sport, query_text, n_results)

    client = get_chroma_client()
    collection = _get_collection(client)

    if collection is None or collection.count() == 0:
        return _query_local_facts(sport, query_text, n_results)

    try:
        results = collection.query(
            query_texts=[query_text],
            n_results=n_results,
            where={"sport": sport},
        )
        return results.get("documents", [[]])[0]
    except Exception as exc:
        print(f"ChromaDB query failed, falling back to local JSON facts: {exc}")
        return _query_local_facts(sport, query_text, n_results)
