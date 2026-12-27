import os

TMS_BASE = os.getenv("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net")
TMS_API_KEY = os.getenv("TMS_API_KEY", "")            # default tenant key for ingest/demo
TMS_RATE_PER_MIN = int(os.getenv("TMS_RATE_PER_MIN", "25"))  # TMS limit is 30
TMS_BACKOFF = float(os.getenv("TMS_BACKOFF", "0.5"))
TMS_RETRIES = int(os.getenv("TMS_RETRIES", "8"))
DB_PATH = os.getenv("DB_PATH", "data/app.db")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none")      # anthropic | openai | none
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
ENABLE_EVAL_HOOKS = os.getenv("ENABLE_EVAL_HOOKS", "0") == "1"
REMINDER_AFTER_SECONDS = int(os.getenv("REMINDER_AFTER_SECONDS", "1800"))
CONSOLE_TOKEN = os.getenv("CONSOLE_TOKEN", "")        # optional; protects console APIs
LLM_PRICE_IN_INR_PER_M = float(os.getenv("LLM_PRICE_IN_INR_PER_M", "80"))    # rough, editable
LLM_PRICE_OUT_INR_PER_M = float(os.getenv("LLM_PRICE_OUT_INR_PER_M", "400"))
AUTO_INGEST = os.getenv("AUTO_INGEST", "0") == "1"        # poll the TMS in the background (off by default)
INGEST_BATCH = int(os.getenv("INGEST_BATCH", "20"))          # max new conversations started per poll
