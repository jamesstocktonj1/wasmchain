"""Pure-Python stand-in for the ``jiter`` Rust extension (``from_json`` only).

``jiter`` has no wasm32-wasip2 build yet. The anthropic/openai SDKs use it to
parse JSON, including *partial* JSON while streaming tool-call arguments.
This is slower than the real thing but covers that API. Delete this file once a
real wasm wheel of jiter is added to the wheels directory (it is found first
because ``shims`` precedes the other ``-p`` paths in the Makefile).
"""

import json
import re

__all__ = ["from_json", "ParseError"]


class ParseError(ValueError):
    pass


def _scan(s: str, keep_trailing_strings: bool):
    """Return (body, closers): ``s`` with any open string closed/dropped, and the
    brackets still needed to complete it."""
    stack = []
    in_str = False
    esc = False
    for ch in s:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]" and stack:
            stack.pop()
    if in_str:
        if esc:
            s = s[:-1]  # dangling backslash
        s = re.sub(r"\\u[0-9a-fA-F]{0,3}$", "", s)  # partial \uXXXX escape
        if keep_trailing_strings:
            s += '"'
        else:
            s = s[: _last_open_quote(s)]
    return s, "".join(reversed(stack))


def _last_open_quote(s: str) -> int:
    """Index of the quote that opened the string left open at the end of ``s``."""
    in_str = False
    esc = False
    start = 0
    for i, ch in enumerate(s):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
            start = i
    return start


_DANGLING = [
    re.compile(r",\s*$"),                                   # trailing comma
    re.compile(r',?\s*"(?:[^"\\]|\\.)*"\s*:?\s*$'),         # key, with or without colon
    re.compile(r"(?:-|\d+\.|\d+[eE][+-]?|tru?|fals?|nul?)$"),   # partial literal
]


def from_json(data, /, *, allow_inf_nan=True, cache_mode="all", partial_mode=False,
              catch_duplicate_keys=False, float_mode="float", **_):
    if isinstance(data, (bytes, bytearray, memoryview)):
        data = bytes(data).decode("utf-8")
    try:
        return json.loads(data)
    except json.JSONDecodeError as e:
        if not partial_mode:
            raise ParseError(str(e)) from None
    body, closers = _scan(data.rstrip(), partial_mode == "trailing-strings")
    err = None
    for _ in range(8):
        try:
            return json.loads(body + closers)
        except json.JSONDecodeError as e:
            err = e
        for pat in _DANGLING:
            m = pat.search(body)
            if m:
                body = body[: m.start()].rstrip()
                break
        else:
            break
    raise ParseError(str(err))
