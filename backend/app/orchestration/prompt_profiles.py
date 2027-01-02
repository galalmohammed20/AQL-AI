"""Trusted, opt-in instructions for local conversational inference."""

from backend.app.orchestration.system_prompt import (
    DEFAULT_SYSTEM_PROMPT,
    SystemPromptManager,
)

PROFILES = ("baseline", "bilingual-concise")

BILINGUAL_INSTRUCTIONS = (
    " Follow the requested answer format exactly. "
    "When asked for only a number, code, acronym, or word, "
    "return just that answer without explanation or preamble. "
    "For questions about supplied facts, do not invent missing information. "
    "If the requested fact is unavailable, use the requested uncertainty format. "
    "إذا طلب المستخدم رقماً أو رمزاً أو كلمة فقط، اكتب المطلوب دون شرح. "
    "إذا لم تتوفر المعلومة، لا تخمّن."
)


def get_prompt_manager(profile: str = "baseline") -> SystemPromptManager:
    if profile not in PROFILES:
        raise ValueError("Unknown local prompt profile")
    return SystemPromptManager(
        text=DEFAULT_SYSTEM_PROMPT + (
            BILINGUAL_INSTRUCTIONS if profile == "bilingual-concise" else ""
        )
    )
