from dataclasses import dataclass, field
from typing import Any

from langchain_core.tools import BaseTool


@dataclass
class SkillDefinition:
    """A skill is DATA loaded dynamically into the single agent_node.
    It is NOT a LangGraph node. Never subclass this into a node."""

    skill_id: str
    display_name: str
    icon: str  # emoji icon for UI
    system_prompt: str
    tools: list[BaseTool] = field(default_factory=list)
    output_format: str = "MARKDOWN"  # MARKDOWN | STRUCTURED | PLAIN
    max_turns: int = 20
    private_state_schema: dict[str, Any] = field(default_factory=dict)
    handoff_prompt: str = ""  # used to generate transition message on switch

    def get_empty_state(self) -> dict[str, Any]:
        """Return a fresh private state dict for this skill."""
        return {k: v for k, v in self.private_state_schema.items()}
