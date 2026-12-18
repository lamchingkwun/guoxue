"""Step 5 Pre-Answer Verifier: checks factual consistency, citations, and compliance.

If inconsistencies are found, returns structured VerificationIssues so the pipeline
can perform at most ONE targeted correction pass.
"""

from __future__ import annotations

import re
from typing import Any

from backend.llm.grounding import plain_excerpt
from backend.llm.divination import scenario
from backend.ontology.schemas import CitationChunk, VerificationIssue, VerificationReport

_CHUNK_ID_RE = re.compile(r"(?<![A-Za-z0-9-])((?:BZ|HL|AT)-[A-Za-z0-9]+-\d+)(?![A-Za-z0-9-])")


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
    sources = {c.chunk_id: c for c in citations}
    valid_ids = set(sources)
    verified_ids: list[str] = []
    plain = re.sub(r"[*#\s]", "", draft)
    if not plain:
        issues.append(VerificationIssue(code="empty", message="回答不能为空"))
    # Labels prevent two correctly spelled pillars or signs being swapped unnoticed.
    stems = r"[甲乙丙丁戊己庚辛壬癸]"
    pillar_pattern = stems + r"[子丑寅卯辰巳午未申酉戌亥]"
    signs = r"(?:白羊|金牛|双子|巨蟹|狮子|处女|天秤|天蝎|射手|摩羯|水瓶|双鱼)座"

    def check_label(label: str, expected: str | None, pattern: str, code: str) -> None:
        values = re.findall(label + r"(?:[为是属:：]|落于|落在|在)*(" + pattern + ")", plain)
        if any(v != expected for v in values):
            issues.append(VerificationIssue(code=code, message=f"{label}与本轮计算不符",
                                            expected=expected or "未知", found="、".join(values)))


    # 1. Verify Bazi four pillars & Day Master
    bz = facts.get("bazi")
    if bz:
        pillars = bz["bazi"]
        for label, key in (("年柱", "year"), ("月柱", "month"), ("日柱", "day"), ("时柱", "time")):
            val = pillars.get(key)
            if not val:
                continue
            checked += 1
            check_label(label, val, pillar_pattern, f"bazi_wrong_{key}")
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
        check_label("日主", dm_gan, stems, "bazi_wrong_day_master")
        if dm_gan not in draft:
            issues.append(
                VerificationIssue(
                    code="bazi_missing_day_master",
                    message="回答未准确标明日主天干",
                    expected=dm_gan,
                )
            )
        if not bz.get("has_time") and re.search(r"时柱[为是：:]*" + pillar_pattern, plain):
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
                check_label(label[:2] + "(?:星座)?", val, signs, f"astro_wrong_{key}")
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
            check_label("上升(?:星座)?", s["asc_sign"], signs, "astro_wrong_asc")
            if s["asc_sign"] not in draft:
                issues.append(
                    VerificationIssue(
                        code="astro_missing_asc",
                        message="回答未包含已算出的上升星座",
                        expected=s["asc_sign"],
                    )
                )
        elif not s.get("has_houses"):
            if re.search(r"上升(?:星座)?(?:落于|落在|[是为在：:])*" + signs, plain):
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
            if verdict not in draft:
                issues.append(
                    VerificationIssue(
                        code="almanac_missing_verdict",
                        message="黄历回答缺少明确的综合倾向档位",
                        expected=verdict,
                    )
                )

    if "reading_question" in facts:
        # A source ID can be correct while the draw, orientation or topic is wrong.
        question = facts["reading_question"]
        topic = scenario(question)[0]
        checked += 1
        if topics := facts.get("advice_topics"):
            anchors = {
                "investment": "估值|价格|股|现金流|买入|成本|仓位|收益|基金|理财|本金|投资|交易|风险",
                "medical": "症状|药|医生|检查|就诊|复诊|医院|病|医疗|治疗",
                "legal": "证据|合同|法律|律师|仲裁|诉讼|法院|条款|纠纷|法域",
            }
            subject = plain.split("免责声明", 1)[0]
            off_topic = any(not re.search(anchors[t], subject) for t in topics)
        else:
            off_topic = topic and not re.search(topic, plain)
        if off_topic:
            issues.append(VerificationIssue(code="reading_off_topic", message="请直接回答所问之事，联系具体场景给出行动建议。"))
        if tr := facts.get("tarot"):
            for card in tr["spread"]["cards"]:
                name, direction = card["name_zh"], card["orientation"]
                checked += 1
                found = re.findall(re.escape(name) + r"[牌（(·:：-]*(正位|逆位)", plain)
                if not found or set(found) != {direction}:
                    issues.append(VerificationIssue(code="reading_wrong_card", message="逐张注明牌名和正确方向",
                                                    expected=f"{name}（{direction}）"))
        if lot := facts.get("oracle"):
            checked += 1
            if not any(s in plain for s in (lot["theme"], lot["quote"][:3], lot["source"].strip("《》").split("·")[-1])):
                issues.append(VerificationIssue(code="reading_wrong_lot", message="请围绕原签解释，保留签文主题", expected=lot["theme"]))
        if mh := facts.get("meihua"):
            expected = [mh[k]["name"] for k in ("ben_gua", "hu_gua", "bian_gua")]
            expected.extend(mh["ti_yong"][k]["relation"] for k in ("ben", "bian"))
            checked += len(expected) + 1
            if any(s not in plain for s in expected) or f"{mh['moving_yao']}爻" not in plain:
                issues.append(VerificationIssue(code="reading_wrong_cast", message="核对三卦的完整卦名、动爻（阿拉伯数字）和体用关系"))
        if re.search(r"(?:一定|必定|肯定|保证|注定|必然|百分之百|100%).{0,5}(?:赢|输|获奖|落选|成功|失败|通过|晋级|录取|淘汰|复合)", plain):
            issues.append(VerificationIssue(code="deterministic_prediction", message="不可把象征解读当成确定结果。"))

    # 5. Verify IDs AND attributed short quotations. An ID alone never proves the claim.
    cited_ids = list(dict.fromkeys(_CHUNK_ID_RE.findall(draft)))
    for cid in cited_ids:
        checked += 1
        source = sources.get(cid)
        if not source:
            issues.append(VerificationIssue(
                code="citation_fabricated", message="引用编号不在本轮资料中", found=cid,
                expected=", ".join(sorted(valid_ids)) or "无"))
            continue
        supported = True
        for line in draft.splitlines():
            if cid not in line:
                continue
            prefix = line.split(cid, 1)[0]
            quotes = re.findall(r"“([^”]+)”", prefix)
            titles = re.findall(r"《([^》]+)》", prefix.split("“", 1)[0])
            if titles and any(t not in source.book and t not in source.chapter for t in titles):
                supported = False
                issues.append(VerificationIssue(code="citation_wrong_book", message="书名和编号不匹配",
                                                expected=source.book, found=cid))
            if not quotes or not any(len(plain_excerpt(q)) >= 4 and plain_excerpt(q) in plain_excerpt(source.excerpt)
                                     for q in quotes):
                supported = False
                issues.append(VerificationIssue(code="citation_unsupported",
                    message="请在编号前同一行用中文双引号标明对应片段中的连续短句", found=cid))
        if supported:
            verified_ids.append(cid)
    if citations and not insufficient_evidence and not cited_ids:
        issues.append(VerificationIssue(code="citation_missing", message="缺少可核对的资料编号与摘录",
                                        expected=", ".join(sorted(valid_ids)[:3])))
    if re.search(r"(?:你|您|命中|今年|明年).{0,12}(?:注定|一定会|必然会|百分之百).{0,12}(?:破财|离婚|发财|患病|死亡|失业|暴富|复合|中奖|升职)", plain):
        issues.append(VerificationIssue(code="deterministic_prediction", message="不能从象征解读断定现实事件。"))

    # 6. Insufficient sources must be acknowledged even when calculations succeeded.
    if insufficient_evidence:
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
        verified_citations=verified_ids,
    )
