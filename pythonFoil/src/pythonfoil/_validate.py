"""Argument checks shared by the API and the GUI (one set of rules and messages)."""
import math
import numbers

from .errors import ValidationError


def number(value, label, lo=None, hi=None, integer=False):
    """Convert `value` to a float (or int) and check its range.

    Accepts real numbers and numeric strings (``"12.5"``, ``"12,5"``) exactly as the
    GUI's input fields do. Raises :class:`ValidationError` with the GUI's message.
    """
    if isinstance(value, bool):
        raise ValidationError(f"{label}: '{value}' is not a number.")
    if isinstance(value, str):
        txt = value.strip().replace(",", ".")
        try:
            v = float(txt)
        except ValueError:
            raise ValidationError(f"{label}: '{value}' is not a number.") from None
    elif isinstance(value, numbers.Real):
        v = float(value)
    else:
        raise ValidationError(f"{label}: '{value}' is not a number.")
    if not math.isfinite(v):
        raise ValidationError(f"{label}: value must be finite.")
    if integer and v != int(v):
        raise ValidationError(f"{label}: enter a whole number.")
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        raise ValidationError(f"{label}: must be between {lo} and {hi}.")
    return int(v) if integer else v


def flag(value, label):
    """Accept bool (or 0/1) for check-box style options."""
    if isinstance(value, bool):
        return value
    if isinstance(value, numbers.Integral) and value in (0, 1):
        return bool(value)
    raise ValidationError(f"{label}: expected True or False, got {value!r}.")


def text(value, label, allow_empty=False):
    if not isinstance(value, str):
        raise ValidationError(f"{label}: expected a string, got {type(value).__name__}.")
    v = value.strip()
    if not v and not allow_empty:
        raise ValidationError("The name must not be empty." if label == "Name" else f"{label} must not be empty.")
    return v
