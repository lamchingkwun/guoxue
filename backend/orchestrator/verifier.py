"""Step 5 Pre-Answer Verifier: checks factual consistency, citations, and compliance.

If inconsistencies are found, returns structured VerificationIssues so the pipeline
can perform at most ONE targeted correction pass.
"""

from __future__ import annotations

import re
from typing import Any

from backend.ontology.schemas import CitationChunk, VerificationIssue, VerificationReport

_CHUNK_ID_RE = re.compile(r"\b((?:BZ|HL|AT)-[A-Z0-9]{3,6}-\d{3})\b")


def verify_draft_reply(
    *,
    draft: str,
    facts: dict[str, Any],
    citations: list[CitationChunk],
    insufficient_evidence: bool,
    warnings: list[str],
) -> VerificationReport:
    """Programmatically verify Bazi pillars, Astro signs, Almanac facts, and citation IDs."""
    issues: list[VerificationIssue] = []
    checked = 0
    valid_ids = {c.chunk_id for c in citations}

    # 1. Verify Bazi four pillars & Day Master
    bz = facts.get("bazi")
    if bz:
        pillars = bz["bazi"]
        for label, key in (("年柱", "year"), ("月柱", "month"), ("日柱", "day"), ("时柱", "time")):
            val = pillars.get(key)
            if not val:
                continue
            checked += 1
            if val not in draft:
                issues.append(
                    VerificationIssue(
                        code=f"bazi_missing_{key}",
                        message=f"回答遗漏或篡改了确定性{label}干支",
                        expected=val,
                    )
                )
        dm_gan = bz["day_master"]["gan"]
        checked += 1
        if dm_gan not in draft:
            issues.append(
                VerificationIssue(
                    code="bazi_missing_day_master",
                    message="回答未准确标明日主天干",
                    expected=dm_gan,
                )
            )
        if not bz.get("has_time") and re.search(r"时柱[：:\s]*[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", draft):
            issues.append(
                VerificationIssue(
                    code="bazi_hallucinated_time_pillar",
                    message="未提供出生时辰但草稿疑似编造了时柱干支",
                    expected="时柱未知/三柱",
                )
            )

    # 2. Verify Bazi Fortune (Dayun & Liunian)
    bf = facts.get("bazi_fortune")
    if bf:
        ln_gz = bf["liunian"]["ganzhi"]
        checked += 1
        if ln_gz not in draft:
            issues.append(
                VerificationIssue(
                    code="fortune_missing_liunian",
                    message="回答缺少确定性流年干支",
                    expected=ln_gz,
                )
            )
        ad = bf.get("active_dayun")
        if ad:
            checked += 1
            if ad["ganzhi"] not in draft:
                issues.append(
                    VerificationIssue(
                        code="fortune_missing_active_dayun",
                        message="回答缺少当前/目标年份所处大运干支",
                        expected=ad["ganzhi"],
                    )
                )

    # 3. Verify Astrology Sun/Moon/ASC
    ast = facts.get("astro")
    if ast:
        s = ast["summary"]
        for label, key in (("太阳星座", "sun_sign"), ("月亮星座", "moon_sign")):
            val = s.get(key)
            if val:
                checked += 1
                if val not in draft:
                    issues.append(
                        VerificationIssue(
                            code=f"astro_missing_{key}",
                            message=f"回答未准确包含{label}",
                            expected=val,
                        )
                    )
        if s.get("has_houses") and s.get("asc_sign"):
            checked += 1
            if s["asc_sign"] not in draft:
                issues.append(
                    VerificationIssue(
                        code="astro_missing_asc",
                        message="回答未包含已算出的上升星座",
                        expected=s["asc_sign"],
                    )
                )
        elif not s.get("has_houses"):
            if re.search(r"上升(?:星座)?(?:落于|在|为)[白羊金牛双子巨蟹狮子处女天秤天蝎射手摩羯水瓶双鱼]座", draft):
                issues.append(
                    VerificationIssue(
                        code="astro_hallucinated_asc",
                        message="缺少出生时刻或地点时不得编造上升星座",
                        expected="宫位/上升缺失",
                    )
                )

    # 4. Verify Almanac key facts & conflict integrity
    alm_wrap = facts.get("almanac")
    if alm_wrap:
        alm = alm_wrap["almanac"]
        asm = alm_wrap["assessment"]
        chong_z = (alm.get("chong") or {}).get("zodiac")
        if chong_z:
            checked += 1
            if chong_z not in draft:
                issues.append(
                    VerificationIssue(
                        code="almanac_missing_chong",
                        message="黄历回答遗漏冲煞生肖信息",
                        expected=f"冲{chong_z}",
                    )
                )
        verdict = asm.get("verdict")
        if verdict:
            checked += 1
            if verdict not in draft and verdict[:1] not in draft:
                issues.append(
                    VerificationIssue(
                        code="almanac_missing_verdict",
                        message="黄历回答缺少明确的综合倾向档位",
                        expected=verdict,
                    )
                )

    # 5. Verify Citation Provenance (no fabricated chunk IDs)
    cited_ids = list(dict.fromkeys(_CHUNK_ID_RE.findall(draft)))
    for cid in cited_ids:
        checked += 1
        if cid not in valid_ids:
            issues.append(
                VerificationIssue(
                    code="citation_fabricated",
                    message=f"引用了未在本次检索结果中出现的出处编号 {cid}",
                    found=cid,
                    expected=", ".join(sorted(valid_ids)) or "无",
                )
            )
    if citations and not insufficient_evidence and not cited_ids:
        # Check if at least one book title was cited
        books = {c.book for c in citations}
        if not any(b.strip("《》") in draft for b in books):
            issues.append(
                VerificationIssue(
                    code="citation_missing",
                    message="本次已检索到典籍出处，但回答中未标明任何书目或 chunk_id 出处",
                    expected=", ".join(sorted(valid_ids)[:3]),
                )
            )

    # 6. Check insufficient evidence honesty
    if insufficient_evidence and not any(
        facts.get(k) for k in ("bazi", "astro", "bazi_fortune", "astro_fortune", "almanac", "tarot")
    ):
        if not re.search(r"(资料不足|依据不足|未检索到|暂无.*依据|不在.*范围)", draft):
            issues.append(
                VerificationIssue(
                    code="insufficient_evidence_unacknowledged",
                    message="检索判定资料不足，但回答未如实说明依据不足",
                    expected="明确说明资料不足",
                )
            )

    # 7. Check cultural disclaimer presence
    if not re.search(r"(文化|民俗|自我反思|非科学预测|仅供参考)", draft):
        issues.append(
            VerificationIssue(
                code="disclaimer_missing",
                severity="warning",
                message="缺少民俗文化参考与非科学预测边界声明",
                expected="文化参考与边界声明",
            )
        )

    has_error = any(i.severity == "error" for i in issues)
    return VerificationReport(
        passed=not has_error,
        retried=False,
        issues=issues,
        checked_facts=checked,
        verified_citations=[cid for cid in cited_ids if cid in valid_ids],
    )
