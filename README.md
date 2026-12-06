# CodeFix AI — public deployment starter

Includes student registration/login, code analysis UI, Gemini API integration, practice exercises, analysis history, and mobile-responsive pages.

## Deploy publicly with Render
1. Extract this ZIP.
2. Create a GitHub repository and upload all extracted files.
3. Sign in to Render and select **New → Web Service**.
4. Connect the GitHub repository.
5. Use build command `pip install -r requirements.txt` and start command `gunicorn app:app`.
6. In Render Environment settings, add `GEMINI_API_KEY` with your own private API key. Do not put the key in frontend files or share it.
7. Deploy. Render gives you a public `https://...onrender.com` address that opens on other phones.

## Important
This starter uses SQLite. Free hosting storage may be temporary; account and history data can reset after a restart or redeploy. For a permanent public service, connect a managed PostgreSQL database before real users rely on saved data. This is a student demo: use project-only usernames/passwords, not personal credentials.

Submitted code is analyzed as text and is not executed by the server. Without a Gemini API key, only limited preliminary checks run. AI suggestions can be wrong; verify them. Add CSRF protection, rate limiting, monitoring, a managed database, and a privacy notice before production use.
