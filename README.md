# Resumable Library API Ingestion

Stage a synthetic two-page public-library feed from a loopback HTTP API into SQLite. A transaction commits the page's upserts and cursor together. Bounded retries cover temporary transport errors and selected HTTP statuses.

Run `python demo.py` with Python 3.12 or later. The demo stops after one committed page, closes and reopens the staging database, retries a simulated 503, and resumes at the saved cursor. Overlapping records upsert by book ID, and a completed replay performs zero requests.

Expected output is three unique books and HTTP requests for start, second, and second again. See [captured output](example-output.txt). The demo runs one consumer.
