# Resumable Library API Ingestion

Stage a synthetic two-page public-library feed from a loopback HTTP API into SQLite. A transaction commits the page's upserts and cursor together. Bounded retries cover temporary transport errors and selected HTTP statuses.

Run `python demo.py` with Python 3.12 or later. The demo stops after one committed page, closes and reopens the staging database, retries a simulated 503, and resumes at the saved cursor. Overlapping records upsert by book ID, and a completed replay performs zero requests.

Expected output is three unique books and HTTP requests for start, second, and second again. See [captured output](example-output.txt). The demo runs one consumer.

## Architecture

```mermaid
flowchart LR
    API["Local paginated API"] --> Client["Python ingestion"]
    Client --> DB["SQLite transaction"]
    DB --> Books["Books table"]
    DB --> Cursor["Checkpoint table"]
    Cursor --> Client
```

## Recovery walkthrough

| Step | What the demo verifies |
| --- | --- |
| Load the first page | Two books and the next cursor are committed together. The demo stops after this commit. |
| Reopen the database | Ingestion reads the saved cursor and requests the second page. The first request returns a simulated HTTP 503 and succeeds on retry. |
| Commit the second page | A repeated book ID is updated and one new book is inserted. The final cursor is empty. |
| Run the completed load again | No HTTP requests are made and the database still holds three unique books. |

```text
HTTP requests: ['start', 'second', 'second']
Staged books: [(1, 'Atlas'), (2, 'Rivers'), (3, 'Clouds')]
```
