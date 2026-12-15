"""Run after installing the local package with python -m pip install ."""

from pathlib import Path

from suanmin import KnowledgeBase, almanac, bazi, search, ziwei

print(bazi("2000-01-01", "12:00")["bazi"])
print(almanac("2026-04-05")["lunar"]["label"])
print(ziwei("2000-01-01", "12:00")["bureau"])

hit = search("立春", limit=1)["chunks"][0]
print(hit["chunk_id"], hit["source_file"], hit["line"])

notes = KnowledgeBase(Path(__file__).with_name("knowledge"))
print(notes.search("立春")["chunks"][0]["excerpt"])
