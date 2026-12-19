"""Fetch books from the Open Library API, store them in SQLite and print them.

Usage:
    python books/fetch_books.py
    python books/fetch_books.py --query "data science" --limit 30 --db books.db
"""

import argparse
import logging
import sqlite3
import sys

import requests

API_URL = "https://openlibrary.org/search.json"

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id               INTEGER PRIMARY KEY,
    title            TEXT    NOT NULL,
    author           TEXT    NOT NULL,
    publication_year INTEGER,
    UNIQUE (title, author)
);
"""

log = logging.getLogger("books")


def fetch_books(query: str, limit: int) -> list[dict]:
    """Return the raw book records the API gives for a search query."""
    params = {
        "q": query,
        "limit": limit,
        "fields": "title,author_name,first_publish_year",
    }
    response = requests.get(API_URL, params=params, timeout=15)
    response.raise_for_status()
    return response.json().get("docs", [])


def parse_books(docs: list[dict]) -> list[tuple[str, str, int | None]]:
    """Turn API records into (title, author, year) rows, skipping ones without a title."""
    books = []
    for doc in docs:
        title = (doc.get("title") or "").strip()
        if not title:
            continue
        authors = doc.get("author_name") or ["Unknown"]
        year = doc.get("first_publish_year")
        books.append((title, ", ".join(authors), year if isinstance(year, int) else None))
    return books


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


def save_books(conn: sqlite3.Connection, books: list[tuple]) -> int:
    """Insert books, ignoring ones already stored. Returns how many rows were new."""
    before = conn.total_changes
    with conn:
        conn.executemany(
            "INSERT OR IGNORE INTO books (title, author, publication_year) VALUES (?, ?, ?)",
            books,
        )
    return conn.total_changes - before


def load_books(conn: sqlite3.Connection) -> list[tuple]:
    return conn.execute(
        "SELECT title, author, publication_year FROM books "
        "ORDER BY publication_year IS NULL, publication_year, title"
    ).fetchall()


def shorten(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 3] + "..."


def display_books(rows: list[tuple]) -> None:
    if not rows:
        print("No books stored yet.")
        return
    print(f"{'Year':<6} {'Title':<50} Author")
    print("-" * 90)
    for title, author, year in rows:
        print(f"{year or '-':<6} {shorten(title, 50):<50} {shorten(author, 32)}")
    print(f"\n{len(rows)} books in the database.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch books from Open Library into SQLite.")
    parser.add_argument("--query", default="python programming", help="search terms")
    parser.add_argument("--limit", type=int, default=20, help="number of books to fetch")
    parser.add_argument("--db", default="books.db", help="SQLite database file")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    try:
        docs = fetch_books(args.query, args.limit)
    except requests.RequestException as exc:
        log.error("Could not fetch books from the API: %s", exc)
        sys.exit(1)

    books = parse_books(docs)
    log.info("Fetched %d books for '%s'", len(books), args.query)

    conn = sqlite3.connect(args.db)
    try:
        init_db(conn)
        added = save_books(conn, books)
        log.info("Stored %d new books (%d skipped as duplicates)", added, len(books) - added)
        display_books(load_books(conn))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
