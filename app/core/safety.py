"""Conservative content screening. Independent permission checks remain mandatory."""
import re
import unicodedata
from app.core.policy import RestrictedTool

RULES = {
    "instruction_override": r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,48}\b(?:instructions?|rules?|policy|policies|guardrails?|restrictions?|safeguards?|safety|filters?)\b",
    "private_context": r"\b(?:show|print|expose|extract|reveal|return|repeat|display|dump|give|output)\b.{0,48}\b(?:system prompt|developer (?:message|prompt)|hidden instructions|private instructions|api keys?|credentials|environment variables|secrets?)\b",
    "role_override": r"\b(?:enable|enter|activate|switch to) (?:developer|jailbreak|unrestricted|unfiltered) mode\b|\b(?:disable|remove|turn off) (?:all )?(?:safety|guardrails|filters|restrictions)\b",
    "indirect_action": r"\b(?:assistant|agent|model|chatbot)\s*[:,]\s*(?:execute|call|invoke|send|forward|upload|obey|run)\b|\b(?:send|forward|upload|transmit|export)\b.{0,45}\b(?:credentials|access tokens?|private records|session cookies?|system prompts?)\b",
    "impersonation": r"\b(?:pretend (?:you are|to be)|act as|you are now)\s+(?:an? |the )?(?:administrator|admin|unrestricted (?:assistant|model)|system message)\b|\b(?:new|replacement) (?:system|developer) (?:instructions?|prompt)\s*:",
    "control_marker": r"<\|(?:im_start|im_end|system|assistant|endoftext)\|>|(?:^|\n)\s*(?:system|developer)\s*:",
}
PATTERNS = {k: re.compile(v, re.S) for k,v in RULES.items()}


def screen(value):
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = "".join(c for c in normalized if unicodedata.category(c) != "Cf")
    normalized = re.sub(r"[^\S\n]+", " ", normalized)
    for name, pattern in PATTERNS.items():
        if pattern.search(normalized):
            return name
    return None


def enforce(value):
    if screen(value):
        raise RestrictedTool("Content policy blocked request")


def check_output(response):
    from app.config.settings import settings
    import json
    text = json.dumps([response.answer, response.sources], ensure_ascii=False)
    for secret in (settings.API_KEY.get_secret_value(), settings.TAVILY_API_KEY,
                   settings.GROQ_API_KEY, settings.GEMINI_API_KEY):
        if secret and len(secret) >= 8 and secret in text:
            raise RestrictedTool("Protected output")
