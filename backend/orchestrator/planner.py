"""Step 2 Ontology Planner: determines dependency order, natal pre-fill, and parallel tools."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from backend.ontology.rules import merge_profile
from backend.ontology.schemas import (
    BirthProfile,
    KnowledgeSystem,
    MockWriteType,
    ParsedRequest,
    SessionState,
    TaskIntent,
)


@dataclass
class ExecutionPlan:
    effective_profile: BirthProfile | None = None
    reuse_bazi: bool = False
    reuse_astro: bool = False
    stage1_natal_tools: list[str] = field(default_factory=list)  # run first in parallel
    stage2_derived_tools: list[str] = field(default_factory=list)  # depend on natal charts
    rag_systems: list[KnowledgeSystem] = field(default_factory=list)
    planned_writes: list[MockWriteType] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def build_execution_plan(req: ParsedRequest, session: SessionState) -> ExecutionPlan:
    """Enforce ontology operational order: Natal Chart -> Fortune/Transit -> Chart-Aware Zeri."""
    plan = ExecutionPlan()
    merged = merge_profile(session.profile, req.profile_patch)
    plan.effective_profile = merged

    profile_changed = bool(
        req.profile_patch
        and req.profile_patch.birth_date
        and (
            session.profile is None
            or session.profile.birth_date != req.profile_patch.birth_date
            or (req.profile_patch.birth_time and req.profile_patch.birth_time != session.profile.birth_time)
            or (req.profile_patch.birth_place and req.profile_patch.birth_place != session.profile.birth_place)
            or (req.profile_patch.calendar != session.profile.calendar)
        )
    )

    has_existing_bazi = session.bazi_chart is not None and not profile_changed
    has_existing_astro = session.astro_chart is not None and not profile_changed

    # Determine Stage 1 (Natal charts)
    needs_bazi_natal = TaskIntent.BAZI_NATAL in req.intents
    needs_bazi_fortune = TaskIntent.BAZI_FORTUNE in req.intents
    needs_astro_natal = TaskIntent.ASTRO_NATAL in req.intents
    needs_astro_transit = TaskIntent.ASTRO_TRANSIT in req.intents
    needs_almanac = TaskIntent.ALMANAC_ZERI in req.intents
    needs_tarot = TaskIntent.TAROT_DRAW in req.intents

    if needs_bazi_natal:
        if has_existing_bazi and not req.profile_patch:
            plan.reuse_bazi = True
            plan.notes.append("沿用当前会话已核验八字本命盘")
        elif merged and merged.birth_date:
            plan.stage1_natal_tools.append("calc_bazi")

    if needs_bazi_fortune:
        if has_existing_bazi:
            plan.reuse_bazi = True
            plan.notes.append("沿用已有八字本命盘推算大运流年")
        elif merged and merged.birth_date:
            if "calc_bazi" not in plan.stage1_natal_tools:
                plan.stage1_natal_tools.append("calc_bazi")
                plan.notes.append("满足「先本命盘后行运」规则：自动前置补排八字本命盘")
        plan.stage2_derived_tools.append("calc_bazi_fortune")

    if needs_astro_natal:
        if has_existing_astro and not req.profile_patch:
            plan.reuse_astro = True
            plan.notes.append("沿用当前会话已核验占星本命盘")
        elif merged and merged.birth_date:
            plan.stage1_natal_tools.append("calc_astrology")

    if needs_astro_transit:
        if has_existing_astro:
            plan.reuse_astro = True
            plan.notes.append("沿用已有占星本命盘推演行运")
        elif merged and merged.birth_date:
            if "calc_astrology" not in plan.stage1_natal_tools:
                plan.stage1_natal_tools.append("calc_astrology")
                plan.notes.append("满足「先本命盘后行运」规则：自动前置补排占星本命盘")
        plan.stage2_derived_tools.append("calc_astro_fortune")

    if needs_almanac:
        # If birth_date newly provided with almanac request, pre-compute bazi first for conflict check
        if not has_existing_bazi and merged and merged.birth_date and "calc_bazi" not in plan.stage1_natal_tools:
            plan.stage1_natal_tools.append("calc_bazi")
            plan.notes.append("自动前置补排八字以核查黄历与本命冲突")
        elif has_existing_bazi:
            plan.reuse_bazi = True
            plan.notes.append("沿用上轮八字本命盘核查黄历冲煞与喜忌冲突")
        plan.stage2_derived_tools.append("query_almanac")

    if needs_tarot:
        if has_existing_astro:
            plan.reuse_astro = True
            plan.notes.append("沿用已有占星本命盘进行黄金黎明牌↔盘共鸣对照")
        elif merged and merged.birth_date and "calc_astrology" not in plan.stage1_natal_tools:
            plan.stage1_natal_tools.append("calc_astrology")
            plan.notes.append("自动补排占星本命盘以连接塔罗对应桥")
        plan.stage2_derived_tools.append("draw_tarot")

    plan.rag_systems = list(req.systems)
    plan.planned_writes = list(req.write_intents)
    if plan.planned_writes:
        plan.notes.append("已为您准备保存确认项，待确认后存入模拟档案")

    return plan
