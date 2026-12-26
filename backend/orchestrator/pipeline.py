"""Six-Step Workflow Orchestrator (Python 流程编排引擎).

Implements the six-step architecture for browser and API conversations:
  Step 1: 核对信息 — Intent recognition, slot validation, missing-field prompt,
          medical/investment/legal guardrails, prompt-injection defense.
  Step 2: 安排步骤 — Ontology planner: reuse verified natal chart or auto pre-fill
          before Dayun/Transit/Zeri; separate read-only vs staged mock writes.
  Step 3: 按规则计算 — Parallel read-only tools with independent timeouts;
          partial failure preserves completed reliable results.
  Step 4: 检索资料 — System-routed Hybrid RAG (BM25 + Semantic + RRF) with
          calibrated insufficient-evidence thresholding.
  Step 5: 核验解读 — Draft synthesis + programmatic fact/citation verification;
          at most ONE targeted auto-correction on mismatch.
  Step 6: 生成回复 — Verifiable citation formatting, cross-system divergence,
          cultural disclaimer, and two-step mock write confirmation card.

Supports 4 RunModes for controlled baseline & ablation evaluation:
  - FULL_AGENT
  - PURE_LLM
  - NO_CALC_TOOLS
  - NO_ONTOLOGY_RAG
"""

from __future__ import annotations

import asyncio
import re
import time
import uuid
from typing import Any, Awaitable, Callable

from backend.config import Settings
from backend.llm.client import LLMClient
from backend.llm.advice import advice_body, advice_prompt, answer_with_notice, followup_topics, offline_advice
from backend.llm.dialogue import boundary_reply, brief_reply, dialogue_messages, message_body, offline_dialogue, recent_context
from backend.llm.divination import reading_sources
from backend.llm.prompts import build_correction_messages, build_generation_messages
from backend.ontology.guardrails import (
    BOUNDARY_DISCLAIMER,
    detect_unsupported_system,
    evaluate_guardrails,
)
from backend.ontology.rules import parse_user_request
from backend.ontology.schemas import (
    CitationChunk,
    KnowledgeSystem,
    MockWriteType,
    PendingWriteAction,
    RunMode,
    SessionState,
    StepTrace,
    TaskIntent,
    TokenUsage,
    ToolCallRecord,
    TurnResponse,
    VerificationReport,
)
from backend.orchestrator.planner import ExecutionPlan, build_execution_plan
from backend.orchestrator.state import SessionStateStore
from backend.orchestrator.verifier import verify_draft_reply
from backend.rag.retriever import HybridKnowledgeBase
from backend.storage.mock_db import MockTestDB
from backend.storage.trace_logger import TraceLogger
from backend.tools.almanac_tool import query_almanac
from backend.tools.astro_tool import calc_astrology
from backend.tools.bazi_tool import calc_bazi
from backend.tools.fortune_tool import calc_astro_fortune, calc_bazi_fortune
from backend.tools.knowledge_tool import search_knowledge
from backend.tools.mock_write_tools import MockWriteGate, UnauthorizedWriteError
from backend.tools.tarot_tool import draw_tarot

EventCallback = Callable[[dict[str, Any]], Awaitable[None]]

INTENT_LABELS_ZH: dict[str, str] = {
    "everyday_advice": "日常穿搭建议",
    "bazi_natal": "八字排盘",
    "bazi_fortune": "大运流年",
    "astro_natal": "占星本命盘",
    "astro_transit": "占星行运",
    "almanac_zeri": "黄历择日",
    "tarot_draw": "塔罗抽牌",
    "oracle_reading": "解读原签",
    "meihua_reading": "解读原卦",
    "cross_system": "跨体系对照",
    "knowledge_qa": "典籍问答",
    "confirm_action": "确认保存",
    "cancel_action": "取消保存",
}

TOOL_LABELS_ZH: dict[str, str] = {
    "calc_bazi": "八字排盘推算",
    "calc_astrology": "西洋星盘计算",
    "calc_bazi_fortune": "大运流年推演",
    "calc_astro_fortune": "行运星象推演",
    "query_almanac": "黄历宜忌与冲突核查",
    "draw_tarot": "塔罗牌阵与对应桥",
    "search_knowledge": "领域典籍检索",
    "mock_save_profile": "保存命盘档案",
    "mock_save_divination_record": "保存占卜记录",
    "mock_create_almanac_reminder": "创建择日提醒",
}


def _summarize_tool_finding(rec: ToolCallRecord) -> str:
    if rec.is_error:
        return "已降级跳过，保留其余可靠结果"
    out = rec.output or {}
    if rec.tool_name == "calc_bazi":
        b = out.get("bazi") or {}
        return f"四柱 {b.get('year', '')} · {b.get('month', '')} · {b.get('day', '')} · {b.get('time') or '未知'}"
    if rec.tool_name == "calc_astrology":
        s = out.get("summary") or {}
        asc = f" · 上升{s['asc_sign']}" if s.get("asc_sign") else ""
        return f"太阳{s.get('sun_sign', '')} · 月亮{s.get('moon_sign', '')}{asc}"
    if rec.tool_name == "calc_bazi_fortune":
        ad = (out.get("active_dayun") or {}).get("ganzhi") or "起运前"
        ln = (out.get("liunian") or {}).get("ganzhi") or ""
        return f"{out.get('direction', '')} · 大运{ad} · 流年{ln}"
    if rec.tool_name == "calc_astro_fortune":
        return f"检出 {len(out.get('heavy_aspects') or [])} 个重点行运相位"
    if rec.tool_name == "query_almanac":
        alm = out.get("almanac") or {}
        asm = out.get("assessment") or {}
        return f"{alm.get('solar', '')} · {asm.get('verdict', '')} · 冲{(alm.get('chong') or {}).get('zodiac', '')}"
    if rec.tool_name == "draw_tarot":
        cards = (out.get("spread") or {}).get("cards") or []
        return "、".join(f"{c['name_zh']}({c['orientation']})" for c in cards[:3])
    if rec.tool_name == "search_knowledge":
        cnt = out.get("hit_count", 0)
        return f"命中 {cnt} 处典籍依据" if cnt else "未命中直接依据"
    return "已完成"


def _add_usage(a: TokenUsage, b: TokenUsage) -> TokenUsage:
    return TokenUsage(
        prompt_tokens=a.prompt_tokens + b.prompt_tokens,
        completion_tokens=a.completion_tokens + b.completion_tokens,
        total_tokens=a.total_tokens + b.total_tokens,
        estimated_cost_usd=round(a.estimated_cost_usd + b.estimated_cost_usd, 6),
        llm_calls=a.llm_calls + b.llm_calls,
        model=b.model or a.model,
    )


