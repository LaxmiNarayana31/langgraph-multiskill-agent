import tiktoken
from langchain_core.messages import BaseMessage

from app.config import settings


def count_tokens(text: str, model: str = "cl100k_base") -> int:
    """Count tokens using tiktoken. Use cl100k_base as universal approximation."""
    enc = tiktoken.get_encoding(model)
    return len(enc.encode(text))


def count_messages_tokens(messages: list[BaseMessage]) -> int:
    total = 0
    for msg in messages:
        content = msg.content if isinstance(msg.content, str) else str(msg.content)
        total += count_tokens(content) + 4  # 4 tokens overhead per message
    return total


class TokenBudgetManager:
    """
    Allocates the context window budget across:
      - system_prompt (fixed, known upfront)
      - skill_state (variable, serialised JSON)
      - history (dynamic, trimmed from oldest)
      - response_reservation (fixed)

    Ensures the LLM never exceeds context_window_budget.
    """

    def __init__(
        self,
        total_budget: int = settings.context_window_budget,
        response_reservation: int = settings.response_reservation,
    ) -> None:
        self.total_budget = total_budget
        self.response_reservation = response_reservation

    def compute_history_budget(
        self,
        system_prompt_tokens: int,
        skill_state_tokens: int,
        handoff_summary_tokens: int = 0,
    ) -> int:
        """Return how many tokens are available for conversation history."""
        used = (
            system_prompt_tokens
            + skill_state_tokens
            + handoff_summary_tokens
            + self.response_reservation
        )
        available = self.total_budget - used
        return max(available, 0)

    def trim_history(
        self,
        history: list[BaseMessage],
        history_budget: int,
    ) -> list[BaseMessage]:
        """
        Return the most recent messages that fit within history_budget.
        Always preserves the last 2 turns (user + assistant) at minimum.
        Trims from the oldest messages first.
        """
        if not history:
            return []

        # Always keep last 4 messages minimum (2 turns)
        must_keep = history[-4:] if len(history) >= 4 else history[:]
        must_keep_tokens = count_messages_tokens(must_keep)

        if must_keep_tokens >= history_budget:
            return must_keep  # budget too tight — return minimum

        remaining_budget = history_budget - must_keep_tokens
        optional = history[:-4] if len(history) >= 4 else []

        # Add from most-recent-optional backwards
        selected: list[BaseMessage] = []
        for msg in reversed(optional):
            msg_tokens = count_messages_tokens([msg])
            if msg_tokens <= remaining_budget:
                selected.insert(0, msg)
                remaining_budget -= msg_tokens
            else:
                break  # stop — no more fits

        return selected + must_keep

    def should_compress_history(self, history: list[BaseMessage]) -> bool:
        """Return True if total history exceeds the compression threshold."""
        return count_messages_tokens(history) > settings.history_compression_threshold


budget_manager = TokenBudgetManager()
