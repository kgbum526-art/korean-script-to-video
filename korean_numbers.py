from __future__ import annotations

import re

_DIGITS = ("영", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구")
_SMALL_UNITS = ((1000, "천"), (100, "백"), (10, "십"))
_LARGE_UNITS = ("", "만", "억", "조")
_NUMBER = re.compile(r"(?<![A-Za-z0-9])([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.([0-9]+))?")
_RATIO = re.compile(r"\b[0-9]+:[0-9]+\b")


def _under_10000(value: int) -> str:
    if value == 0:
        return ""
    parts: list[str] = []
    for unit, label in _SMALL_UNITS:
        digit, value = divmod(value, unit)
        if digit:
            parts.append(("" if digit == 1 else _DIGITS[digit]) + label)
    if value:
        parts.append(_DIGITS[value])
    return "".join(parts)


def integer_to_korean(value: int) -> str:
    if value == 0:
        return "영"
    if value < 0:
        return "마이너스 " + integer_to_korean(-value)
    groups: list[str] = []
    index = 0
    while value:
        group = value % 10_000
        value //= 10_000
        if group:
            if index >= len(_LARGE_UNITS):
                return str(value * 10_000 + group)
            groups.append(_under_10000(group) + _LARGE_UNITS[index])
        index += 1
    return "".join(reversed(groups))


def spell_korean_numbers(text: str) -> str:
    """Spell Arabic numerals as Korean words for voice and prompt text."""
    protected: list[tuple[str, str]] = []

    def stash_ratio(match: re.Match[str]) -> str:
        marker = f"__RATIO_KEEP_{chr(65 + len(protected))}__"
        protected.append((marker, match.group(0)))
        return marker

    text = _RATIO.sub(stash_ratio, text)

    def replace(match: re.Match[str]) -> str:
        raw = match.group(1).replace(",", "")
        whole = integer_to_korean(int(raw))
        fraction = match.group(2)
        if fraction:
            whole += " 점 " + "".join(_DIGITS[int(digit)] for digit in fraction)

        end = match.end()
        next_char = text[end] if end < len(text) else ""
        previous_char = text[match.start() - 1] if match.start() else ""
        if next_char and "가" <= next_char <= "힣":
            whole += " "
        if previous_char == "제":
            whole = " " + whole
        return whole

    text = _NUMBER.sub(replace, text)
    for marker, ratio in protected:
        text = text.replace(marker, ratio)
    return text
