"""Row-level lookup for structured tables and explicitly named rules."""
from __future__ import annotations

import re


def matching_entry(question: str, chapter: str, excerpt: str) -> tuple[str, str] | None:
    """Return a display label and an exact substring from a matching entry."""
    if "关键词" in excerpt and ("正位" in question or "逆位" in question or "座" in question):
        rows = [[cell.strip() for cell in line.strip().strip("|").split("|")]
                for line in excerpt.splitlines() if line.startswith("|")]
        if not rows:
            return None
        header = rows[0]
        if "中文名" in header and ("逆位" in question or "正位" in question):
            orientation = "逆位" if "逆位" in question else "正位"
            field = orientation + "关键词"
            if field in header:
                for cells in rows[2:]:
                    if len(cells) != len(header):
                        continue
                    name = cells[header.index("中文名")]
                    if name and name in question:
                        return name + " " + orientation, cells[header.index(field)]
        if "核心关键词" in header and "星座" in header and re.search("性格|特点|关键词|象征", question):
            for cells in rows[2:]:
                if len(cells) == len(header) and cells[0] + "座" in question:
                    return cells[0] + "座的常见象征", cells[header.index("核心关键词")]
    if "起卦" in question and "年月日时起卦" in chapter and "动爻" in excerpt and "年月日为上卦，年月日加时总数为下卦，又以年月日时总数取爻" in excerpt:
        return "按年月日时起卦", "年月日为上卦，年月日加时总数为下卦，又以年月日时总数取爻"
    if "四化" in question and "四化总表" in chapter and "化禄、化权、化科、化忌" in excerpt:
        return "四化是四种传统分类", "化禄、化权、化科、化忌"
    if "藏干" in question and "地支藏干表" in chapter and "地支 | 本气 | 中气 | 余气" in excerpt:
        return "藏干是传统表格中每个地支对应的天干，表内按本气、中气、余气排列", "地支 | 本气 | 中气 | 余气"
    if "调候" in question and "调候" in chapter:
        pair = re.search(r"([甲乙丙丁戊己庚辛壬癸][木火土金水])(?:生于|\s*)?([子丑寅卯辰巳午未申酉戌亥]月)", question)
        if pair:
            key = f"{pair[1]}生于{pair[2]}"
            for row in excerpt.splitlines():
                if key in row:
                    return key + "的调候条目", row.strip("- ")
    return None
