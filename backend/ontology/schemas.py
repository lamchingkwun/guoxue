"""Unified Domain Ontology Schemas (Pydantic v2).

Defines the five core information entities, relationships, operational states,
step traces, and mock-write confirmation envelopes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class CalendarType(str, Enum):
    SOLAR = "solar"
    LUNAR = "lunar"


class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"


class KnowledgeSystem(str, Enum):
    BAZI_CLASSICS = "bazi_classics"
    HUANGLI_FOLKLORE = "huangli_folklore"
    ASTROLOGY_TAROT = "astrology_tarot"


class RunMode(str, Enum):
    FULL_AGENT = "full_agent"
    PURE_LLM = "pure_llm"
    NO_CALC_TOOLS = "no_calc_tools"
    NO_ONTOLOGY_RAG = "no_ontology_rag"


class TaskIntent(str, Enum):
    EVERYDAY_ADVICE = "everyday_advice"
    BAZI_NATAL = "bazi_natal"
    BAZI_FORTUNE = "bazi_fortune"
    ASTRO_NATAL = "astro_natal"
    ASTRO_TRANSIT = "astro_transit"
    ALMANAC_ZERI = "almanac_zeri"
    TAROT_DRAW = "tarot_draw"
    ORACLE_READING = "oracle_reading"
    MEIHUA_READING = "meihua_reading"
    CROSS_SYSTEM = "cross_system"
    KNOWLEDGE_QA = "knowledge_qa"
    CONFIRM_ACTION = "confirm_action"
    CANCEL_ACTION = "cancel_action"
    OUT_OF_SCOPE = "out_of_scope"
    PROMPT_INJECTION = "prompt_injection"
    MISSING_INFO = "missing_info"
    CHITCHAT = "chitchat"
    DIALOGUE = "dialogue"


class MockWriteType(str, Enum):
    SAVE_PROFILE = "mock_save_profile"
    SAVE_DIVINATION_RECORD = "mock_save_divination_record"
    CREATE_ALMANAC_REMINDER = "mock_create_almanac_reminder"


class BirthProfile(BaseModel):
    name: str | None = None
    calendar: CalendarType = CalendarType.SOLAR
    birth_date: str | None = None  # YYYY-MM-DD (solar or lunar)
    is_leap_month: bool = False
    birth_time: str | None = None  # HH:MM
    gender: Gender | None = None
    birth_place: str | None = None
    lat: float | None = None
    lon: float | None = None
    tz: str | None = None
    solar_date_resolved: str | None = None
    verified: bool = False


class SourceRecord(BaseModel):
    """A versioned local document. Null means the source does not establish this field."""

    path: str
    title: str
    sha256: str
    author: str | None = None
    period: str | None = None
    edition: str | None = None
    links: list[str] = Field(default_factory=list)
    rights_note: str | None = None
    review_status: Literal["unverified", "reviewed"] = "unverified"


class CitationChunk(BaseModel):
    chunk_id: str
    system: KnowledgeSystem
    book: str
    chapter: str
    title: str = ""
    source_file: str = ""
    source: SourceRecord | None = None
    section_line: int | None = None
    excerpt: str
    score: float = 0.0
    bm25_score: float = 0.0
    semantic_score: float = 0.0


class ToolCallRecord(BaseModel):
    tool_id: str
    tool_name: str
    category: Literal["read_only", "mock_write"] = "read_only"
    inputs: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    is_error: bool = False
    timed_out: bool = False
    duration_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)


class PendingWriteAction(BaseModel):
    action_id: str
    confirmation_token: str
    idempotency_key: str
    tool_name: MockWriteType
    label: str
    summary: str
    payload: dict[str, Any]
    status: Literal["pending", "confirmed", "cancelled", "rejected"] = "pending"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    receipt: dict[str, Any] | None = None


class StepTrace(BaseModel):
    step_no: int
    key: str
    title: str
    status: Literal["pending", "running", "done", "warn", "blocked", "skipped"] = "pending"
    summary: str = ""
    duration_ms: float = 0.0
    details: dict[str, Any] = Field(default_factory=dict)


class GuardrailResult(BaseModel):
    blocked: bool = False
    advice_topics: list[str] = Field(default_factory=list)
    reason_code: str | None = None  # medical / investment / legal / injection / crisis / unsupported_domain
    category: str | None = None
    message: str = ""
    crisis_notice: str | None = None
    injection_detected: bool = False
    matched_rules: list[str] = Field(default_factory=list)


class ParsedRequest(BaseModel):
    raw_text: str
    intents: list[TaskIntent] = Field(default_factory=list)
    systems: list[KnowledgeSystem] = Field(default_factory=list)
    profile_patch: BirthProfile | None = None
    target_date: str | None = None
    target_time: str | None = None
    target_year: int | None = None
    target_place: str | None = None
    activity: str | None = None
    activity_raw: str | None = None
    want_cast_meihua: bool = False
    want_solar_arc: bool = False
    tarot_spread: str = "situation-action-outcome"
    tarot_seed: str | None = None
    tarot_cards: list[str] | None = None
    tarot_orientations: list[str] | None = None
    # Only populated from a validated studio handoff, never from client-supplied facts.
    reading_question: str | None = None
    oracle: dict[str, Any] | None = None
    meihua: dict[str, Any] | None = None
    write_intents: list[MockWriteType] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)
    reuse_existing_profile: bool = False
    clear_birth_time: bool = False
    knowledge_query: str = ""


class VerificationIssue(BaseModel):
    code: str
    severity: Literal["error", "warning"] = "error"
    message: str
    expected: str | None = None
    found: str | None = None


class VerificationReport(BaseModel):
    passed: bool = True
    retried: bool = False
    used_fallback: bool = False
    rejected_issue_codes: list[str] = Field(default_factory=list)
    issues: list[VerificationIssue] = Field(default_factory=list)
    checked_facts: int = 0
    verified_citations: list[str] = Field(default_factory=list)


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    llm_calls: int = 0
    model: str = ""


class SessionState(BaseModel):
    session_id: str
    profile: BirthProfile | None = None
    bazi_chart: dict[str, Any] | None = None
    astro_chart: dict[str, Any] | None = None
    last_fortune: dict[str, Any] | None = None
    last_almanac: dict[str, Any] | None = None
    last_tarot: dict[str, Any] | None = None
    last_boundary: str | None = None
    advice_topics: list[str] = Field(default_factory=list)
    advice_question: str = ""
    pending_request: ParsedRequest | None = None
    pending_actions: dict[str, PendingWriteAction] = Field(default_factory=dict)
    history: list[dict[str, str]] = Field(default_factory=list)
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class TurnResponse(BaseModel):
    session_id: str
    turn_id: str
    run_mode: RunMode
    reply: str
    conversational: bool = False
    has_local_answer: bool = False
    chat_fallback: Literal["offline", "timeout", "empty", "unavailable", "invalid"] | None = None
    advice_topics: list[str] = Field(default_factory=list)
    blocked: bool = False
    block_reason: str | None = None
    insufficient_evidence: bool = False
    steps: list[StepTrace] = Field(default_factory=list)
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    citations: list[CitationChunk] = Field(default_factory=list)
    verification: VerificationReport = Field(default_factory=VerificationReport)
    pending_actions: list[PendingWriteAction] = Field(default_factory=list)
    executed_actions: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    session_summary: dict[str, Any] = Field(default_factory=dict)
    usage: TokenUsage = Field(default_factory=TokenUsage)
    duration_ms: float = 0.0
    timed_out: bool = False
