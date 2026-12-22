import re

# Nepali mobile numbers have ten digits and start with 96, 97 or 98.
_MOBILE = re.compile(r"9[678][0-9]{8}")


def normalize_nepal_mobile(value: str) -> str:
    """Return the number as +977XXXXXXXXXX, or raise ValueError.

    Accepts 9841234567, 977 9841234567 and +977 984-1234567.
    """
    digits = re.sub(r"[\s-]", "", value)
    for prefix in ("+977", "977"):
        if digits.startswith(prefix):
            digits = digits.removeprefix(prefix)
            break
    if not _MOBILE.fullmatch(digits):
        raise ValueError("Enter a 10-digit Nepali mobile number, such as 9841234567")
    return f"+977{digits}"
