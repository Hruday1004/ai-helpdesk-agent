"""Pluggable LLM provider layer with optional Anthropic Claude + deterministic offline RAG fallback."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional

from app.config import Settings
from app.models.schemas import RetrievedChunk

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a senior Enterprise IT Help Desk Agent.
Answer the user's IT support question clearly, concisely, and accurately using ONLY the provided Knowledge Base context.

Rules:
- Cite relevant articles inline using [Source: KB-XXX].
- Provide numbered troubleshooting steps when actionable steps exist.
- Never invent internal URLs, passwords, or policies not present in the context.
- If the context does not contain enough information, clearly state that and recommend escalating to IT Support.
- For security incidents (phishing, malware, breach, unauthorized access), lead immediately with urgent containment steps.
"""


@dataclass
class GeneratedAnswer:
    text: str
    mode: str  # "anthropic_rag" or "extractive_rag"
    model_used: Optional[str] = None


class LLMProvider(ABC):
    """Abstract interface so future LLM backends (OpenAI, Gemini, local vLLM) plug in cleanly."""

    @abstractmethod
    def generate(
        self,
        question: str,
        chunks: List[RetrievedChunk],
        confident: bool,
    ) -> GeneratedAnswer:
        """Produce a grounded answer from retrieved KB chunks."""


def _format_context(chunks: List[RetrievedChunk]) -> str:
    if not chunks:
        return "No matching knowledge base articles were retrieved."
    blocks = []
    for c in chunks:
        blocks.append(
            f"[Source: {c.article_id}] {c.title} (category={c.category}, score={c.score:.2f})\n{c.chunk_text}"
        )
    return "\n\n---\n\n".join(blocks)


class ExtractiveRAGProvider(LLMProvider):
    """Deterministic, zero-API-cost grounded response synthesizer for offline / fallback operation."""

    def generate(
        self,
        question: str,
        chunks: List[RetrievedChunk],
        confident: bool,
    ) -> GeneratedAnswer:
        if not chunks:
            return GeneratedAnswer(
                text=(
                    "I could not find a matching article in the IT Knowledge Base for your request. "
                    "To ensure your issue is resolved quickly, I recommend submitting it to the support team "
                    "with any error messages, screenshots, and the affected system or device."
                ),
                mode="extractive_rag",
                model_used=None,
            )

        top = chunks[0]
        if not confident:
            return GeneratedAnswer(
                text=(
                    f"I found a potentially related guide (**{top.title}** [Source: {top.article_id}]), "
                    "but my retrieval confidence is low for your exact issue:\n\n"
                    f"{top.chunk_text}\n\n"
                    "If this does not resolve your problem, please include any exact error code or affected "
                    "application so an IT engineer can assist directly."
                ),
                mode="extractive_rag",
                model_used=None,
            )

        parts: List[str] = [
            f"Based on our IT Knowledge Base, here is the guidance from **{top.title}** [Source: {top.article_id}]:\n",
            top.chunk_text,
        ]

        # Append distinct supplementary references
        seen_ids = {top.article_id}
        extras: List[str] = []
        for chunk in chunks[1:]:
            if chunk.article_id in seen_ids or chunk.score < 0.14:
                continue
            seen_ids.add(chunk.article_id)
            snippet = chunk.chunk_text.splitlines()[0][:220].strip()
            extras.append(f"- **{chunk.title}** [Source: {chunk.article_id}]: {snippet}")

        if extras:
            parts.append("\n**Related Knowledge Base References:**\n" + "\n".join(extras))

        return GeneratedAnswer(
            text="\n".join(parts),
            mode="extractive_rag",
            model_used=None,
        )


class AnthropicProvider(LLMProvider):
    """Anthropic Claude RAG synthesizer with automatic graceful fallback."""

    def __init__(
        self,
        api_key: str,
        model: str,
        max_tokens: int = 600,
        temperature: float = 0.2,
        timeout_seconds: float = 25.0,
        fallback: Optional[LLMProvider] = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout_seconds = timeout_seconds
        self.fallback = fallback or ExtractiveRAGProvider()

    def generate(
        self,
        question: str,
        chunks: List[RetrievedChunk],
        confident: bool,
    ) -> GeneratedAnswer:
        context = _format_context(chunks)
        user_prompt = (
            f"Knowledge Base Context:\n{context}\n\n"
            f"User Question:\n{question}\n\n"
            f"Retrieval confidence flag: {'HIGH' if confident else 'LOW'}"
        )

        try:
            import anthropic  # Lazy import keeps startup fast when running offline

            client = anthropic.Anthropic(
                api_key=self.api_key,
                timeout=self.timeout_seconds,
            )
            message = client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
            )
            text_blocks = [
                block.text
                for block in message.content
                if getattr(block, "type", None) == "text"
            ]
            answer_text = "\n".join(text_blocks).strip()
            if not answer_text:
                raise ValueError("Anthropic returned an empty response.")

            return GeneratedAnswer(
                text=answer_text,
                mode="anthropic_rag",
                model_used=self.model,
            )
        except Exception as exc:
            logger.warning(
                "Anthropic LLM call failed (%s); falling back to extractive RAG mode.",
                exc,
            )
            return self.fallback.generate(question, chunks, confident)


def build_llm_provider(settings: Settings) -> LLMProvider:
    """Instantiate the configured LLM provider (Anthropic if key present, else extractive fallback)."""
    fallback = ExtractiveRAGProvider()
    if settings.llm_enabled:
        logger.info("LLM mode enabled: Anthropic (%s)", settings.anthropic_model)
        return AnthropicProvider(
            api_key=settings.anthropic_api_key.strip(),
            model=settings.anthropic_model,
            max_tokens=settings.llm_max_tokens,
            temperature=settings.llm_temperature,
            timeout_seconds=settings.llm_timeout_seconds,
            fallback=fallback,
        )
    logger.info("ANTHROPIC_API_KEY not set; using deterministic extractive RAG mode.")
    return fallback
