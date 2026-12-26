"""OpenAI-compatible Async LLM Adapter with Token/Cost Accounting & Offline Synthesizer.

SECURITY:
- `api_key` is sent ONLY in the outbound Authorization header.
- Never logged or echoed back in error messages.
"""

from __future__ import annotations

import json
import re
from typing import Any, Awaitable, Callable

import httpx

from backend.config import Settings
from backend.llm.divination import offline_reading
from backend.llm.grounding import evidence_line, evidence_question, select_evidence
from backend.ontology.guardrails import BOUNDARY_DISCLAIMER
from backend.ontology.schemas import CitationChunk, RunMode, TokenUsage

DeltaCallback = Callable[[str], Awaitable[None]]


def _completions_url(base_url: str) -> str:
    trimmed = (base_url or "").rstrip("/")
    if re.search(r"/v\d+$", trimmed):
        return f"{trimmed}/chat/completions"
    return f"{trimmed}/v1/chat/completions"


def _responses_url(base_url: str) -> str:
    trimmed = (base_url or "").rstrip("/")
    if re.search(r"/v\d+$", trimmed):
        return f"{trimmed}/responses"
    return f"{trimmed}/v1/responses"


def _extract_responses_text(data: dict[str, Any]) -> str:
    if isinstance(data.get("output_text"), str) and data["output_text"].strip():
        return data["output_text"].strip()
    pieces: list[str] = []
    for item in data.get("output") or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "message":
            for part in item.get("content") or []:
                if isinstance(part, dict) and part.get("type") in {"output_text", "text"}:
                    txt = part.get("text")
                    if isinstance(txt, str):
                        pieces.append(txt)
    return "".join(pieces).strip()


def _parse_responses_sse(raw_text: str) -> tuple[str, dict[str, Any]]:
    """Parse SSE stream from OpenAI /v1/responses (required by many Codex routers)."""
    deltas: list[str] = []
    final_obj: dict[str, Any] = {}
    for line in raw_text.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        data_str = line[5:].strip()
        if not data_str or data_str == "[DONE]":
            continue
        try:
            ev = json.loads(data_str)
        except json.JSONDecodeError:
            continue
        etype = ev.get("type", "")
        if etype == "response.output_text.delta" and isinstance(ev.get("delta"), str):
            deltas.append(ev["delta"])
        elif etype in {"response.completed", "response.done"} and isinstance(ev.get("response"), dict):
            final_obj = ev["response"]
        elif "output" in ev or "output_text" in ev:
            final_obj = ev
    text = "".join(deltas).strip() or _extract_responses_text(final_obj)
    return text, final_obj


def _messages_to_responses_payload(
    *,
    messages: list[dict[str, str]],
    model: str,
    max_tokens: int,
    stream: bool = True,
) -> dict[str, Any]:
    instructions_parts: list[str] = []
    input_items: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role", "user")
        content = str(m.get("content") or "")
        if role == "system":
            instructions_parts.append(content)
        else:
            ctype = "output_text" if role == "assistant" else "input_text"
            input_items.append({
                "role": role,
                "content": [{"type": ctype, "text": content}],
            })
    payload: dict[str, Any] = {
        "model": model,
        "input": input_items or [{"role": "user", "content": [{"type": "input_text", "text": "hello"}]}],
        "store": False,
        "stream": stream,
        "max_output_tokens": max_tokens,
    }
    if instructions_parts:
        payload["instructions"] = "\n\n".join(instructions_parts)
    return payload


