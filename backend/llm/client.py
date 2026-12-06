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
        except Exception as exc:
            return {"ok": False, "error": f"连接失败：{exc}"}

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
                    body = (await res.aread()).decode("utf-8", errors="replace")
                    raise RuntimeError(f"Responses HTTP {res.status_code}: {body[:300]}")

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
        if not text.strip():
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
                raise RuntimeError(f"Chat HTTP {res.status_code}: {res.text[:300]}")
            data = res.json()
            text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            raw_usage = data.get("usage") or {}
        else:
            deltas: list[str] = []
            raw_usage = {}
            async with httpx.AsyncClient(timeout=self._http_timeout()) as client:
                async with client.stream("POST", url, headers=headers, json=payload) as res:
                    if res.status_code >= 400:
                        body = (await res.aread()).decode("utf-8", errors="replace")
                        raise RuntimeError(f"Chat HTTP {res.status_code}: {body[:300]}")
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

        if not text.strip():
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
        mtok = self.settings.llm_max_tokens if max_tokens is None else max_tokens

        if wire_api == "responses":
            try:
                return await self._call_responses_api(
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    messages=messages,
                    max_tokens=mtok,
                    on_delta=on_delta,
                )
            except Exception as resp_err:
                try:
                    return await self._call_chat_completions_api(
                        base_url=base_url,
                        api_key=api_key,
                        model=model,
                        messages=messages,
                        temperature=temp,
                        max_tokens=mtok,
                        on_delta=on_delta,
                    )
                except Exception:
                    raise resp_err

        return await self._call_chat_completions_api(
            base_url=base_url,
            api_key=api_key,
            model=model,
            messages=messages,
            temperature=temp,
            max_tokens=mtok,
            on_delta=on_delta,
        )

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
    ) -> tuple[str, TokenUsage]:
        """Deterministic grounded response builder used when LLM_API_KEY is unset."""
        parts: list[str] = []
        if crisis_notice:
            parts.append(crisis_notice)

        # Pure-LLM / No-Calc-Tools offline simulation stays honest about missing deterministic calculations
        if run_mode == RunMode.PURE_LLM:
            parts.append(
                "（纯大模型基线·离线演示模式：未接入确定性排盘/黄历计算工具、领域本体护栏与混合典籍检索。）\n\n"
                f"针对您的问题「{user_text[:80]}」，仅凭通用常识作文化概述：传统命理与黄历讲究干支五行生克及顺时而为，"
                "具体四柱、精确行星度数与当日宜忌需借助专业历表核对。"
            )
            text = "\n\n".join(parts)
            return text, TokenUsage(model="offline-baseline", llm_calls=1, total_tokens=len(text))

        if run_mode == RunMode.NO_CALC_TOOLS:
            parts.append("【说明】当前处于「去掉规则计算工具」消融配置，无法调用离线排盘与黄历计算引擎，仅展示典籍检索结果：")
            if citations and not insufficient_evidence:
                for c in citations[:3]:
                    parts.append(f"- 依据 {c.book}（{c.chapter}）[`{c.chunk_id}`]：{c.excerpt[:180]}……")
            else:
                parts.append("未检索到足够直接的典籍依据，且无确定性计算数据支撑，无法凭空推算四柱、星盘或黄历宜忌。")
            parts.append(BOUNDARY_DISCLAIMER)
            text = "\n\n".join(parts)
            return text, TokenUsage(model="offline-ablation-no-tools", llm_calls=1, total_tokens=len(text))

        if insufficient_evidence and not any(
            facts.get(k) for k in ("bazi", "astro", "bazi_fortune", "astro_fortune", "almanac", "tarot")
        ):
            parts.append(
                "经按所属体系检索本系统领域知识库，**当前未能检索到足够可靠且可直接定位的典籍依据**，"
                "为避免无根据臆断或跨体系附会，本助手如实说明资料不足，暂不给出该问题的定性论断。\n\n"
                "建议您补充具体历法生辰、目标日期，或围绕本系统覆盖的**四柱八字（九部经典）、西洋占星与塔罗、黄历择日**三大体系提问。"
            )
            parts.append(BOUNDARY_DISCLAIMER)
            text = "\n\n".join(parts)
            return text, TokenUsage(model="offline-deterministic", llm_calls=1, total_tokens=len(text))

        # 1. Bazi Natal Chart section
        bz = facts.get("bazi")
        if bz:
            b = bz["bazi"]
            dm = bz["day_master"]
            ws = bz["wangshuai_inputs"]
            lunar = bz["lunar"]
            p = bz["pillars"]
            parts.append(
                "### 一、八字本命盘（确定性历法计算）\n"
                f"- **生辰核对**：公历 `{bz['solar']}` {bz.get('time') or '（时辰未知）'} ｜ "
                f"农历 `{lunar['year_ganzhi']}年 {lunar['month_chinese']}{lunar['day_chinese']}` ｜ 属 **{bz['zodiac']}**"
                + (f" ｜ 出生地：{bz['birth_place']}" if bz.get("birth_place") else "")
                + "\n"
                f"- **四柱排盘**：年柱 **{b['year']}** · 月柱 **{b['month']}** · 日柱 **{b['day']}** · 时柱 **{b['time'] or '未知（三柱）'}**\n"
                f"- **日主与月令**：日主 **{dm['gan']}（{dm['yinyang']}{dm['wuxing']}）**，月令 **{ws['month_zhi']}月**（当旺五行：{ws['month_wang_wuxing']}，日主{'得令' if ws['de_ling'] else '不得令'}，月令对日主：{ws['month_to_day_master']}）。\n"
                f"- **十神与纳音**：年干{p['year']['shishen_gan']}（{p['year']['nayin']}）、月干{p['month']['shishen_gan']}（{p['month']['nayin']}）、日主（{p['day']['nayin']}）"
                + (f"、时干{p['time']['shishen_gan']}（{p['time']['nayin']}）" if p.get("time") else "")
                + f"；本命纳音 **{bz['benming_nayin']}**，日柱旬空 `{bz['xun_kong']}`。\n"
                f"- **五行力量分布（加权）**："
                + "、".join(f"{k}={v}" for k, v in ws["wuxing_strength"].items())
                + "。\n"
                f"- **主要神煞**：驿马在 `{bz['shensha']['yima']['zhi']}`（命中{'见' if bz['shensha']['yima']['present'] else '未见'}）；"
                f"天乙贵人在 `{'/'.join(bz['shensha']['tianyi']['zhi'])}`（命中见：{'、'.join(bz['shensha']['tianyi']['present']) or '无'}）。"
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
                "### 二、八字大运与流年推演\n"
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
                "### 三、西洋占星本命盘（离线星历计算）\n"
                f"- **核心三要素**：太阳 **{s['sun_sign']}** · 月亮 **{s['moon_sign']}** · {asc_txt}。\n"
                f"- **主要本命相位**：{asp_txt}。\n"
                "- **文化视角**：太阳象征核心自我与目标取向，月亮反映情绪安全感，主要相位体现性格张力与事业协作风格。"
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
                f"### 四、占星行运推演（目标日期 `{af['target_date']}`）\n"
                f"- {af['orb_note']}\n"
                + ("\n".join(hit_lines) if hit_lines else "- 当前目标日期未检出紧密主要行运相位，整体走势平稳。")
            )

        # 5. Tarot Draw & Correspondence
        tr = facts.get("tarot")
        if tr:
            sp = tr["spread"]
            link = tr["correspondence"]
            card_lines = [
                f"- **{c['position']}位**：{c['name_zh']}（{c['orientation']}）—— {c['position_question']}"
                for c in sp["cards"]
            ]
            parts.append(
                f"### 五、塔罗牌阵与占星对应（牌阵：{sp['spread_name_zh']} ｜ seed：`{tr['seed']}`）\n"
                + "\n".join(card_lines)
                + f"\n- **黄金黎明牌↔盘共鸣数**：`{link.get('resonance_count', 0)}`（{link.get('resonance_note', '')}）。"
                + "\n- 注：塔罗洗牌由伪随机 seed 决定，换个 seed 即为另一副牌，仅作自我反思镜映。"
            )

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
                f"- **拟定活动**：{asm.get('activity') or '通用择日'} ｜ **综合民俗倾向**：**{asm['verdict']}**\n"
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

        # Cross-system divergence note if >=2 systems present
        present_systems = [
            name for name, k in (("八字命理", "bazi"), ("西洋占星", "astro"), ("黄历择日", "almanac"), ("塔罗象征", "tarot"))
            if facts.get(k)
        ]
        if len(present_systems) >= 2:
            parts.append(
                "### 体系对照与分歧说明\n"
                f"本次同时参考了 **{' + '.join(present_systems)}**。不同术数体系底层历法与象征模型各异"
                "（如八字以节气干支五行调候为核心，西洋占星以回归黄道行星相位为核心，黄历以传统通书神煞宜忌为核心），"
                "若各体系侧重不同或结论出现张力，应**并列呈现、互不强行调和**，供多角度自我反思。"
            )

        # Grounded citations section (verifiable chunk_ids)
        if run_mode != RunMode.NO_ONTOLOGY_RAG:
            if citations and not insufficient_evidence:
                cit_lines = ["### 典籍与规则出处（可定位核验）"]
                for i, c in enumerate(citations[:5], 1):
                    snippet = c.excerpt.replace("\n", " ").strip()[:150]
                    cit_lines.append(f"{i}. **{c.book}** · {c.chapter} [`{c.chunk_id}`]：{snippet}……")
                parts.append("\n".join(cit_lines))
            elif insufficient_evidence:
                parts.append("【资料说明】知识库中未检索到与本问题高度直接对应的专门典籍条文，以上仅呈现确定性计算事实，不作无依据引申。")

        if warnings:
            dedup = list(dict.fromkeys(warnings))
            parts.append("### 降级与核验提示\n" + "\n".join(f"- {w}" for w in dedup))

        parts.append(BOUNDARY_DISCLAIMER)
        text = "\n\n".join(parts)
        return text, TokenUsage(
            prompt_tokens=0,
            completion_tokens=len(text),
            total_tokens=len(text),
            estimated_cost_usd=0.0,
            llm_calls=1,
            model="offline-deterministic",
        )
