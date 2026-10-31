Integration tests cover full graphs with fake LLM providers, PostgreSQL/pgvector, Redis Streams, MinIO, and callback verification.

`test_jev_chat_api.py` exercises the chatbot over in-process HTTP and the disposable `ai_test` database:
clarification and follow-up history, real SQL retrieval/citations, provider failures at each JEV stage,
deadline handling, and expert review. Its sources are synthetic; LLM, JEV and embeddings are fake.
It makes no paid model calls and does not measure tax-answer quality. Run from `AI_service/`:

```powershell
.venv/Scripts/python.exe -X utf8 -m pytest tests/integration/test_jev_chat_api.py -q
```

The development PostgreSQL on port 5433 must be available. Fixtures recreate tables in `ai_test`;
never point `TEST_DATABASE_URL` at a production database.
