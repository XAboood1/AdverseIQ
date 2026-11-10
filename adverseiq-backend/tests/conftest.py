import os

# Tests never read credentials or use network/provider services.
os.environ.update(
    ENVIRONMENT="development",
    FRONTEND_URL="http://localhost:3000",
    GROQ_API_KEY="",
    PUBMED_ENABLED="false",
    RXNAV_ENABLED="false",
    GLOBAL_REQUESTS_PER_DAY="10000",
    REQUESTS_PER_MINUTE="60",
)