class LLMClient:
    """Unified OpenAI-compatible client supporting both /v1/responses (Codex) and /v1/chat/completions."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _http_timeout(self) -> httpx.Timeout:
        sec = self.settings.llm_timeout_seconds
        read_timeout = sec if (sec and sec > 0) else None
        return httpx.Timeout(connect=30.0, read=read_timeout, write=60.0, pool=30.0)

    def estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        return round(
            (prompt_tokens / 1_000_000.0) * self.settings.llm_price_input_per_1m
            + (completion_tokens / 1_000_000.0) * self.settings.llm_price_output_per_1m,
            6,
        )

    async def probe(self, provider: dict[str, Any]) -> dict[str, Any]:
        """Connectivity check without echoing secrets."""
        api_key = (provider.get("apiKey") or "").strip()
        model = (provider.get("model") or self.settings.llm_model).strip()
        if not api_key:
            return {"ok": False, "error": "未配置 API Key（当前可使用内置离线确定性模式）。"}
        try:
            text, usage = await self.chat(
                messages=[{"role": "user", "content": "请回复OK"}],
                provider=provider,
                max_tokens=32,
            )
            return {
                "ok": True,
                "model": usage.model or model,
                "wireApi": provider.get("wireApi") or self.settings.llm_wire_api,
                "replyPreview": text[:60],
                "totalTokens": usage.total_tokens,
            }
        except Exception:
            return {"ok": False, "error": "连接失败，请检查服务地址、模型和凭据。"}

    async def _call_responses_api(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        messages: list[dict[str, str]],
        max_tokens: int,
        on_delta: DeltaCallback | None = None,
    ) -> tuple[str, TokenUsage]:
        url = _responses_url(base_url)
        payload = _messages_to_responses_payload(
            messages=messages,
            model=model,
            max_tokens=max_tokens,
            stream=True,
        )
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream, application/json",
        }
        deltas: list[str] = []
        final_obj: dict[str, Any] = {}
        raw_lines: list[str] = []

        async with httpx.AsyncClient(timeout=self._http_timeout()) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as res:
                if res.status_code >= 400:
                    raise RuntimeError(f"Responses HTTP {res.status_code}")

                ctype = (res.headers.get("content-type") or "").lower()
                if "application/json" in ctype and "text/event-stream" not in ctype:
                    body = (await res.aread()).decode("utf-8", errors="replace")
                    final_obj = json.loads(body)
                    text = _extract_responses_text(final_obj)
                    if text and on_delta is not None:
                        await on_delta(text)
                else:
                    async for raw_line in res.aiter_lines():
                        raw_lines.append(raw_line)
                        line = raw_line.strip()
                        if not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if not data_str or data_str == "[DONE]":
                            continue
                        try:
                            ev = json.loads(data_str)
                        except json.JSONDecodeError:
                            continue
                        etype = ev.get("type", "")
                        if etype == "response.output_text.delta" and isinstance(ev.get("delta"), str):
                            chunk = ev["delta"]
                            deltas.append(chunk)
                            if on_delta is not None:
                                await on_delta(chunk)
                        elif etype in {"response.completed", "response.done"} and isinstance(ev.get("response"), dict):
                            final_obj = ev["response"]
                        elif "output" in ev or "output_text" in ev:
                            final_obj = ev

                    text = "".join(deltas).strip()
                    if not text and final_obj:
                        text = _extract_responses_text(final_obj)
                        if text and on_delta is not None:
                            await on_delta(text)
                    elif not text and raw_lines:
                        text, final_obj = _parse_responses_sse("\n".join(raw_lines))
                        if text and on_delta is not None:
                            await on_delta(text)

        raw_usage = final_obj.get("usage") or {}
        pt = int(raw_usage.get("input_tokens") or raw_usage.get("prompt_tokens") or 0)
        ct = int(raw_usage.get("output_tokens") or raw_usage.get("completion_tokens") or 0)
        tt = int(raw_usage.get("total_tokens") or (pt + ct))
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("EMPTY_LLM_RESPONSE")
        usage = TokenUsage(
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=tt,
            estimated_cost_usd=self.estimate_cost(pt, ct),
            llm_calls=1,
            model=model,
        )
        return text, usage

    async def _call_chat_completions_api(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
        on_delta: DeltaCallback | None = None,
    ) -> tuple[str, TokenUsage]:
        url = _completions_url(base_url)
        use_stream = on_delta is not None
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": use_stream,
        }
        if use_stream:
            payload["stream_options"] = {"include_usage": True}

        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

        if not use_stream:
            async with httpx.AsyncClient(timeout=self._http_timeout()) as client:
                res = await client.post(url, headers=headers, json=payload)
            if res.status_code >= 400:
                raise RuntimeError(f"Chat HTTP {res.status_code}")
            data = res.json()
            text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            raw_usage = data.get("usage") or {}
        else:
            deltas: list[str] = []
            raw_usage = {}
            async with httpx.AsyncClient(timeout=self._http_timeout()) as client:
                async with client.stream("POST", url, headers=headers, json=payload) as res:
                    if res.status_code >= 400:
                        raise RuntimeError(f"Chat HTTP {res.status_code}")
                    async for raw_line in res.aiter_lines():
                        line = raw_line.strip()
                        if not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if not data_str or data_str == "[DONE]":
                            continue
                        try:
                            ev = json.loads(data_str)
                        except json.JSONDecodeError:
                            continue
                        if ev.get("usage"):
                            raw_usage = ev["usage"]
                        delta = ((ev.get("choices") or [{}])[0].get("delta") or {}).get("content")
                        if isinstance(delta, str) and delta:
                            deltas.append(delta)
                            await on_delta(delta)
            text = "".join(deltas)

        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("EMPTY_LLM_RESPONSE")
        pt = int(raw_usage.get("prompt_tokens") or 0)
        ct = int(raw_usage.get("completion_tokens") or 0)
        tt = int(raw_usage.get("total_tokens") or (pt + ct))
        usage = TokenUsage(
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=tt,
            estimated_cost_usd=self.estimate_cost(pt, ct),
            llm_calls=1,
            model=model,
        )
        return text.strip(), usage

    async def chat(
        self,
        *,
        messages: list[dict[str, str]],
        provider: dict[str, Any] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        on_delta: DeltaCallback | None = None,
    ) -> tuple[str, TokenUsage]:
        """Call OpenAI-compatible endpoint (Responses or Chat Completions) with optional live delta streaming."""
        cfg = provider or {
            "baseUrl": self.settings.llm_base_url,
            "apiKey": self.settings.llm_api_key,
            "model": self.settings.llm_model,
            "wireApi": self.settings.llm_wire_api,
        }
        api_key = (cfg.get("apiKey") or "").strip()
        model = (cfg.get("model") or self.settings.llm_model).strip()
        base_url = (cfg.get("baseUrl") or self.settings.llm_base_url).strip()
        wire_api = (cfg.get("wireApi") or self.settings.llm_wire_api or "chat").strip().lower()
        if not api_key:
            raise RuntimeError("NO_API_KEY")

        temp = self.settings.llm_temperature if temperature is None else temperature
        mtok = min(self.settings.llm_max_tokens, max_tokens or self.settings.llm_max_tokens)

        options = dict(base_url=base_url, api_key=api_key, model=model, messages=messages,
                       max_tokens=mtok, on_delta=on_delta)
        if wire_api == "responses":
            try:
                return await self._call_responses_api(**options)
            except (httpx.HTTPError, RuntimeError, ValueError, KeyError, TypeError):
                pass  # Compatibility fallback for providers supporting only Chat Completions.
        try:
            return await self._call_chat_completions_api(temperature=temp, **options)
        except httpx.TimeoutException:
            raise RuntimeError("LLM_TIMEOUT") from None
        except (httpx.HTTPError, RuntimeError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            if str(exc) == "EMPTY_LLM_RESPONSE":
                raise RuntimeError("EMPTY_LLM_RESPONSE") from None
            raise RuntimeError("模型服务暂时不可用或返回格式异常。") from None

    def synthesize_offline(
        self,
        *,
        user_text: str,
        facts: dict[str, Any],
        citations: list[CitationChunk],
        warnings: list[str],
        insufficient_evidence: bool,
        run_mode: RunMode,
        crisis_notice: str | None = None,
        everyday_advice: bool = False,
    ) -> tuple[str, TokenUsage]:
        """Deterministic grounded response builder used when LLM_API_KEY is unset."""
        parts: list[str] = []
        if crisis_notice:
            parts.append(crisis_notice)
        if "reading_question" in facts:
            parts.append(offline_reading(facts))
            return "\n\n".join(parts), TokenUsage(model="offline-divination")

        # Pure-LLM / No-Calc-Tools offline simulation stays honest about missing deterministic calculations
        if run_mode == RunMode.PURE_LLM:
            parts.append(
                "（纯大模型基线·离线演示模式：未接入排盘、黄历计算与检索。）\n\n"
                f"针对您的问题「{user_text[:80]}」，仅凭通用常识作文化概述：传统命理与黄历讲究干支五行生克及顺时而为，"
                "具体四柱、精确行星度数与当日宜忌需借助专业历表核对。"
            )
            text = "\n\n".join(parts)
            return text, TokenUsage(model="offline-baseline", llm_calls=0, total_tokens=0)

        if everyday_advice:
            text = (
                "我还不了解你的肤色、发色和穿衣场合，暂时不能准确判断哪种颜色最衬你。"
                "可以先把藏青、米白、墨绿等颜色放到脸旁，在自然光下比较哪种显精神、不显灰。"
                "告诉我穿衣场合和偏好的风格，我可以继续帮你缩小选择。"
            )
            return text, TokenUsage(model="offline-style-advice", llm_calls=0, total_tokens=0)

        if run_mode == RunMode.NO_CALC_TOOLS:
            parts.append("【说明】当前处于「去掉规则计算工具」消融配置，无法调用离线排盘与黄历计算引擎，仅展示典籍检索结果：")
            if citations and not insufficient_evidence:
                parts.append("\n".join(evidence_line(c, evidence_question(user_text, facts)) for c in select_evidence(citations)))
            else:
                parts.append("未检索到足够直接的典籍依据，且无确定性计算数据支撑，无法凭空推算四柱、星盘或黄历宜忌。")
            parts.append(BOUNDARY_DISCLAIMER)
            text = "\n\n".join(parts)
            return text, TokenUsage(model="offline-ablation-no-tools", llm_calls=0, total_tokens=0)

        if insufficient_evidence and not facts:
            parts.append("**资料不足。** 未找到能直接支持这项说法的资料。请提供具体书名、篇章或原句，方便核对。")
            if warnings:
                parts.extend(dict.fromkeys(warnings))
            parts.append(BOUNDARY_DISCLAIMER)
            return "\n\n".join(parts), TokenUsage(model="offline-deterministic")

        if facts:
            parts.append("## 计算结果")

        # 1. Bazi Natal Chart section
        bz = facts.get("bazi")
        if bz:
            b = bz["bazi"]
            dm = bz["day_master"]
            ws = bz["wangshuai_inputs"]
            lunar = bz["lunar"]
            parts.append(
                "### 八字排盘\n"
                f"公历 {bz['solar']} {bz.get('time') or '时辰未知'}，"
                f"农历 {lunar['year_ganzhi']}年{lunar['month_chinese']}{lunar['day_chinese']}，生肖属{bz['zodiac']}。\n\n"
                f"年柱 **{b['year']}** · 月柱 **{b['month']}** · 日柱 **{b['day']}** · 时柱 **{b['time'] or '未知（三柱）'}**\n\n"
                f"日主 **{dm['gan']}** 是日柱的第一个字，按五行归为{dm['wuxing']}。"
                f"月令指月柱的第二个字，这里是{ws['month_zhi']}。"
            )

        # 2. Bazi Fortune (Dayun & Liunian)
        bf = facts.get("bazi_fortune")
        if bf:
            ad = bf.get("active_dayun")
            ln = bf["liunian"]
            dy_line = " → ".join(
                f"{d['ganzhi']}({d['start_age']}–{d['end_age']}岁)" for d in bf["dayun_list"][:6]
            )
            inter = "；".join(ln["interactions_with_natal"]) if ln["interactions_with_natal"] else "与原局四柱无直接正冲伏吟"
            parts.append(
                "### 大运和流年\n"
                f"- **排运规则**：**{bf['direction']}**，**{bf['start_age_detail']}**（起运公历约 `{bf['start_solar']}`）。\n"
                f"- **前六步大运**：{dy_line}。\n"
                + (
                    f"- **当前/目标年份（{bf['target_year']}年）所处大运**：**{ad['ganzhi']}**（{ad['start_age']}–{ad['end_age']}岁，{ad['start_year']}–{ad['end_year']}年）。\n"
                    if ad
                    else f"- **目标年份（{bf['target_year']}年）**：尚处于起运前阶段。\n"
                )
                + f"- **{ln['year']} 流年干支**：**{ln['ganzhi']}**（{ln['gan_wuxing']}{ln['zhi_wuxing']}），原局引动：{inter}。"
            )

        # 3. Astrology Natal Chart
        ast = facts.get("astro")
        if ast:
            s = ast["summary"]
            hs_map = {"whole_sign": "整宫制 (Whole Sign)", "placidus": "Placidus 分宫制"}
            hs_label = hs_map.get(s.get("house_system") or "", s.get("house_system") or "")
            asc_txt = f"上升 **{s['asc_sign']}**（{hs_label}）" if s.get("asc_sign") else "上升与宫位 **缺失**（因缺少出生时刻或地点）"
            asp_txt = "；".join(
                f"{a['a_cn']}{a['aspect']}{a['b_cn']}(容许度{a['orb']}°)" for a in s["top_aspects"][:5]
            ) or "无紧相位"
            parts.append(
                "### 星盘\n"
                f"- **核心三要素**：太阳 **{s['sun_sign']}** · 月亮 **{s['moon_sign']}** · {asc_txt}。\n"
                f"- **主要本命相位**：{asp_txt}。\n"
            )

        # 4. Astrology Transit / Solar Arc
        af = facts.get("astro_fortune")
        if af:
            heavy = af.get("heavy_aspects") or af.get("top_aspects") or []
            hit_lines = [
                f"- [{h.get('weight', '轻')}] 行运{h['a_cn']} {h['aspect']} 本命{h['b_cn']}（orb {h['orb']:.2f}°）"
                for h in heavy[:6]
            ]
            parts.append(
                f"### 占星行运（目标日期 `{af['target_date']}`）\n"
                f"- {af['orb_note']}\n"
                + ("\n".join(hit_lines) if hit_lines else "- 当前目标日期未检出紧密主要行运相位。")
            )

        # 5. Tarot Draw & Correspondence
        tr = facts.get("tarot")
        if tr:
            sp = tr["spread"]
            card_lines = [
                f"- **{c['position']}** · {c['name_zh']}（{c['orientation']}）"
                for c in sp["cards"]
            ]
            parts.append(f"### 塔罗 · {sp['spread_name_zh']}\n" + "\n".join(card_lines))

        # 6. Almanac & Natal Conflict Zeri
        alm_wrap = facts.get("almanac")
        if alm_wrap:
            alm = alm_wrap["almanac"]
            asm = alm_wrap["assessment"]
            yi_str = "、".join(alm.get("yi")[:10]) or "无"
            ji_str = "、".join(alm.get("ji")[:10]) or "无"
            ausp_hours = [
                f"{h.get('shichen') or h.get('shichen_label', '')}({h.get('hour_range', '')})"
                for h in (alm.get("auspicious_hours") or [])[:4]
            ]
            conflict_lines = [f"- ⚠️ {c['detail']}" for c in asm.get("conflicts") or []]
            veto_lines = [f"- 🚫 [{v['rule']}] {v['detail']}" for v in asm.get("vetoes") or []]
            lunar_lbl = alm["lunar"].get("label") or f"{alm['lunar'].get('month_chinese', '')}{alm['lunar'].get('day_chinese', '')}"
            zhixing = alm.get("zhixing") or alm.get("jianchu") or ""
            parts.append(
                f"### 黄历择日参考（`{alm['solar']}` · 农历 {lunar_lbl}）\n"
                f"- **拟定活动**：{asm.get('activity') or '通用择日'} ｜ **按传统规则的分类**：**{asm['verdict']}**\n"
                f"- **当日宜**：{yi_str}\n"
                f"- **当日忌**：{ji_str}\n"
                f"- **建除与值神**：{zhixing}日 · {alm['tianshen']['name']}（{alm['tianshen']['type']}·{alm['tianshen']['luck']}） ｜ **冲煞**：{alm['chong']['desc']}（煞{alm['chong']['sha']}）\n"
                f"- **参考黄道吉时**：{'、'.join(ausp_hours) or '详见逐时辰表'}\n"
                + (
                    "**本命冲突与警示核查**：\n" + "\n".join(veto_lines + conflict_lines)
                    if (veto_lines or conflict_lines)
                    else "- **本命核对**："
                    + ("结合已记住的本命盘核对，当日未见明显正冲生肖或日支冲突，民俗参考偏向平稳。"
                       if asm.get("has_bazi_cross_check")
                       else "未绑定个人本命盘，仅展示通用黄历参考。")
                )
            )

        if run_mode != RunMode.NO_ONTOLOGY_RAG:
            if insufficient_evidence:
                parts.append("**资料不足。** 目前能核对上面的工具结果，无法据此推断个人经历或未来事件。")
            elif citations:
                notes = []
                if bz:
                    notes.append("日主和月令是传统历法的分类。理解这两个字时，可以先看它们在四柱中的位置。")
                if bf:
                    notes.append("大运按十年划分，流年按年划分。可以用它们整理时间线，回顾每段时期的实际变化。")
                if ast or af:
                    notes.append("星座标记天体所在的黄道分区，相位描述两个方向的夹角。这些位置不能决定一个人的性格。")
                if tr:
                    notes.append("选一张让你有感触的牌，想想它让你联想到哪件具体的事，再核对现实中的线索。")
                if alm_wrap:
                    notes.append("宜忌反映传统习俗。安排活动时，请优先核对时间、场地和参与者的实际条件。")
                if notes:
                    parts.append("## 文化解读\n" + "\n".join(f"- {line}" for line in notes))
                n_sources = max(len({c.system for c in citations}), len(set(re.findall(r"《([^》]+)》", user_text))))
                parts.append("## 资料摘录（本地整理稿）\n" + "\n".join(
                    evidence_line(c, evidence_question(user_text, facts)) for c in select_evidence(citations, n_sources)
                ))

        if warnings:
            dedup = list(dict.fromkeys(warnings))
            parts.append("### 计算条件\n" + "\n".join(f"- {w}" for w in dedup))

        parts.append(BOUNDARY_DISCLAIMER)
        text = "\n\n".join(parts)
        return text, TokenUsage(
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            estimated_cost_usd=0.0,
            llm_calls=0,
            model="offline-deterministic",
        )
