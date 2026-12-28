# Profile AI Agent

## Architecture

- `streamlit_app.py`: presentation and session orchestration.
- `profile_ai/config.py`: environment-backed typed configuration.
- `profile_ai/resume_parser.py`: resume ingestion.
- `profile_ai/chunking.py`: deterministic document chunking.
- `profile_ai/infrastructure.py`: FastEmbed and remote/self-hosted Qdrant adapter.
- `profile_ai/agent.py`: LangGraph retrieve-and-answer workflow with Groq.
- `profile_ai/email_service.py`: SMTP delivery and mail fallback.

The UI does not connect directly to Qdrant or Groq. Resume text is chunked, embedded locally, and stored in the configured Qdrant collection. Profile data is isolated in Qdrant by `profile_id`.

## Local setup

```powershell
Copy-Item .env.example .env
# Set GROQ_API_KEY and update QDRANT_URL/QDRANT_API_KEY
uv sync
uv run streamlit run streamlit_app.py
```

To run self-hosted Qdrant locally:

```powershell
docker compose up -d qdrant
```

Use `http://localhost:6333` for `QDRANT_URL`. `QDRANT_API_KEY` is optional for an unsecured local instance and should be set for Qdrant Cloud or an authenticated deployment.

## Production

- Set `APP_URL` to the public HTTPS application URL.
- Use HTTPS for Streamlit and Qdrant.
- Store secrets in the deployment platform's secret manager or an env file, never in source control.
- Use a persistent/authenticated Qdrant deployment for shared profile URLs.
- Configure SMTP credentials or provide a mail-client fallback.
- Put Streamlit behind HTTPS authentication/reverse proxying if profiles are private or restricted.