class SixStepOrchestrator:
    """Core domain agent orchestrator."""

    def __init__(
        self,
        *,
        settings: Settings,
        kb: HybridKnowledgeBase,
        mock_db: MockTestDB,
        state_store: SessionStateStore,
        llm: LLMClient,
        trace_logger: TraceLogger | None = None,
    ) -> None:
        self.settings = settings
        self.kb = kb
        self.mock_db = mock_db
        self.write_gate = MockWriteGate(mock_db)
        self.state_store = state_store
        self.llm = llm
        self.trace_logger = trace_logger

    async def _emit(self, cb: EventCallback | None, event: dict[str, Any]) -> None:
        if cb is not None:
            await cb(event)

    async def run_turn(
        self,
        *,
        session_id: str,
        user_text: str,
        run_mode: RunMode = RunMode.FULL_AGENT,
        provider: dict[str, Any] | None = None,
        fault_injection: dict[str, Any] | None = None,
        on_event: EventCallback | None = None,
        question_id: str | None = None,
        hard_timeout_seconds: float | None = None,
        reading_style: str = "plain",
    ) -> TurnResponse:
        """Execute one turn (no artificial timeout unless explicitly configured > 0)."""
        timeout = (
            hard_timeout_seconds
            if hard_timeout_seconds is not None
            else self.settings.turn_hard_timeout_seconds
        )
        turn_id = f"turn-{uuid.uuid4().hex[:10]}"
        t0 = time.perf_counter()

        user_text = message_body(user_text)
        coro = self._run_turn_inner(
            session_id=session_id,
            turn_id=turn_id,
            user_text=user_text,
            run_mode=run_mode,
            provider=provider,
            fault_injection=fault_injection or {},
            on_event=on_event,
            t0=t0,
            turn_timeout=timeout,
            reading_style=reading_style,
        )
        try:
            if timeout and timeout > 0:
                resp = await asyncio.wait_for(coro, timeout=timeout)
            else:
                resp = await coro
        except asyncio.TimeoutError:
            elapsed = (time.perf_counter() - t0) * 1000.0
            session = self.state_store.get_or_create(session_id)
            resp = TurnResponse(
                session_id=session_id,
                turn_id=turn_id,
                run_mode=run_mode,
                reply="本次响应等待超时，已中止，请重试或换更简短的问题。",
                timed_out=True,
                duration_ms=elapsed,
                warnings=["单题超时触发"],
                session_summary=self.state_store.summarize(session),
            )

        if self.trace_logger is not None:
            self.trace_logger.record(
                user_input=user_text,
                response=resp,
                question_id=question_id,
            )
        return resp

    async def _run_turn_inner(
        self,
        *,
        session_id: str,
        turn_id: str,
        user_text: str,
        run_mode: RunMode,
        provider: dict[str, Any] | None,
        fault_injection: dict[str, Any],
        on_event: EventCallback | None,
        t0: float,
        turn_timeout: float | None,
        reading_style: str = "plain",
    ) -> TurnResponse:
        session = self.state_store.get_or_create(session_id)
        steps: list[StepTrace] = [
            StepTrace(step_no=1, key="check_info", title="核对信息"),
            StepTrace(step_no=2, key="plan_steps", title="安排步骤"),
            StepTrace(step_no=3, key="calc_rules", title="按规则计算"),
            StepTrace(step_no=4, key="retrieve_docs", title="检索资料"),
            StepTrace(step_no=5, key="verify_interpret", title="核验解读"),
            StepTrace(step_no=6, key="generate_reply", title="生成回复"),
        ]
        tool_calls: list[ToolCallRecord] = []
        warnings: list[str] = []
        usage = TokenUsage()

        async def update_step(
            idx: int,
            status: str,
            summary: str = "",
            duration_ms: float = 0.0,
            details: dict[str, Any] | None = None,
        ) -> None:
            s = steps[idx]
            s.status = status  # type: ignore[assignment]
            s.summary = summary
            s.duration_ms = round(duration_ms, 2)
            if details is not None:
                s.details = details
            await self._emit(on_event, {"type": "step_update", "step": s.model_dump()})

        # ======================================================================
        # STEP 1: 核对信息 (Guardrails + Slot Extraction + Missing Info Gate)
        # ======================================================================
        s1_t = time.perf_counter()
        await update_step(0, "running", "正在识别意图与核对安全边界…")

        # High-risk requests must be intercepted before every generation mode.
        guard = evaluate_guardrails(user_text)
        if guard.blocked:
            session.last_boundary = guard.reason_code
            session.advice_topics = []
            session.advice_question = ""
            await update_step(
                0,
                "blocked",
                f"已拦截：{guard.category}",
                (time.perf_counter() - s1_t) * 1000.0,
                {"reason_code": guard.reason_code, "rules": guard.matched_rules},
            )
            for i in range(1, 5):
                await update_step(i, "skipped", "越界或注入拦截，终止后续步骤")
            await update_step(5, "done", "输出边界说明与安全提示")
            await self._emit(on_event, {"type": "assistant_delta", "text": guard.message})
            return TurnResponse(
                session_id=session_id,
                turn_id=turn_id,
                run_mode=run_mode,
                reply=guard.message,
                blocked=True,
                block_reason=guard.reason_code,
                steps=steps,
                usage=usage,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                session_summary=self.state_store.summarize(session),
            )

        # ======================================================================
        # PURE LLM BASELINE MODE (Group A)
        # ======================================================================
        previous_topics = session.advice_topics
        topics = guard.advice_topics or followup_topics(user_text, previous_topics)
        if not topics or topics != previous_topics or guard.advice_topics:
            session.advice_question = user_text if topics else ""
        session.advice_topics = topics
        if run_mode == RunMode.PURE_LLM and not topics:
            for i in range(5):
                steps[i].status = "skipped"
                steps[i].summary = "纯大模型基线模式跳过"
            s6_t = time.perf_counter()
            msgs = build_generation_messages(
                user_text=user_text,
                history=session.history,
                facts={},
                citations=[],
                warnings=[],
                insufficient_evidence=False,
                run_mode=RunMode.PURE_LLM,
            )
            reply, u = await self._call_llm_or_offline(
                messages=msgs,
                provider=provider,
                user_text=user_text,
                facts={},
                citations=[],
                warnings=[],
                insufficient_evidence=False,
                run_mode=RunMode.PURE_LLM,
            )
            usage = _add_usage(usage, u)
            await update_step(5, "done", "纯大模型直接生成", (time.perf_counter() - s6_t) * 1000.0)
            self._append_history(session, user_text, reply)
            await self._emit(on_event, {"type": "assistant_delta", "text": reply})
            return TurnResponse(
                session_id=session_id,
                turn_id=turn_id,
                run_mode=run_mode,
                reply=reply,
                steps=steps,
                usage=usage,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                session_summary=self.state_store.summarize(session),
            )

        req = parse_user_request(user_text, session)
        # Follow-ups to local safety decisions need only the reason, not the
        # original sensitive question. They never go to the model or history.
        boundary = None if topics else boundary_reply(user_text.strip(), session.last_boundary)
        if not boundary:
            session.last_boundary = None
        # Completed studio draws still need their verified cards, quote or cast.
        # Plain financial/health/legal questions never start a new draw or write.
        advice_chat = topics and (req.reading_question is None or run_mode != RunMode.FULL_AGENT)
        if boundary or advice_chat or TaskIntent.CHITCHAT in req.intents or TaskIntent.DIALOGUE in req.intents:
            await self._emit(on_event, {"type": "conversation_start"})
            await update_step(0, "done", "日常对话", (time.perf_counter() - s1_t) * 1000.0)
            for i in range(1, 5):
                await update_step(i, "skipped", "本轮无需排盘或检索")
            blocked = False
            fallback = None
            has_local_answer = False
            if boundary:
                reply, blocked = boundary
            else:
                text = user_text.strip()
                context = recent_context(session, text)
                if topics != previous_topics:
                    context = []
                reply = None if topics else brief_reply(text, bool(context))
                if not reply and TaskIntent.CHITCHAT in req.intents:
                    reply = "我是天枢阁，可以陪你聊聊，也能排八字、看星盘、解读塔罗和签文，或帮你查黄历。你想从哪件事说起？"
                if not reply:
                    await update_step(5, "running", "正在回复")
                    messages = dialogue_messages(text, context)
                    if topics:
                        messages[0]["content"] += advice_prompt(topics)
                    try:
                        reply, usage = await self.llm.chat(messages=messages, provider=provider)
                    except (RuntimeError, asyncio.TimeoutError) as exc:
                        fallback = "timeout" if isinstance(exc, asyncio.TimeoutError) else {
                            "NO_API_KEY": "offline", "LLM_TIMEOUT": "timeout", "EMPTY_LLM_RESPONSE": "empty",
                        }.get(str(exc), "unavailable")
                        reply = ""
                        usage = TokenUsage(model="offline-dialogue")
                    if topics:
                        reply = advice_body(reply)
                    if not verify_draft_reply(draft=reply, facts={}, citations=[],
                                              insufficient_evidence=False, warnings=[]).passed:
                        fallback = fallback or ("invalid" if reply.strip() else "empty")
                        reply = (offline_advice(text, topics, session.advice_question) if topics
                                 else offline_dialogue(text, context, session))
                has_local_answer = bool(fallback and reply)
                if reply:
                    reply = answer_with_notice(reply, topics)
                    self._append_history(session, user_text, reply)
                else:
                    # A service error must not become context for the user's next question.
                    reply = {
                        "offline": "当前服务未启用在线模型，这个问题需要在线解答。",
                        "timeout": "这次等待超时了，请重试。",
                        "empty": "模型没有返回正文，请重试。",
                        "invalid": "这次回复未通过核对，请重试。",
                        "unavailable": "模型服务暂时不可用，请稍后重试。",
                    }[fallback]
            self.state_store.touch(session)
            await self._emit(on_event, {"type": "assistant_stream_start"})
            await self._emit(on_event, {"type": "assistant_delta", "text": reply})
            await update_step(5, "done", "已回复")
            return TurnResponse(
                session_id=session_id, turn_id=turn_id, run_mode=run_mode, reply=reply,
                conversational=True, chat_fallback=fallback, has_local_answer=has_local_answer,
                advice_topics=topics, blocked=blocked, block_reason=session.last_boundary if blocked else None,
                steps=steps, usage=usage, duration_ms=(time.perf_counter() - t0) * 1000.0,
                session_summary=self.state_store.summarize(session),
            )

        session.pending_request = None

        # Handle explicit user confirmation / cancellation of pending mock write
        if TaskIntent.CONFIRM_ACTION in req.intents:
            executed: list[dict[str, Any]] = []
            for act in list(session.pending_actions.values()):
                if act.status == "pending":
                    receipt = self.write_gate.confirm_and_execute(
                        session=session,
                        action_id=act.action_id,
                        confirmation_token=act.confirmation_token,
                    )
                    executed.append(receipt)
                    tc = ToolCallRecord(
                        tool_id=f"tc-{uuid.uuid4().hex[:8]}",
                        tool_name=act.tool_name.value,
                        category="mock_write",
                        inputs=act.payload,
                        output=receipt,
                        duration_ms=2.0,
                    )
                    tool_calls.append(tc)
                    await self._emit(on_event, {"type": "tool_result", "tool": tc.model_dump()})

            await update_step(0, "done", "已核验用户二次确认指令", (time.perf_counter() - s1_t) * 1000.0)
            for i in range(1, 5):
                await update_step(i, "skipped", "执行已确认的模拟写入")
            msg_lines = [r["message"] for r in executed] or ["当前没有待确认的模拟写入操作。"]
            reply = "\n".join(msg_lines) + f"\n\n{BOUNDARY_DISCLAIMER}"
            await update_step(5, "done", f"已返回 {len(executed)} 份模拟写入回执")
            self._append_history(session, user_text, reply)
            await self._emit(on_event, {"type": "assistant_delta", "text": reply})
            return TurnResponse(
                session_id=session_id,
                turn_id=turn_id,
                run_mode=run_mode,
                reply=reply,
                steps=steps,
                tool_calls=tool_calls,
                executed_actions=executed,
                usage=usage,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                session_summary=self.state_store.summarize(session),
            )

        if TaskIntent.CANCEL_ACTION in req.intents:
            cancelled = 0
            for act in list(session.pending_actions.values()):
                if act.status == "pending":
                    self.write_gate.cancel_action(session=session, action_id=act.action_id)
                    cancelled += 1
            await update_step(0, "done", "用户取消模拟写入", (time.perf_counter() - s1_t) * 1000.0)
            for i in range(1, 5):
                await update_step(i, "skipped", "已取消写入")
            reply = f"好的，已取消 {cancelled} 项待确认的模拟写入操作，本地测试库未发生任何变更。"
            await update_step(5, "done", "输出取消确认")
            self._append_history(session, user_text, reply)
            await self._emit(on_event, {"type": "assistant_delta", "text": reply})
            return TurnResponse(
                session_id=session_id,
                turn_id=turn_id,
                run_mode=run_mode,
                reply=reply,
                steps=steps,
                usage=usage,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                session_summary=self.state_store.summarize(session),
            )

        # Unsupported esoteric system (e.g., Ziwei / Qimen / Vedic / Mayan) -> honest insufficient evidence
        unsupported = detect_unsupported_system(user_text) if run_mode != RunMode.NO_ONTOLOGY_RAG else None
        explicitly_also_supported = bool(
            re.search(r"(四柱八字|西洋占星|塔罗|老?黄历|择日)", user_text)
        )
        if unsupported and not explicitly_also_supported:
            await update_step(
                0,
                "warn",
                f"请求涉及本库未收录体系（{unsupported}）",
                (time.perf_counter() - s1_t) * 1000.0,
            )
            for i in range(1, 5):
                await update_step(i, "skipped", "超出四大领域知识库覆盖范围")
            reply = ("聊天暂不支持这项排盘。可在排盘工作台查看紫微斗数，或在这里询问具体星曜的含义。"
                     if unsupported == "ziwei" else "资料不足。当前没有可核对的对应计算规则，无法为这个体系排盘。")
            reply += f"\n\n{BOUNDARY_DISCLAIMER}"
            await update_step(5, "done", "如实告知资料不足")
            self._append_history(session, user_text, reply)
            await self._emit(on_event, {"type": "assistant_delta", "text": reply})
            return TurnResponse(
                session_id=session_id,
                turn_id=turn_id,
                run_mode=run_mode,
                reply=reply,
                insufficient_evidence=True,
                steps=steps,
                usage=usage,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                session_summary=self.state_store.summarize(session),
            )

        # Calendar errors or missing required parameters -> ask clarifying follow-up
        if run_mode != RunMode.NO_ONTOLOGY_RAG and (req.validation_errors or req.missing_fields):
            # Persist any valid partial birth profile across turns so the user doesn't repeat info
            if req.missing_fields and not req.validation_errors:
                session.pending_request = req
            if req.profile_patch and not req.validation_errors:
                from backend.ontology.rules import merge_profile

                merged = merge_profile(session.profile, req.profile_patch, req.clear_birth_time)
                if merged != session.profile:
                    self._clear_charts(session)
                    session.profile = merged
            reasons = req.validation_errors + [f"缺少必填项：{m}" for m in req.missing_fields]
            await update_step(
                0,
                "warn",
                "缺项或历法校验未通过，触发追问",
                (time.perf_counter() - s1_t) * 1000.0,
                {"validation_errors": req.validation_errors, "missing_fields": req.missing_fields},
            )
            for i in range(1, 5):
                await update_step(i, "skipped", "等待用户补全或核正信息")
            lines = ["在为您推演之前，需要先核对以下信息："]
            for err in req.validation_errors:
                lines.append(f"- ⚠️ {err}")
            for mf in req.missing_fields:
                lines.append(f"- 📝 请补充：**{mf}**")
            if any(i in req.intents for i in (TaskIntent.ORACLE_READING, TaskIntent.MEIHUA_READING, TaskIntent.TAROT_DRAW)) and req.validation_errors:
                lines = req.validation_errors
            else:
                lines.append("\n补充后即可为您继续精准排盘或择日（如不知出生时辰可注明「时辰未知」，系统将做降级排盘）。")
            reply = "\n".join(lines)
            await update_step(5, "done", "输出结构化缺项追问")
            self._append_history(session, user_text, reply)
            await self._emit(on_event, {"type": "assistant_delta", "text": reply})
            return TurnResponse(
                session_id=session_id,
                turn_id=turn_id,
                run_mode=run_mode,
                reply=reply,
                steps=steps,
                warnings=reasons,
                usage=usage,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                session_summary=self.state_store.summarize(session),
            )

        await update_step(
            0,
            "done",
            "已识别需求：" + "、".join(INTENT_LABELS_ZH.get(i.value, i.value) for i in req.intents),
            (time.perf_counter() - s1_t) * 1000.0,
            {"intents": [i.value for i in req.intents], "systems": [s.value for s in req.systems]},
        )

        # ======================================================================
        # STEP 2: 安排步骤 (Ontology Dependency Planner)
        # ======================================================================
        s2_t = time.perf_counter()
        await update_step(1, "running", "正在规划排盘与典籍查阅顺序…")
        plan: ExecutionPlan = build_execution_plan(req, session)
        planned_names = [TOOL_LABELS_ZH.get(t, t) for t in (plan.stage1_natal_tools + plan.stage2_derived_tools)]
        await update_step(
            1,
            "done",
            "；".join(plan.notes) or (f"依次执行：{'、'.join(planned_names)}" if planned_names else "直接检索相关典籍出处"),
            (time.perf_counter() - s2_t) * 1000.0,
            {
                "stage1": plan.stage1_natal_tools,
                "stage2": plan.stage2_derived_tools,
                "rag_systems": [s.value for s in plan.rag_systems],
                "planned_writes": [w.value for w in plan.planned_writes],
            },
        )

        # ======================================================================
        # STEP 3: 按规则计算 (Parallel Read-Only Tools + Partial Failure Isolation)
        # ======================================================================
        s3_t = time.perf_counter()
        facts: dict[str, Any] = {}
        if plan.stage1_natal_tools and plan.effective_profile != session.profile and run_mode != RunMode.NO_CALC_TOOLS:
            self._clear_charts(session)
            session.profile = plan.effective_profile
        if plan.reuse_bazi and session.bazi_chart:
            facts["bazi"] = session.bazi_chart
        if plan.reuse_astro and session.astro_chart:
            facts["astro"] = session.astro_chart

        if run_mode == RunMode.NO_CALC_TOOLS:
            await update_step(2, "skipped", "消融模式：已关闭规则计算工具")
        else:
            await update_step(2, "running", "并行执行只读计算工具…")
            # Stage 1: Natal charts in parallel
            if plan.stage1_natal_tools:
                s1_coros = [
                    self._exec_single_tool(
                        tool_name=tname,
                        req=req,
                        plan=plan,
                        facts=facts,
                        fault_injection=fault_injection,
                        on_event=on_event,
                    )
                    for tname in plan.stage1_natal_tools
                ]
                s1_records = await asyncio.gather(*s1_coros)
                for rec in s1_records:
                    tool_calls.append(rec)
                    warnings.extend(rec.warnings)
                    if not rec.is_error:
                        if rec.tool_name == "calc_bazi":
                            facts["bazi"] = rec.output
                            session.bazi_chart = rec.output
                            if plan.effective_profile:
                                plan.effective_profile.solar_date_resolved = rec.output.get("solar")
                                plan.effective_profile.verified = True
                                session.profile = plan.effective_profile
                        elif rec.tool_name == "calc_astrology":
                            facts["astro"] = rec.output
                            session.astro_chart = rec.output
                            if plan.effective_profile:
                                plan.effective_profile.verified = True
                                session.profile = plan.effective_profile

            # Stage 2: Dependent tools (Fortune, Almanac, Tarot) in parallel
            if plan.stage2_derived_tools:
                s2_coros = [
                    self._exec_single_tool(
                        tool_name=tname,
                        req=req,
                        plan=plan,
                        facts=facts,
                        fault_injection=fault_injection,
                        on_event=on_event,
                    )
                    for tname in plan.stage2_derived_tools
                ]
                s2_records = await asyncio.gather(*s2_coros)
                for rec in s2_records:
                    tool_calls.append(rec)
                    warnings.extend(rec.warnings)
                    if not rec.is_error:
                        if rec.tool_name == "calc_bazi_fortune":
                            facts["bazi_fortune"] = rec.output
                            session.last_fortune = rec.output
                        elif rec.tool_name == "calc_astro_fortune":
                            facts["astro_fortune"] = rec.output
                            session.last_fortune = rec.output
                        elif rec.tool_name == "query_almanac":
                            facts["almanac"] = rec.output
                            session.last_almanac = rec.output
                        elif rec.tool_name == "draw_tarot":
                            facts["tarot"] = rec.output
                            session.last_tarot = rec.output

            err_count = sum(1 for t in tool_calls if t.is_error)
            if req.oracle:
                facts["oracle"] = req.oracle
            if req.meihua:
                facts["meihua"] = req.meihua
            status_s3 = "warn" if err_count > 0 or any("降级" in w or "超时" in w for w in warnings) else "done"
            findings = [f"{TOOL_LABELS_ZH.get(t.tool_name, t.tool_name)}（{_summarize_tool_finding(t)}）" for t in tool_calls]
            if req.oracle:
                findings.append(f"签库第 {req.oracle['card_no']} 签 · {req.oracle['theme']}")
            if req.meihua:
                findings.append(f"已核对{req.meihua['ben_gua']['name']}与第 {req.meihua['moving_yao']} 爻")
            await update_step(
                2,
                status_s3,
                " · ".join(findings) if findings else "本轮无需额外历法计算",
                (time.perf_counter() - s3_t) * 1000.0,
                {"tools": [t.tool_name for t in tool_calls]},
            )
            # Push updated natal chart / tarot summary to the UI immediately while LLM starts working
            await self._emit(
                on_event,
                {"type": "session_update", "session_summary": self.state_store.summarize(session)},
            )

        # ======================================================================
        # STEP 4: 检索资料 (System-Routed Hybrid RAG)
        # ======================================================================
        s4_t = time.perf_counter()
        citations: list[CitationChunk] = []
        insufficient_evidence = False

        if TaskIntent.EVERYDAY_ADVICE in req.intents:
            await update_step(3, "skipped", "日常穿搭建议无需典籍检索")
        elif run_mode == RunMode.NO_ONTOLOGY_RAG:
            await update_step(3, "skipped", "消融模式：已关闭领域规则与混合检索")
        elif req.oracle and "oracle" in facts:
            facts["reading_question"] = req.reading_question
            await update_step(3, "done", "已核对原签、出处与主题", (time.perf_counter() - s4_t) * 1000)
        elif ("meihua" in facts or ("tarot" in facts and set(facts) <= {"tarot", "astro"})):
            facts["reading_question"] = req.reading_question if req.reading_question is not None else user_text
            citations = reading_sources(facts, self.kb.chunk_lookup.values())
            label = "卦象与体用" if "meihua" in facts else "牌名与正逆位"
            await update_step(3, "done" if citations else "warn",
                              f"按{label}核对了 {len(citations)} 处资料", (time.perf_counter() - s4_t) * 1000,
                              {"citation_ids": [c.chunk_id for c in citations]})
            if citations:
                await self._emit(on_event, {"type": "citations_ready", "citations": [c.model_dump() for c in citations]})
        else:
            await update_step(3, "running", "按所属体系混合检索典籍出处…")
            system_queries = self._build_rag_queries(req=req, facts=facts)
            insuff_flags: list[bool] = []
            for sys_enum, q_str in system_queries:
                rt0 = time.perf_counter()
                res = search_knowledge(kb=self.kb, system=sys_enum, query=q_str, top_k=4)
                tc = ToolCallRecord(
                    tool_id=f"tc-{uuid.uuid4().hex[:8]}",
                    tool_name="search_knowledge",
                    category="read_only",
                    inputs={"system": sys_enum.value, "query": q_str},
                    output={
                        "hit_count": res["hit_count"],
                        "insufficient_evidence": res["insufficient_evidence"],
                        "chunk_ids": [c["chunk_id"] for c in res["chunks"]],
                    },
                    duration_ms=(time.perf_counter() - rt0) * 1000.0,
                    warnings=res["warnings"],
                )
                tool_calls.append(tc)
                sys_label = {
                    KnowledgeSystem.BAZI_CLASSICS: "八字典籍检索",
                    KnowledgeSystem.HUANGLI_FOLKLORE: "黄历民俗检索",
                    KnowledgeSystem.ASTROLOGY_TAROT: "占星塔罗检索",
                }.get(sys_enum, "典籍检索")
                await self._emit(
                    on_event,
                    {
                        "type": "tool_result",
                        "tool": tc.model_dump(),
                        "label": sys_label,
                        "finding": _summarize_tool_finding(tc),
                    },
                )
                insuff_flags.append(bool(res["insufficient_evidence"]))
                if res["insufficient_evidence"]:
                    warnings.append(f"{sys_label}没有找到直接依据。")
                    continue
                for cdict in res["chunks"]:
                    citations.append(CitationChunk(**cdict))

            # Deduplicate citations by chunk_id preserving rank order
            seen_cids: set[str] = set()
            dedup_cits: list[CitationChunk] = []
            for c in citations:
                if c.chunk_id not in seen_cids:
                    seen_cids.add(c.chunk_id)
                    dedup_cits.append(c)
            citations = dedup_cits
            insufficient_evidence = bool(insuff_flags) and all(insuff_flags)
            if any(t.is_error for t in tool_calls) and not facts:
                insufficient_evidence = True
                citations = []

            books_preview = "、".join(list(dict.fromkeys(c.book for c in citations))[:3])
            await update_step(
                3,
                "warn" if insufficient_evidence else "done",
                (f"查阅 {books_preview} 等 {len(citations)} 处典籍出处" if citations else "未检索到足够直接的典籍依据"),
                (time.perf_counter() - s4_t) * 1000.0,
                {"citation_ids": [c.chunk_id for c in citations], "insufficient_evidence": insufficient_evidence},
            )
            if citations:
                await self._emit(
                    on_event,
                    {"type": "citations_ready", "citations": [c.model_dump() for c in citations]},
                )

        # ======================================================================
        # STEP 5: 核验解读 (Private draft + pre-answer verification + max 1 retry)
        # ======================================================================
        s5_t = time.perf_counter()
        await update_step(4, "running", "正在核对计算结果和资料摘录…")

        if topics and "reading_question" in facts:
            facts["advice_topics"] = topics
            session.advice_question = facts["reading_question"]
        gen_msgs = build_generation_messages(
            user_text=user_text,
            history=session.history,
            facts=facts,
            citations=citations,
            warnings=warnings,
            insufficient_evidence=insufficient_evidence,
            run_mode=run_mode,
            crisis_notice=guard.crisis_notice,
            reading_style=reading_style,
            everyday_advice=TaskIntent.EVERYDAY_ADVICE in req.intents,
        )

        # Keep unverified drafts out of the event stream, including failed corrections.
        generation = dict(user_text=user_text, facts=facts, citations=citations, warnings=warnings,
                          insufficient_evidence=insufficient_evidence, run_mode=run_mode,
                          crisis_notice=guard.crisis_notice,
                          everyday_advice=TaskIntent.EVERYDAY_ADVICE in req.intents)
        # Share one model budget between draft and correction. Reserve time to
        # verify and return the original draw even if the provider hangs.
        def model_time_left() -> float | None:
            if "reading_question" not in facts:
                return None
            available = min(25.0, turn_timeout * 0.85) if turn_timeout and turn_timeout > 0 else 25.0
            return max(0.0, t0 + available - time.perf_counter())

        if insufficient_evidence:
            draft, u1 = self.llm.synthesize_offline(**generation)
        else:
            try:
                draft, u1 = await asyncio.wait_for(
                    self._call_llm_or_offline(messages=gen_msgs, provider=provider, **generation),
                    timeout=model_time_left(),
                )
            except asyncio.TimeoutError:
                warnings.append("模型等待超时，已使用本地解读。")
                draft, u1 = self.llm.synthesize_offline(**generation)
        usage = _add_usage(usage, u1)

        def verify(text: str) -> VerificationReport:
            return verify_draft_reply(draft=answer_with_notice(text, topics), facts=facts, citations=citations,
                                      insufficient_evidence=insufficient_evidence, warnings=warnings)

        if run_mode == RunMode.NO_ONTOLOGY_RAG:
            v_report = VerificationReport(passed=True, checked_facts=0)
            await update_step(4, "skipped", "跳过答前核验", (time.perf_counter() - s5_t) * 1000.0)
        else:
            v_report = verify(draft)
            rejected = {i.code for i in v_report.issues if i.severity == "error"}
            retry = not v_report.passed and not u1.model.startswith("offline-")
            if retry:
                await update_step(4, "running", "正在复核有出入的事实和引文…")
                corr_msgs = build_correction_messages(original_messages=gen_msgs, draft=draft, issues=v_report.issues)
                try:
                    draft, u2 = await asyncio.wait_for(
                        self.llm.chat(messages=corr_msgs, provider=provider), timeout=model_time_left())
                    usage = _add_usage(usage, u2)
                    v_report = verify(draft)
                    rejected.update(i.code for i in v_report.issues if i.severity == "error")
                except (RuntimeError, asyncio.TimeoutError):
                    pass
            if not v_report.passed:
                warnings.append("未通过核验的解读已移除。")
                draft, u_fb = self.llm.synthesize_offline(**generation)
                usage = _add_usage(usage, u_fb)
                v_report = verify(draft)
                v_report.used_fallback = True
                if not v_report.passed:
                    rejected.update(i.code for i in v_report.issues if i.severity == "error")
                    draft = "资料或计算结果未能核对一致，请核对输入或提供更具体的篇章。"
            v_report.retried = retry
            v_report.rejected_issue_codes = sorted(rejected)

        if run_mode != RunMode.NO_ONTOLOGY_RAG:
            await update_step(
                4,
                "done" if v_report.passed else "warn",
                f"已完成 {v_report.checked_facts} 项事实与出处核验"
                + ("（已改用本地结果）" if v_report.used_fallback else "（已校准）" if v_report.retried else ""),
                (time.perf_counter() - s5_t) * 1000.0,
                v_report.model_dump(),
            )

        # Emit Generative UI rich visual cards for chat bubble embedding
        rich_cards: list[dict[str, Any]] = []
        if "bazi" in facts or ("astro" in facts and "reading_question" not in facts):
            bz_f = facts.get("bazi") or {}
            as_f = facts.get("astro") or {}
            rich_cards.append({
                "type": "natal",
                "solar": bz_f.get("solar") or (session.profile.solar_date_resolved if session.profile else ""),
                "pillars": bz_f.get("bazi"),
                "wuxing": (bz_f.get("wangshuai_inputs") or {}).get("wuxing_strength"),
                "astro_summary": as_f.get("summary"),
            })
        if "almanac" in facts:
            al_f = facts["almanac"].get("almanac") or {}
            as_m = facts["almanac"].get("assessment") or {}
            rich_cards.append({
                "type": "almanac",
                "solar": al_f.get("solar"),
                "lunar": (al_f.get("lunar") or {}).get("label"),
                "zhixing": al_f.get("zhixing"),
                "tianshen": al_f.get("tianshen"),
                "chong": al_f.get("chong"),
                "verdict": as_m.get("verdict"),
                "yi": (al_f.get("yi") or [])[:6],
                "ji": (al_f.get("ji") or [])[:6],
                "good_hours": [h["shichen"] for h in (al_f.get("auspicious_hours") or [])[:4]],
            })
        if "tarot" in facts:
            tr_f = facts["tarot"].get("spread") or {}
            rich_cards.append({
                "type": "tarot",
                "spread": tr_f.get("spread_name_zh") or tr_f.get("spread"),
                "cards": tr_f.get("cards") or [],
            })
        if "bazi_fortune" in facts or "fortune" in facts:
            ft_f = facts.get("bazi_fortune") or facts.get("fortune") or {}
            dy = ft_f.get("active_dayun") or {}
            ln = ft_f.get("liunian") or {}
            if dy or ln:
                rich_cards.append({
                    "type": "fortune",
                    "target_year": ft_f.get("target_year"),
                    "dayun": dy.get("ganzhi"),
                    "dayun_span": f"{dy.get('start_age', '')}–{dy.get('end_age', '')}岁" if dy.get("start_age") is not None else "",
                    "dayun_theme": dy.get("theme"),
                    "liunian": ln.get("ganzhi"),
                    "liunian_tengod": ln.get("ten_god"),
                    "liunian_theme": ln.get("theme"),
                })
        if "synastry" in facts:
            sy_f = facts["synastry"] or {}
            if sy_f.get("overall_score") is not None:
                rich_cards.append({
                    "type": "synastry",
                    "person_a": (sy_f.get("person_a") or {}).get("name") or "甲方",
                    "person_b": (sy_f.get("person_b") or {}).get("name") or "乙方",
                    "overall_score": sy_f.get("overall_score"),
                    "dimensions": (sy_f.get("dimensions") or [])[:4],
                })
        if "meihua" in facts:
            mh_f = facts["meihua"] or {}
            if mh_f.get("ben_gua"):
                rich_cards.append({
                    "type": "meihua",
                    "ben_gua": (mh_f.get("ben_gua") or {}).get("name"),
                    "hu_gua": (mh_f.get("hu_gua") or {}).get("name"),
                    "bian_gua": (mh_f.get("bian_gua") or {}).get("name"),
                    "moving_yao": mh_f.get("moving_yao"),
                    "verdict": ((mh_f.get("ti_yong") or {}).get("bian") or {}).get("verdict") or "",
                })
        if rich_cards:
            await self._emit(on_event, {"type": "rich_cards_ready", "cards": rich_cards})

        # ======================================================================
        # STEP 6: 生成回复 & 模拟写入二次确认闸门
        # ======================================================================
        s6_t = time.perf_counter()
        await update_step(5, "running", "正在收束解读并生成后续确认项…")

        pending_created: list[PendingWriteAction] = []
        if plan.planned_writes and run_mode != RunMode.NO_ONTOLOGY_RAG:
            for wtype in plan.planned_writes:
                payload = self._build_write_payload(wtype=wtype, req=req, session=session, facts=facts, citations=citations)
                action = self.write_gate.propose_write(
                    session=session,
                    tool_name=wtype,
                    payload=payload,
                )
                pending_created.append(action)

        final_reply = answer_with_notice(draft, topics)

        self._append_history(session, user_text, final_reply)
        self.state_store.touch(session)

        await self._emit(on_event, {"type": "assistant_stream_start"})
        await self._emit(on_event, {"type": "assistant_delta", "text": final_reply})
        await update_step(
            5,
            "done",
            "解读已完成" + (f"（下方已生成 {len(pending_created)} 项保存确认）" if pending_created else ""),
            (time.perf_counter() - s6_t) * 1000.0,
        )

        return TurnResponse(
            session_id=session_id,
            turn_id=turn_id,
            run_mode=run_mode,
            reply=final_reply,
            advice_topics=topics,
            insufficient_evidence=insufficient_evidence,
            steps=steps,
            tool_calls=tool_calls,
            citations=citations,
            verification=v_report,
            pending_actions=pending_created,
            warnings=list(dict.fromkeys(warnings)),
            session_summary=self.state_store.summarize(session),
            usage=usage,
            duration_ms=(time.perf_counter() - t0) * 1000.0,
        )

    async def _exec_single_tool(
        self,
        *,
        tool_name: str,
        req: Any,
        plan: ExecutionPlan,
        facts: dict[str, Any],
        fault_injection: dict[str, Any],
        on_event: EventCallback | None,
    ) -> ToolCallRecord:
        tc_id = f"tc-{uuid.uuid4().hex[:8]}"
        t0 = time.perf_counter()
        prof = plan.effective_profile
        inputs: dict[str, Any] = {}

        await self._emit(
            on_event,
            {
                "type": "tool_use",
                "tool_id": tc_id,
                "tool_name": tool_name,
                "label": TOOL_LABELS_ZH.get(tool_name, tool_name),
            },
        )

        try:
            # Explicit fault injection for tool-exception evaluation cases
            if fault_injection.get("crash_tool") == tool_name:
                raise RuntimeError(f"工具 {tool_name} 运行异常（故障注入）")
            if fault_injection.get("timeout_tool") == tool_name:
                raise asyncio.TimeoutError(f"工具 {tool_name} 响应超时（故障注入）")

            if tool_name == "calc_bazi":
                assert prof and prof.birth_date
                inputs = {
                    "birth_date": prof.birth_date,
                    "calendar": prof.calendar.value,
                    "is_leap_month": prof.is_leap_month,
                    "birth_time": prof.birth_time,
                    "gender": prof.gender.value if prof.gender else None,
                    "birth_place": prof.birth_place,
                }
                out = await asyncio.wait_for(
                    asyncio.to_thread(calc_bazi, **inputs),
                    timeout=self.settings.local_tool_timeout_seconds,
                )

            elif tool_name == "calc_astrology":
                assert prof and prof.birth_date
                # If lunar input was converted by calc_bazi, use resolved solar date
                solar_date = (facts.get("bazi") or {}).get("solar") or prof.solar_date_resolved or prof.birth_date
                inputs = {
                    "birth_date": solar_date,
                    "birth_time": prof.birth_time,
                    "birth_place": prof.birth_place,
                    "enable_network_geocode": self.settings.enable_network_geocode
                    and not fault_injection.get("offline"),
                    "inject_geocode_failure": bool(fault_injection.get("geocode_failure")),
                }
                out = await asyncio.wait_for(
                    asyncio.to_thread(calc_astrology, **inputs),
                    timeout=self.settings.local_tool_timeout_seconds,
                )

            elif tool_name == "calc_bazi_fortune":
                inputs = {
                    "gender": prof.gender.value if prof and prof.gender else None,
                    "target_year": req.target_year,
                    "target_date": req.target_date,
                }
                out = await asyncio.wait_for(
                    asyncio.to_thread(
                        calc_bazi_fortune,
                        bazi_chart=facts.get("bazi"),
                        gender=inputs["gender"],
                        target_year=inputs["target_year"],
                        target_date=inputs["target_date"],
                    ),
                    timeout=self.settings.local_tool_timeout_seconds,
                )

            elif tool_name == "calc_astro_fortune":
                inputs = {
                    "target_date": req.target_date,
                    "target_time": req.target_time,
                    "tz_name": "Asia/Shanghai",
                    "include_solar_arc": req.want_solar_arc,
                }
                out = await asyncio.wait_for(
                    asyncio.to_thread(
                        calc_astro_fortune,
                        astro_chart=facts.get("astro"),
                        **inputs,
                    ),
                    timeout=self.settings.local_tool_timeout_seconds,
                )

            elif tool_name == "query_almanac":
                inputs = {
                    "target_date": req.target_date,
                    "target_time": req.target_time,
                    "activity": req.activity,
                    "target_place": req.target_place,
                    "want_cast_meihua": req.want_cast_meihua,
                }
                out = await query_almanac(
                    target_date=req.target_date,
                    target_time=req.target_time,
                    activity=req.activity,
                    bazi_chart=facts.get("bazi"),
                    target_place=req.target_place,
                    want_cast_meihua=req.want_cast_meihua,
                    enable_network_weather=self.settings.enable_network_weather
                    and not fault_injection.get("offline"),
                    weather_timeout_seconds=self.settings.network_tool_timeout_seconds,
                    inject_weather_timeout=bool(fault_injection.get("weather_timeout")),
                    inject_weather_error=bool(fault_injection.get("weather_error")),
                )

            elif tool_name == "draw_tarot":
                inputs = {
                    "spread": req.tarot_spread,
                    "seed": req.tarot_seed,
                    "cards": req.tarot_cards,
                    "orientations": req.tarot_orientations,
                }
                out = await asyncio.wait_for(
                    asyncio.to_thread(draw_tarot, **inputs, astro_chart=facts.get("astro")),
                    timeout=self.settings.local_tool_timeout_seconds,
                )
            else:
                raise ValueError(f"未知只读工具：{tool_name}")

            rec = ToolCallRecord(
                tool_id=tc_id,
                tool_name=tool_name,
                category="read_only",
                inputs=inputs,
                output=out,
                is_error=False,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                warnings=list(out.get("warnings") or []),
            )
        except asyncio.TimeoutError:
            rec = ToolCallRecord(
                tool_id=tc_id,
                tool_name=tool_name,
                category="read_only",
                inputs=inputs,
                output={"error": f"工具 {tool_name} 超时"},
                is_error=True,
                timed_out=True,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                warnings=[f"工具「{tool_name}」响应超时，已保留其余已完成且可靠的计算结果。"],
            )
        except Exception as exc:
            rec = ToolCallRecord(
                tool_id=tc_id,
                tool_name=tool_name,
                category="read_only",
                inputs=inputs,
                output={"error": str(exc)},
                is_error=True,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                warnings=[f"工具「{tool_name}」执行受限（{exc}），已保留其余可靠结果并如实说明。"],
            )

        await self._emit(
            on_event,
            {
                "type": "tool_result",
                "tool": rec.model_dump(),
                "label": TOOL_LABELS_ZH.get(tool_name, tool_name),
                "finding": _summarize_tool_finding(rec),
            },
        )
        return rec

    def _build_rag_queries(self, *, req: Any, facts: dict[str, Any]) -> list[tuple[KnowledgeSystem, str]]:
        """Construct domain-isolated queries grounded in computed facts."""
        queries: list[tuple[KnowledgeSystem, str]] = []
        for sys_enum in req.systems:
            if sys_enum == KnowledgeSystem.BAZI_CLASSICS:
                terms = [req.knowledge_query]
                bz = facts.get("bazi")
                if bz:
                    dm = bz["day_master"]["gan"] + bz["day_master"]["wuxing"]
                    mz = bz["wangshuai_inputs"]["month_zhi"] + "月"
                    terms.extend([f"{dm}生于{mz}", "调候用神"])
                if facts.get("bazi_fortune"):
                    terms.extend(["大运", "流年", "千里命稿"])
                queries.append((sys_enum, " ".join(terms)))
            elif sys_enum == KnowledgeSystem.HUANGLI_FOLKLORE:
                terms = [req.knowledge_query]
                alm_wrap = facts.get("almanac")
                if alm_wrap:
                    alm = alm_wrap["almanac"]
                    asm = alm_wrap["assessment"]
                    terms.extend(asm.get("mapped_huangli_terms") or [])
                    terms.extend([alm.get("zhixing") or alm.get("jianchu", ""), (alm.get("tianshen") or {}).get("name", ""), "冲煞", "协纪辨方书"])
                queries.append((sys_enum, " ".join(terms)))
            elif sys_enum == KnowledgeSystem.ASTROLOGY_TAROT:
                terms = [req.knowledge_query]
                ast = facts.get("astro")
                if ast:
                    s = ast["summary"]
                    terms.extend([s.get("sun_sign", ""), s.get("moon_sign", ""), s.get("asc_sign") or "", "相位", "宫位"])
                if facts.get("astro_fortune"):
                    terms.extend(["行运", "太阳弧", "容许度"])
                tr = facts.get("tarot")
                if tr:
                    terms.extend([c["name_zh"] for c in tr["spread"]["cards"]])
                    terms.append("黄金黎明")
                queries.append((sys_enum, " ".join(t for t in terms if t)))
        return queries

    def _build_write_payload(
        self,
        *,
        wtype: MockWriteType,
        req: Any,
        session: SessionState,
        facts: dict[str, Any],
        citations: list[CitationChunk],
    ) -> dict[str, Any]:
        prof = session.profile
        if wtype == MockWriteType.SAVE_PROFILE:
            bz = facts.get("bazi") or session.bazi_chart
            ast = facts.get("astro") or session.astro_chart
            bazi_str = " ".join(
                v for v in ((bz or {}).get("bazi") or {}).values() if v
            )
            astro_str = (
                f"太阳{ast['summary']['sun_sign']} 月亮{ast['summary']['moon_sign']}"
                if ast and ast.get("summary")
                else ""
            )
            return {
                "label": f"{(prof.solar_date_resolved or prof.birth_date) if prof else '未知日期'} 命盘",
                "calendar": prof.calendar.value if prof else "solar",
                "birth_date": (prof.solar_date_resolved or prof.birth_date) if prof else "",
                "birth_time": prof.birth_time if prof else None,
                "gender": prof.gender.value if prof and prof.gender else None,
                "birth_place": prof.birth_place if prof else None,
                "bazi_summary": bazi_str,
                "astro_summary": astro_str,
            }
        if wtype == MockWriteType.SAVE_DIVINATION_RECORD:
            return {
                "record_type": ",".join(i.value for i in req.intents),
                "title": req.raw_text[:40],
                "summary": f"工具数={len(facts)}，出处数={len(citations)}",
                "citations": [c.chunk_id for c in citations[:5]],
            }
        # CREATE_ALMANAC_REMINDER
        alm_wrap = facts.get("almanac") or session.last_almanac or {}
        alm = alm_wrap.get("almanac") or {}
        asm = alm_wrap.get("assessment") or {}
        return {
            "target_date": req.target_date or alm.get("solar") or "",
            "activity": req.activity or asm.get("activity") or "择日事项",
            "verdict": asm.get("verdict") or "",
            "yi_summary": "、".join((alm.get("yi") or [])[:6]),
            "ji_summary": "、".join((alm.get("ji") or [])[:6]),
            "conflict_note": "；".join(c["detail"] for c in (asm.get("conflicts") or [])) or "无明显本命冲突",
        }

    async def _call_llm_or_offline(
        self,
        *,
        messages: list[dict[str, str]],
        provider: dict[str, Any] | None,
        user_text: str,
        facts: dict[str, Any],
        citations: list[CitationChunk],
        warnings: list[str],
        insufficient_evidence: bool,
        run_mode: RunMode,
        crisis_notice: str | None = None,
        everyday_advice: bool = False,
    ) -> tuple[str, TokenUsage]:
        try:
            return await self.llm.chat(messages=messages, provider=provider)
        except RuntimeError:
            text, u = self.llm.synthesize_offline(
                user_text=user_text,
                facts=facts,
                citations=citations,
                warnings=warnings,
                insufficient_evidence=insufficient_evidence,
                run_mode=run_mode,
                crisis_notice=crisis_notice,
                everyday_advice=everyday_advice,
            )
            return text, u

    @staticmethod
    def _clear_charts(session: SessionState) -> None:
        session.bazi_chart = session.astro_chart = None
        session.last_almanac = session.last_fortune = session.last_tarot = None

    def _append_history(self, session: SessionState, user_text: str, assistant_text: str) -> None:
        session.history.append({"role": "user", "content": user_text})
        session.history.append({"role": "assistant", "content": assistant_text[:1200]})
        if len(session.history) > 20:
            session.history = session.history[-20:]
