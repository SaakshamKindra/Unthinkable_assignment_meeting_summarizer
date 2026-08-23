# MinuteMind — AI Meeting Summarizer

Upload a meeting recording and receive a transcript plus an action-oriented, structured meeting brief.

## Features

- Audio validation: extension, browser-provided MIME type, empty file, and 24 MB limit.
- OpenAI speech-to-text and JSON-schema constrained summary output.
- Concise summary, decisions, action items with owner/due date, risks/open questions, and transcript.
- FastAPI serves the API and frontend from one deployable service.
- Temporary audio is deleted immediately after processing; no meeting data is persisted.

## Local setup

1. On macOS, install Python 3.11 or later. If you do not have Homebrew, install it from `brew.sh`; then run:
   ```bash
   brew install python@3.11
   ```
   Confirm it is available:
   ```bash
   python3 --version
   ```
   Create and activate a virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. Install packages:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env`, then put your API key and the model identifiers available to your account in the three values. Never place these values in frontend JavaScript or commit `.env`.
4. Start the app:
   ```bash
   uvicorn app.main:app --reload
   ```
5. Open `http://127.0.0.1:8000`. API documentation is at `/docs`.

## Test plan

Record a 30–60 second mock meeting in your phone recorder, export it as MP3/M4A, and upload it. Include a decision, owner, and due date, for example: “Priya will prepare the dashboard draft by Friday.” Verify those appear in the right fields. Also test an unsupported file and a file larger than 24 MB to demonstrate graceful errors.

## Deploy on Render

1. Create a GitHub repository and push this folder.
2. In Render, select **New → Blueprint**, connect the repository, and approve `render.yaml`.
3. Add `OPENAI_API_KEY` in Render's environment variables page. It must remain secret.
4. Deploy. Render supplies `PORT`; the start command already uses it. Open the generated URL and test `/health`.

## Security and production notes

- This assignment accepts one request synchronously. For long recordings, use a queue/worker and object storage with expiring URLs.
- Audio is kept only in an OS temporary file and removed in `finally`, including when the API fails.
- The front end never receives an API key. Restrict allowed origins if you later split frontend/backend; add authentication and rate limits before public launch.
- Validate by file signature too (for example with `python-magic`) for a higher-security production service; MIME types and extensions are not fully trustworthy.
- Obtain permission before uploading recordings. Meeting audio can contain personal/confidential information.

## Suggested demo video (2–3 minutes)

1. State the problem and show the clean upload page.
2. Upload your short sample recording and point out the loading state.
3. Walk through transcript, decision, action item, and open-question results.
4. Briefly show `app/main.py`: validation, temporary-file deletion, and strict JSON schema.
5. Show the deployed URL and `/health` endpoint.
