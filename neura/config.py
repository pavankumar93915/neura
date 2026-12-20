"""NEURA configuration and constants."""

# Model settings
MODEL_TIMEOUT_MS = 120000  # 2 minutes
MAX_STEPS = 20

# Default access level
ACCESS = "user"  # "full" for full laptop access, "user" for user folder only

# Available models (will be populated dynamically based on API key)
MODELS = ["gemini-2.5-flash-lite"]

# Thinking budgets: 0 = no thinking (fastest), None = let model decide (slowest)
# Used with gemini-2.5-pro models
BUDGET_FAST = 0
BUDGET_BALANCED = 1024
BUDGET_DEEP = None

# Brain modes mapping
MODES = {
    "Fast": ("gemini-2.5-flash-lite", BUDGET_FAST),
    "Smart": ("gemini-2.5-flash", BUDGET_FAST),
    "Reason": ("gemini-2.5-flash", BUDGET_BALANCED),
}