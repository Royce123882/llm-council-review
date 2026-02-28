"""Application-wide constants."""

from app.models.review import Severity

# GitHub API
GITHUB_API_BASE_URL = "https://api.github.com"
GITHUB_ACCEPT_HEADER = "application/vnd.github+json"
GITHUB_DIFF_ACCEPT_HEADER = "application/vnd.github.diff"
GITHUB_REVIEW_EVENT = "COMMENT"
GITHUB_DIFF_SIDE = "RIGHT"
GITHUB_FILES_PER_PAGE = 100

# LLM defaults
DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_TOKENS = 4096

# Default models per provider
DEFAULT_OPENAI_MODEL = "gpt-5.2"
DEFAULT_GEMINI_MODEL = "gemini-3.1-pro-preview"
DEFAULT_ANTHROPIC_MODEL = "claude-opus-4-6"

# Severity levels and their display emoji
SEVERITY_EMOJI: dict[Severity, str] = {
    Severity.CRITICAL: "🔴",
    Severity.WARNING: "🟡",
    Severity.SUGGESTION: "🔵",
    Severity.NITPICK: "⚪",
}

# Bot messages
BOT_NAME = "LLM Council"
STATUS_REVIEWING = f"**{BOT_NAME}** is reviewing this PR. Please wait..."
STATUS_ALL_FAILED = f"**{BOT_NAME}**: All providers failed. Check server logs."
STATUS_ERROR_TEMPLATE = "**{}**: Review failed with error: {{}}".format(BOT_NAME)
REVIEW_HEADER_TEMPLATE = (
    "## {bot_name} Review\n\n"
    "**Reviewed by:** {providers}\n\n"
    "---\n\n"
    "{summary}"
)
NO_ISSUES_SUFFIX = "\n\nNo issues found."
