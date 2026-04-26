"""
Token budget manager — allocates context window tokens across:
  system_prompt (fixed)  +  skill_state (variable)  +  history (dynamic)  +  response_reservation (fixed)

Strategy:
  - PRE-CALL: uses a rough character-based estimate (1 token ≈ 4 chars) to
    decide how much history to include. This is intentionally NOT tiktoken —
    tiktoken is OpenAI-specific and gives wrong counts for Groq / Gemini.
  - POST-CALL: uses the EXACT token count from the LLM response metadata
    (usage_metadata.total_tokens) for all tracking, display, and compression
    decisions. Every LLM provider returns this.

Also implements history compression: when cumulative actual tokens exceed a
configurable threshold, compresses the oldest 50% into a summary message.
"""

from langchain_core.messages import BaseMessage, SystemMessage

from app.config.settings import settings


def estimate_tokens(text: str) -> int:
    """
    Rough pre-call token estimate using character count.
    ~4 characters per token is a reasonable cross-model heuristic.
    This is used ONLY for pre-call budget planning, never for tracking.
    """
    if not text:
        return 0
    return max(1, len(text) // 4)


# Alias kept for backward compatibility with tests
count_tokens = estimate_tokens


class TokenBudgetManager:
    """Manages the token budget for each LLM call."""

    def __init__(
        self,
        total_budget: int | None = None,
        response_reservation: int | None = None,
    ) -> None:
        self.total_budget = total_budget or settings.CONTEXT_WINDOW_BUDGET
        self.response_reservation = response_reservation or settings.RESPONSE_RESERVATION
        # Cumulative actual tokens reported by the LLM across the session
        self._cumulative_actual_tokens: int = 0

    def record_actual_usage(self, tokens: int) -> None:
        """Record actual token usage from LLM response metadata."""
        self._cumulative_actual_tokens += tokens

    @property
    def cumulative_actual_tokens(self) -> int:
        return self._cumulative_actual_tokens

    def compute_history_budget(
        self, sp_tokens: int, skill_state_tokens: int
    ) -> int:
        """
        Calculate how many tokens are left for conversation history.
        Uses rough estimates — these are pre-call planning numbers.
        """
        used = sp_tokens + skill_state_tokens + self.response_reservation
        return max(0, self.total_budget - used)

    def trim_history(
        self,
        history: list[BaseMessage],
        history_budget: int | None = None,
    ) -> list[BaseMessage]:
        """
        Trim history from oldest to fit within budget.
        Always preserves the last 4 messages (2 turns) minimum.
        Falls back to MAX_HISTORY_TURNS * 2 if no budget given.
        """
        if not history:
            return []

        # If no explicit budget, use max turns limit
        if history_budget is None:
            max_messages = settings.MAX_HISTORY_TURNS * 2
            return history[-max_messages:]

        # Always keep at least last 4 messages (2 user-assistant pairs)
        min_keep = min(4, len(history))

        # Start from all messages, trim from oldest until within budget
        trimmed = list(history)
        while len(trimmed) > min_keep:
            total = sum(estimate_tokens(str(m.content)) for m in trimmed)
            if total <= history_budget:
                break
            trimmed.pop(0)  # remove oldest message

        return trimmed

    def should_compress_history(
        self,
        history: list[BaseMessage],
        actual_tokens: int | None = None,
    ) -> bool:
        """
        Decide whether history needs compression.

        If actual_tokens is provided (from LLM usage_metadata), use that —
        it's the ground truth. Otherwise, fall back to rough estimation.
        """
        if not history:
            return False

        if actual_tokens is not None:
            return actual_tokens > settings.HISTORY_COMPRESSION_THRESHOLD

        # Fallback: estimate from message content
        estimated = sum(estimate_tokens(str(m.content)) for m in history)
        return estimated > settings.HISTORY_COMPRESSION_THRESHOLD

    @staticmethod
    def compress_history(history: list[BaseMessage]) -> list[BaseMessage]:
        """
        Compress the oldest 50% of history into a single summary message.
        Preserves the most recent 50% verbatim.
        The summary is tagged with role: system and a special marker so
        it's identifiable for future processing.
        """
        if len(history) <= 2:
            return history

        midpoint = len(history) // 2
        old_messages = history[:midpoint]
        recent_messages = history[midpoint:]

        # Build a compressed summary of old messages
        summary_parts = []
        for msg in old_messages:
            role = getattr(msg, "type", "unknown")
            content = str(msg.content)[:200]  # truncate long messages
            summary_parts.append(f"[{role}]: {content}")

        summary_text = (
            "[COMPRESSED HISTORY — earlier messages summarised below]\n"
            + "\n".join(summary_parts)
        )

        compressed = [SystemMessage(content=summary_text)]
        compressed.extend(recent_messages)
        return compressed


budget_manager = TokenBudgetManager()
