import re

_NON_DIGITS = re.compile(r"\D+")


def phone_digits(value: str) -> str:
    return _NON_DIGITS.sub("", value)


def normalize_phone(value: str) -> str:
    digits = phone_digits(value)
    if not digits:
        raise ValueError("Введите телефон")
    if len(digits) == 11 and digits.startswith("8"):
        digits = f"7{digits[1:]}"
    return f"+{digits}"
