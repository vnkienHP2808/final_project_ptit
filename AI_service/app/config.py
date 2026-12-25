from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_ROOT = Path(__file__).resolve().parents[1]  # AI_service/
PROJECT_ROOT = SERVICE_ROOT.parent  # the repository: one .env for the whole project (13/11)
# The legacy AI_service/.env is still read on a machine that has not moved to the root file; the root file is read
# last, so it wins. Paths are absolute: the settings no longer depend on the directory a command is started from.
ENV_FILES = (SERVICE_ROOT / ".env", PROJECT_ROOT / ".env")


def ai_env(name: str) -> AliasChoices:
    """AI_<NAME> first: the shared root .env also holds the backend's own MINIO_* settings."""
    return AliasChoices(f"AI_{name}", name)


class Settings(BaseSettings):
    """Runtime configuration; secrets remain outside source control."""

    model_config = SettingsConfigDict(env_file=ENV_FILES, extra="ignore", populate_by_name=True)

    app_name: str = "AI Service"
    app_env: str = "development"
    internal_jwt_secret: str = "change-me"
    internal_jwt_issuer: str = "spring-boot"
    internal_jwt_ttl_seconds: int = 3600
    callback_jwt_audience: str = "spring-boot"
    callback_jwt_secret: str | None = Field(default=None, repr=False)  # falls back to INTERNAL_JWT_SECRET
    callback_retry_delays: list[float] = Field(default_factory=lambda: [10, 20, 40, 80, 160, 300])
    # Group -> Java role codes; only the named groups override app.auth.DEFAULT_ROLE_POLICY.
    ai_role_policy: dict[str, list[str]] = Field(default_factory=dict)
    allow_service_principals: bool | None = None  # None: only in development environments
    chat_idempotency_ttl_hours: int = Field(default=24, ge=1)
    chat_session_lock_margin_seconds: float = Field(default=15.0, ge=0)
    legal_upload_max_bytes: int = Field(default=20 * 1024 * 1024, gt=0)  # legal corpus uploads (spec 6.1)
    # Scanned legal PDFs are transcribed page by page by the vision model when staged (ingestion/ocr.py); every page is
    # a paid call, so a longer scan is refused and the reviewer finds a text version instead. 0 turns transcription off.
    legal_ocr_max_pages: int = Field(default=40, ge=0)
    legal_ocr_concurrency: int = Field(default=4, gt=0)
    legal_ingest_stale_minutes: int = Field(default=30, ge=1)  # an `ingesting` draft older than this is stuck

    database_url: str = "postgresql+asyncpg://ai_service:change-me@localhost:5433/ai"
    erp_read_database_url: str | None = None
    # MCP server (spec 2026-11-18-agent-tools): expose the ERP read tools (products, monthly figures) to MCP clients.
    mcp_erp_tools_enabled: bool = False
    redis_url: str = "redis://localhost:6380/0"
    # Without these a Redis that accepts the connection but never answers held a request until the OS gave up (~2 min
    # on Linux), and on Windows each refused connection to localhost took ~4 s. The worker's blocking read waits its
    # block time on top of the command timeout.
    redis_connect_timeout_s: float = Field(default=0.5, gt=0)
    redis_command_timeout_s: float = Field(default=1.0, gt=0)
    jobs_stream: str = "ai:jobs"
    events_stream: str = "ai:events"
    consumer_group: str = "ai-workers"
    job_claim_idle_ms: int = 300000

    minio_endpoint: str = Field(default="localhost:9000", validation_alias=ai_env("MINIO_ENDPOINT"))
    minio_access_key: str = Field(default="minioadmin", validation_alias=ai_env("MINIO_ACCESS_KEY"))
    minio_secret_key: str = Field(default="minioadmin", validation_alias=ai_env("MINIO_SECRET_KEY"))
    minio_secure: bool = Field(default=False, validation_alias=ai_env("MINIO_SECURE"))
    minio_bucket: str = Field(default="legal-docs", validation_alias=ai_env("MINIO_BUCKET"))

    spring_boot_callback_url: str = "http://localhost:8080/internal/ai/callback"

    # LLM provider: OpenAI-compatible endpoint (OpenRouter by default).
    llm_provider: str = "openrouter"
    llm_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_api_key: str = Field(default="", repr=False, exclude=True)
    openrouter_site_url: str = "http://localhost"
    openrouter_app_title: str = "SmallBiz Manager AI Service"
    llm_max_retries: int = 2
    llm_data_collection: Literal["allow", "deny"] = "deny"  # OpenRouter zero data retention

    # Answer Luna and verify DeepSeek are what every measurement since 02/11 ran with (FULL50_*, AGENT_*, ERP_*). The
    # small steps ran on nano and gemini-2.5-flash until OpenRouter removed Gemini (404 on 07/12) and dated nano 11/12.
    # Luna replaced them where it was measured (MODEL_REPLACE_20261208): intent 32/32, columns 16/16, files 82/82,
    # images 178/178, rewrite 36/36 and 31/35 (slower than Gemini, so its route waits 8 s). Not measured there: clarify,
    # tag_document, missing_info, transcribe_file_image and the two memory steps that use the rewrite route.
    model_intent: str = "openai/gpt-6-luna"
    model_rewrite: str = "openai/gpt-6-luna"
    # Reads what a figures question asks (spec 2026-12-08). Its own setting: the fallback model alone read
    # "Còn tháng 10?" with two periods while MODEL_REWRITE was gone (07/12).
    model_business_data: str = "openai/gpt-6-luna"
    model_embedding: str = "openai/text-embedding-3-large"
    model_answer: str = "openai/gpt-6-luna"
    model_answer_fallback: str = "anthropic/claude-sonnet-4.5"  # another vendor, so one outage cannot take both
    # Dialogue (greeting, thanks, capabilities) has no sources to reason over: its own fast model (plan
    # 2026-11-13-conversation-fast-path, CONVERSATION_FAST_PATH_20261113: flash-lite p90 2.0 s vs nano 2.9 s and
    # Luna 2.7 s, fewer odd replies than nano). Luna, measured on the same set, if Google fails.
    model_conversation: str = "google/gemini-2.5-flash-lite"
    model_conversation_fallback: str = "openai/gpt-6-luna"
    # questions about the software (nodes/software.py): 25/12, 20 questions, Luna 19 right, flash-lite 13 (it sends
    # people to pages they have no right to), median 1.4 s against 0.7 s
    model_software_help: str = "openai/gpt-6-luna"
    model_classify: str = "openai/gpt-6-luna"
    # Đợt 4 nhập sản phẩm (spec 2026-11-27-product-import §8): đọc ảnh chụp và PDF scan. Model phải nhận ảnh
    # (OpenRouter input_modalities có "image": gpt-6-luna và flash-lite có, kiểm 08/12). Để trống thì tắt đọc ảnh.
    model_vision: str = "openai/gpt-6-luna"
    # dự phòng riêng cho đọc ảnh: MODEL_FALLBACK_LITE của các route chữ có thể đổi sang model không nhận ảnh
    model_vision_fallback: str = "google/gemini-2.5-flash-lite"
    model_verify: str = "deepseek/deepseek-v4.1-flash"  # checks that cited passages support the answer
    model_missing_info: str = "openai/gpt-6-luna"  # decides whether a key fact is missing
    model_evaluate: str = "anthropic/claude-sonnet-4.5"
    model_summary: str = "google/gemini-2.5-flash-lite"
    model_explain: str = "openai/gpt-6-luna"
    model_fallback_fast: str = "google/gemini-2.5-flash-lite"
    model_fallback_lite: str = "google/gemini-2.5-flash-lite"
    model_fallback_strong: str = "openai/gpt-6-luna"

    # Embeddings: "local" runs a sentence-transformers model in-process (needs `uv sync --extra local`);
    # "openrouter" calls MODEL_EMBEDDING through the OpenAI-compatible API.
    embedding_provider: Literal["local", "openrouter"] = "local"
    local_embedding_model: str = "BAAI/bge-m3"
    embedding_device: str = "auto"  # auto | cpu | cuda
    local_embedding_max_length: int = 1024
    local_embedding_batch_size: int = 8
    local_embedding_files_only: bool = True  # serving must not download weights on the first chat
    embedding_warmup_on_startup: bool = True
    embedding_warmup_timeout_seconds: float = Field(default=180.0, gt=0)
    # Open the provider's HTTPS connection and the database pool at startup, with no model call (OpenRouter GET /key
    # is free), and keep idle provider connections longer than httpx's 5 s: otherwise the first chat and every chat
    # after a pause pays the handshake again (docs/verification/CONNECTION_WARMUP_20261113).
    connection_warmup_on_startup: bool = False
    connection_warmup_timeout_seconds: float = Field(default=5.0, gt=0)
    # 180 s stays under the 240 s OpenRouter was measured to keep an idle connection; the 60 s it replaced timed the
    # same after a long pause, so this only spares the reconnect.
    llm_keepalive_seconds: float = Field(default=180.0, gt=0)
    embedding_dim: int = 1024
    embedding_batch_size: int = 64

    reranker_enabled: bool = True  # on CPU it costs ~3.4 s for 10 candidates (Báo cáo 9.12); falls back to RRF order
    rerank_candidates: int = 30  # score the full hybrid pool before selecting the final context
    rerank_timeout_s: float = 30.0  # bounded independently; the whole chat deadline still applies
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    reranker_device: Literal["auto", "cpu", "cuda"] = "auto"

    relevance_threshold: float = (
        0.60  # dev + extra negatives, rewrite v2, reranked top-5 (Báo cáo 9.12); was 0.65 for v1 rewrites
    )
    escalation_confidence: float = 0.6
    # Off until it passes the bar on dev (precision >= 0.7 at recall >= 0.67): 0.29-0.43 measured, Báo cáo 9.12
    detect_missing_info: bool = False
    verify_citation_support: bool = True  # one extra cheap call: does each cited passage support its claims?
    tax_qa_explanation_enabled: bool = False  # shared request profiles; public answer/support schemas stay stable
    tax_qa_statement_grounding_enabled: bool = False  # experimental until provider and quality validation
    tax_qa_conversation_memory_enabled: bool = False
    tax_qa_request_units_enabled: bool = False
    tax_qa_case_resolution_enabled: bool = False
    tax_qa_latency_optimization_enabled: bool = False
    tax_qa_contextual_clarification_enabled: bool = False  # answer v18: the case writes its own question
    tax_qa_per_part_decision_enabled: bool = False  # answer v19/support v18: one outcome per request unit
    # Spec 2026-10-30-case-planning: list the cases the sources treat differently before answering (answer v19).
    tax_qa_case_planning_enabled: bool = False
    tax_qa_case_planning_retrieval_cutoff_s: float = Field(default=20.0, gt=0)
    # Tokens the case-plan branch passages may add beyond max_context_tokens: the context retrieved for the asked
    # part often fills the budget (008: 5,686/6,000), leaving no room for a related tax's provision.
    tax_qa_case_planning_extra_context_tokens: int = Field(default=2000, ge=0)
    # spec 2026-10-31-agent-answer: one model researches and answers, a checker only gives feedback.
    tax_qa_agent_answer_enabled: bool = False
    # Per-account memory (address, preferences, facts, corrections) and expert answer cases, on by default
    # (research 2026-11-17-user-memory-research, decided 17/11); each user may still turn theirs off.
    tax_qa_user_memory_enabled: bool = True
    tax_qa_agent_extra_context_tokens: int = Field(default=3000, ge=0)  # beyond max_context_tokens, for searches
    # Prompt v9: kept aside for read_article, so the passages found first never push out an article the agent names
    # (LangSmith traces of 17/12: Điều 12 68/2026/NĐ-CP, 921 tokens, refused). 3 in 4 articles are under 1500 tokens.
    # 6000: a penalty article of 125/2020/NĐ-CP comes with its four amending decrees, ~5300 tokens together.
    tax_qa_agent_read_reserve_tokens: int = Field(default=6000, ge=0)
    # agent_answer/agent_revise prompt. v2 (experiment 11/11) adds one rule: every statement cites a source and what
    # the source lacks goes to `missing`, not to an uncited statement that code drops silently. v4 (step 2, 15/11) is
    # v2 in ReAct/IRCoT form: a turn that still searches writes only cases and searches, the last turn the answer.
    # v5 (spec 2026-11-18-agent-tools) is v4 with native tool calling: the model calls the tools listed in
    # tax_qa_agent_tools through the API instead of writing searches, and answers in strict JSON when done.
    tax_qa_agent_prompt_version: Literal["v1", "v2", "v4", "v5", "v6", "v7", "v8", "v9", "v10"] = "v1"
    # v5 only: the tools offered, in order (agent_tools.TOOLS). One list, so a measurement changes only the tools.
    # "search_web" (spec 2026-11-20-web-search) is offered only after the corpus fell short, and only with a key and
    # a domain list below.
    tax_qa_agent_tools: list[Literal["search_law", "read_article", "search_web", "propose_product_tax",
                                     "propose_tax_profile"]] = Field(default_factory=lambda: ["search_law"])
    # Web search (spec 2026-11-20-web-search): only inside these domains (a host equal to one or under it), never
    # the open web. Empty list or no key: the tool is never offered. Secondary domains are only labelled as such.
    tavily_api_key: str | None = Field(default=None, repr=False)
    tavily_base_url: str = "https://api.tavily.com"
    web_search_domains: list[str] = Field(default_factory=list)
    web_search_secondary_domains: list[str] = Field(default_factory=list)
    web_search_max_results: int = Field(default=5, ge=1, le=10)
    web_search_timeout_s: float = Field(default=6.0, gt=0)
    web_search_max_calls_per_turn: int = Field(default=1, ge=0, le=3)
    # plan 2026-11-22 item 5: a question whose tax the corpus has no code for (tax_type OTHER) gets search_web called
    # by code before the first model turn (the model ignored the offered tool 4/5 times, WEB_SEARCH_20261122)
    # 23/11 (anh chốt phạm vi): the assistant serves the taxes of a selling business, i.e. the codes the corpus holds
    # (tax_codes.TAXES and topics). A question classified OTHER (land, environmental protection, import duty, …) is
    # refused like out_of_scope, without retrieval or web search.
    tax_qa_block_unlisted_tax: bool = True
    tax_qa_agent_web_for_unclassified_tax: bool = False
    # 0 USD checks 23/11 §4: a passage read in the round that leaves the rule to the provincial council ("Hội đồng nhân
    # dân tỉnh … quy định") points at a document the corpus does not hold; search_web opens then too
    tax_qa_agent_web_on_provincial_rule: bool = False
    # The "Tìm thêm trên web" button under an answer with a "Nguồn trong kho chưa có" line (23/11): the user, not a
    # rule, opens the web (web_lookup.py); needs the key and the domain list above, not search_web among the tools
    tax_qa_web_search_on_request: bool = False
    tax_qa_web_lookup_prompt_version: Literal["v1"] = "v1"
    web_search_snippet_chars: int = Field(default=400, ge=50, le=2000)
    # Confirmed actions (spec 2026-11-21-agent-confirmed-actions §6): who may confirm each kind (the tool is offered
    # only to them; Java checks its own ai.actions.roles again), how long a proposal stays open, how long an applied
    # one can be undone, how many proposals one turn may make, how long Java holds a claim before it can be retaken.
    agent_action_roles: dict[Literal["set_product_tax_category", "update_company_tax_profile"], list[str]] = Field(
        default_factory=lambda: {"set_product_tax_category": ["ACCOUNTANT", "OWNER"],
                                 "update_company_tax_profile": ["ADMIN", "OWNER"]})
    agent_action_ttl_minutes: int = Field(default=30, ge=1, le=1440)
    agent_action_undo_hours: int = Field(default=24, ge=0, le=168)
    agent_action_max_per_turn: int = Field(default=3, ge=1, le=10)
    agent_action_claim_lease_s: int = Field(default=120, ge=10, le=3600)
    # v5 only: the first turn answers from the context it was given (no tools) before any tool call, as the v2 turn
    # drafted before it searched; a draft with nothing missing is the answer. 016 (AGENT_TOOLS_20261118): the branch in
    # the first context was dropped once later tool results came in.
    tax_qa_agent_draft_first: bool = False
    # plan 2026-11-22 1(b): when the turn offers a propose_* tool and the answer made no proposal, one structured call
    # asks whether the answer calls for a change (AGENT_ACTIONS_20261122: the model concluded "10% is wrong" 12 times
    # and never called the tool; prompt v6 alone 1/6).
    tax_qa_agent_action_check: bool = False
    # v2: a change the user asked for is proposed for the usual case the answer names (the card is the check)
    tax_qa_agent_action_check_prompt_version: Literal["v1", "v2"] = "v2"
    # plan 2026-11-22 item 10: before the first turn, code asks once which taxes the transaction touches (VAT, CIT,
    # PIT, invoices…), searches each by its own code and tells the model to conclude on each (FULL50 008/036/042
    # concluded on one tax only although the corpus holds the others)
    tax_qa_agent_tax_scope: bool = False
    # v2 (default): aspects within a tax too (settlement, payment in kind…), FULL50 scope v1 1/10
    # v3: a verdict on every area, passages reserved for each, a tax without a conclusion sent back once (2026-12-09)
    # v4: v3 and the items the question names, each with its own search and conclusion (2026-12-09)
    # v5: v4 with the law's words of each item written by the model, in place of the table domain/legal_terms.py
    # (OVERFIT_AUDIT_20261211 part C, Báo cáo 9.128); not measured yet
    # v6: v4 and, where the company sells or supplies, the invoice search asks when the invoice is made (2026-12-17);
    # not measured yet
    tax_qa_agent_tax_scope_prompt_version: Literal["v1", "v2", "v3", "v4", "v5", "v6", "v7"] = "v2"
    # v4: an item named in everyday words ("phí thanh toán thẻ") is searched in the law's words alone
    # (domain/legal_terms.py); in the asker's words the passage ruling on it stayed out of the 30 candidates
    tax_qa_agent_tax_scope_law_words: bool = True
    # Expert cases carry the passages they cited into NGUỒN (CASE_STORE_20261127 round 2). Off: a case is guidance only,
    # as before 10/12; kept to switch it off fast and to measure 032 and 037 with it on and off
    tax_qa_agent_case_sources: bool = True
    # Rewrite v19: each unit also gets `legal_query`, the same request in the statutes' words, searched as its own lane
    # and interleaved with the unit's search (LEGAL_QUERY_20261211). `query` stays in the asker's words: the v19 rules
    # that keep it faithful made the search miss passages phrased in the law's terms.
    # On after two holdout runs (Báo cáo 9.121); false to switch it off fast
    tax_qa_rewrite_legal_query: bool = True
    # intent v5 / rewrite v20: v4 / v19 without the examples written from test questions (gqa_016, the multi-turn set,
    # routing cases; OVERFIT_AUDIT_20261211). On since 12/12 after one run with no drop (Báo cáo 9.123);
    # false to switch off
    tax_qa_prompts_without_test_examples: bool = True
    # Luồng 2 (spec 2026-11-19-tax-alert-scan): the tax_scan job. Off: the job fails with HANDLER_NOT_IMPLEMENTED.
    tax_alert_scan_enabled: bool = False
    tax_alert_batch_size: int = Field(default=10, ge=1, le=25)  # products per model call
    tax_alert_max_products: int = Field(default=500, ge=1, le=5000)
    tax_alert_batch_seconds: float = Field(default=60.0, gt=0)
    # A step runs only if the turn can still finish it inside chat_deadline_seconds. Measured 14/11 on 406 saved Luna
    # turns (docs/verification/TIME_BUDGET_20261114): research turn p75 12.9 s, search round p75 2.2 s, check p95
    # 2.7 s + the margin, revision p50 8.5 s. The spike values (10/5/6) let 24 turns start a round that timed out.
    tax_qa_agent_call_seconds: float = Field(default=13.0, ge=0)
    tax_qa_agent_search_seconds: float = Field(default=2.5, ge=0)
    tax_qa_agent_check_seconds: float = Field(default=5.0, ge=0)
    tax_qa_agent_revise_seconds: float = Field(default=10.0, ge=0)
    # v4 and v5: a turn that writes cases and searches (v5: tool calls) but no answer. Estimate before measuring
    # (call ≈ 2.3 s + 7.1 ms × output tokens, p75 turn without the statements, options and missing it no longer writes).
    tax_qa_agent_plan_seconds: float = Field(default=8.0, ge=0)
    # Time kept for agent_respond and the response path: every step after the first model turn is cut at
    # remaining - margin, so an overrun costs that step, not the whole checked answer.
    tax_qa_agent_margin_seconds: float = Field(default=2.0, ge=0)
    # spec 2026-11-02: pin the VAT rate and reduction rules (Luật GTGT Điều 9, NĐ 174 Điều 1 and Phụ lục II) when the
    # turn has an ERP product; own token budget, so the agent's search budget is unchanged.
    tax_qa_vat_rules_enabled: bool = False
    tax_qa_vat_rules_max_tokens: int = Field(default=6000, ge=0)
    # 02/11 measurement: with ~5k pinned tokens the third model turn ran out of time and the checker was skipped in
    # 3 of 6 turns; the pinned rules replace most of the search, so a pinned turn gets fewer search rounds.
    tax_qa_vat_rules_search_rounds: int = Field(default=1, ge=0)
    # The lookup runs before the first model turn: a slow database must not eat the turn's deadline (as the 2 s of
    # augment_tax_basis); past it the turn runs as without the flag.
    tax_qa_vat_rules_lookup_seconds: float = Field(default=2.0, gt=0)
    # plan 2026-11-12-cit-calculator-chat: code computes the CIT amount from the user's facts (app/modules/calculators)
    # and pins the passages its steps rest on; the agent explains the result. Same time and token limits as above.
    tax_qa_cit_calculator_enabled: bool = False
    tax_qa_cit_calculator_max_tokens: int = Field(default=3000, ge=0)
    tax_qa_cit_calculator_seconds: float = Field(default=2.0, gt=0)
    # spec 2026-11-15-cit-revenue-from-invoices: when the user gave no prior-year revenue, read it from the ERP
    # invoices (OWNER/ADMIN/ACCOUNTANT only) within the same time limit. Off: the user is asked, as before.
    tax_qa_cit_erp_revenue_enabled: bool = False
    # same spec §10 (phase 2): without a taxable income from the user, code makes it for the period asked (a year, a
    # quarter, months) from that period's revenue and the deductible costs the user gave. Off: the user is asked.
    tax_qa_cit_income_parts_enabled: bool = False
    # spec 2026-11-16-period-tax-calculation §5: without deductible costs from the user, the provisional CIT of the
    # period uses the ERP's (cost of goods sold at current cost price + approved payroll income), and a period whose
    # invoices miss some months is still used, both stated as assumptions. Needs the two flags above.
    tax_qa_cit_erp_costs_enabled: bool = False
    # same spec §7: a question asking the VAT or PIT amount of a period (year, quarter, months) gets them computed from
    # the ERP (OWNER/ADMIN/ACCOUNTANT only) by code before the agent explains them. Off: as before.
    tax_qa_period_tax_enabled: bool = False
    tax_qa_period_tax_seconds: float = Field(default=6.0, gt=0)  # each ERP read and the passage lookup
    # its own pinning budget: the six VAT/PIT passages are ~5,300 tokens (live 16/11: two left out within 3,000)
    tax_qa_period_tax_max_tokens: int = Field(default=6000, ge=0)
    # spec 2026-12-08-store-figures-design: a question asking the shop's own figures (sales, stock, purchases, supplier
    # debts) is answered from the ERP, computed and written by code, each figure for its own roles. Off: no such node.
    tax_qa_business_data_enabled: bool = False
    tax_qa_business_data_seconds: float = Field(default=6.0, gt=0)  # all ERP reads of one answer
    tax_qa_retrieval_concurrency: int = Field(default=3, ge=1, le=3)
    # A question is read for figures when it is about as close to the labelled figure questions as to the others
    # (app/data/business_examples.v1.json). Wide on purpose: the small model that reads it still decides.
    business_screen_min_similarity: float = Field(default=0.45, ge=0, le=1)
    business_screen_min_margin: float = Field(default=-0.02, ge=-1, le=1)
    business_screen_neighbours: int = Field(default=3, ge=1)
    # plan 2026-11-13-conversation-fast-path: a message the local embedding model finds clearly closer to labelled
    # dialogue examples (app/data/conversation_examples.v1.json) than to business ones skips the paid router and is
    # answered by the dialogue node, which still hands a business request back. Only when nothing is pending.
    tax_qa_conversation_fast_path_enabled: bool = False
    conversation_screen_min_similarity: float = Field(default=0.70, ge=0, le=1)
    conversation_screen_min_margin: float = Field(default=0.10, ge=0, le=1)
    conversation_screen_neighbours: int = Field(default=3, ge=1, le=10)
    # plan 2026-11-20-conversation-streaming: a message the screen found to be clear dialogue is answered in plain
    # text that streams to the reader piece by piece (`delta` events), as chat products do, instead of a JSON route.
    tax_qa_conversation_stream_enabled: bool = False
    # v2 tells the streamed reply the remembered address before it writes (live 22/11: v1 replies were re-addressed
    # after streaming, so the saved text differed from the shown one). v1 kept for measurement provenance.
    tax_qa_conversation_reply_prompt_version: Literal["v1", "v2", "v3"] = "v3"
    enable_jev: bool = False
    jev_base_url: Literal["https://openrouter.ai/api"] = "https://openrouter.ai/api"
    jev_model: Literal["jev-1.14"] = "jev-1.14"
    jev_input_usd_per_million: float = Field(default=0.042, ge=0)
    jev_output_usd_per_million: float = Field(default=0.0, ge=0)
    jev_timeout_s: float = Field(default=10.0, gt=0)
    jev_rerank_candidates: int = Field(default=30, ge=1, le=30)
    # When JEV ranking fails, rank locally (true) or keep the fused order at once (false). Measured 19/11 on the dev
    # machine, 30 corpus passages: bge-reranker-v2-m3 CPU ~45 s, T500 GPU 26–34 s per query, so the local ranking
    # mostly hits rerank_timeout_s (30 s) and ends on the fused order anyway (AGENT_TOOLS_20261118/SUMMARY A3).
    jev_fallback_local_rerank: bool = True
    jev_rerank_min_score: float = Field(default=1.2, ge=0, le=3)
    jev_noul_threshold: float = Field(default=0.5, ge=0, le=1)
    jev_claim_noul_threshold: float = Field(default=0.45, gt=0, le=1)
    rrf_k: int = 60
    retrieve_top_k: int = 30
    # Also search with the user's own words and fuse: +0.10 chunk recall in the top 5 on dev (Báo cáo 9.12)
    retrieve_with_original_question: bool = True
    rerank_top_k: int = 5
    max_context_tokens: int = 6000
    chunk_min_tokens: int = 500
    chunk_max_tokens: int = 1000
    history_max_turns: int = 10
    chat_deadline_seconds: float = 55.0
    # POST /ai/chat/stream sends the turn's stages, then the /ai/chat body (plan 2026-11-13-chat-progress-stream);
    # the ping keeps nginx and the Java proxy from closing a quiet connection.
    chat_stream_enabled: bool = False
    # spec 2026-11-30-chat-file-attachments: ask about files attached to a conversation (needs the agent answer)
    chat_files_enabled: bool = True
    chat_stream_heartbeat_seconds: float = Field(default=10.0, gt=0)
    classify_batch_size: int = 20
    slow_moving_days: int = 90
    safety_stock_factor: float = 1.65
    min_margin_percent: float = 0

    # LangSmith tracing (app/shared/langsmith_tracing.py): off unless both LANGSMITH_TRACING=true and a key are set.
    # Prompts, retrieved passages, company context and answers go to LangSmith's servers; the hide flags keep
    # inputs/outputs out of the runs (the tree, names, timings and metadata are still sent). ai_traces is unchanged.
    langsmith_tracing: bool = False
    langsmith_api_key: str = Field(default="", repr=False, exclude=True)
    langsmith_project: str = "smallbiz-ai"
    langsmith_endpoint: str = "https://api.smith.langchain.com"  # EU region: https://eu.api.smith.langchain.com
    langsmith_hide_inputs: bool = False
    langsmith_hide_outputs: bool = False


DEFAULT_JWT_SECRET = "change-me"
DEV_ENVIRONMENTS = {"development", "dev", "test", "local"}


def validate_settings(settings: Settings) -> None:
    """Refuse to start outside development with a guessable internal or callback JWT secret."""
    if settings.app_env.lower() in DEV_ENVIRONMENTS:
        return
    secret = settings.internal_jwt_secret
    if secret == DEFAULT_JWT_SECRET or len(secret.encode()) < 32:
        raise ValueError("INTERNAL_JWT_SECRET must be set to a random value of at least 32 bytes")
    if settings.callback_jwt_secret and len(settings.callback_jwt_secret.encode()) < 32:
        raise ValueError("CALLBACK_JWT_SECRET must be at least 32 bytes when set")


def service_principals_allowed(settings: Settings) -> bool:
    if settings.allow_service_principals is not None:
        return settings.allow_service_principals
    return settings.app_env.lower() in DEV_ENVIRONMENTS


@lru_cache
def get_settings() -> Settings:
    return Settings()
