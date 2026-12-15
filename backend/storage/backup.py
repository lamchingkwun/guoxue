"""Validate portable snapshots before a transaction changes the local archive."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, ValidationError, model_validator

from backend.tools.bazi_tool import lunar_to_solar


RecordId = Annotated[str, Field(min_length=1, max_length=160, pattern=r"^[^/\s?#]+$")]


class ProfileInput(BaseModel):
    id: RecordId | None = None
    name: str = Field(min_length=1, max_length=40)
    relation_tag: str = Field(default="自己", max_length=20)
    is_primary: bool = False
    calendar: Literal["solar", "lunar"] = "solar"
    birth_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    is_leap_month: bool = False
    birth_time: str | None = Field(default=None, pattern=r"^(([01]?\d|2[0-3]):[0-5]\d)?$")
    gender: str | None = Field(default=None, max_length=10)
    birth_place: str | None = Field(default=None, max_length=160)
    use_true_solar_time: bool = False
    late_zi_mode: Literal["same_day", "next_day"] = "same_day"
    dst_adjust: bool = False
    notes: str = Field(default="", max_length=300)

    @model_validator(mode="after")
    def check_date(self) -> "ProfileInput":
        year, month, day = map(int, self.birth_date.split("-"))
        if not 1900 <= year <= 2100:
            raise ValueError("档案仅支持 1900–2100 年。")
        if self.calendar == "solar":
            if self.is_leap_month:
                raise ValueError("公历日期不能标记为闰月。")
            date(year, month, day)
        else:
            lunar_to_solar(year, month, day, self.is_leap_month)
        return self


class _Profile(ProfileInput):
    id: RecordId
    created_at: str | None = None
    updated_at: str | None = None
    bazi_summary: str | None = None
    astro_summary: str | None = None
    ziwei_summary: str | None = None


class _Message(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: RecordId
    role: Literal["user", "assistant", "system", "tool"]
    text: str = Field(validation_alias=AliasChoices("text", "content"))
    bookmarked: bool = False


class Conversation(BaseModel):
    id: RecordId
    title: str = Field(default="新对话", max_length=80)
    persona: str = Field(default="companion", max_length=64)
    messages: list[_Message]
    sessionSummary: dict[str, Any] | None = None
    createdAt: str | None = None
    updatedAt: str | int | float | None = None


class _Report(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: RecordId
    title: str = Field(min_length=1)
    target_year: int | None = Field(default=None, ge=1, le=9999)
    created_at: str | None = None


class _Mood(BaseModel):
    id: RecordId
    target_date: date
    mood: Literal["great", "steady", "tense"]
    note: str = ""
    ten_god: str | None = None
    profile_label: str | None = None
    created_at: str | None = None


class _Backup(BaseModel):
    format_name: Literal["suanmin_v2_backup"] = Field(alias="schema")
    profiles: list[_Profile] = Field(default_factory=list)
    conversations: list[Conversation] = Field(default_factory=list)
    reports: list[_Report] = Field(default_factory=list)
    moods: list[_Mood] = Field(default_factory=list)


def validate_backup(data: dict[str, Any]) -> dict[str, Any]:
    try:
        parsed = _Backup.model_validate(data)
    except ValidationError as exc:
        raise ValueError("备份格式不正确，请选择本应用导出的完整 JSON 备份。") from exc
    for rows in (parsed.profiles, parsed.conversations, parsed.reports, parsed.moods):
        if len(rows) != len({item.id for item in rows}):
            raise ValueError("备份含有重复记录编号，未导入。")
    if sum(p.is_primary for p in parsed.profiles) > 1:
        raise ValueError("备份中只能有一个主档案。")
    return {
        key: [item.model_dump(mode="json", exclude_unset=True) for item in getattr(parsed, key)]
        for key in ("profiles", "conversations", "reports", "moods")
    }
