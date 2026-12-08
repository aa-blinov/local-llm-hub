"""JSONC parsing and surgical edits that keep comments outside the changed block."""
import json

import json5


class JSONCError(ValueError):
    pass


def loads(text: str) -> dict:
    try:
        data = json5.loads(text)
    except Exception as exc:
        raise JSONCError(f"the opencode config is not valid JSONC: {exc}") from exc
    if not isinstance(data, dict):
        raise JSONCError("the opencode config must be an object")
    return data


def _skip_ws(text: str, i: int) -> int:
    while i < len(text):
        if text[i].isspace():
            i += 1
        elif text.startswith("//", i):
            end = text.find("\n", i + 2)
            i = len(text) if end < 0 else end + 1
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                raise JSONCError("the opencode config has an unclosed comment")
            i = end + 2
        else:
            break
    return i


def _string_end(text: str, i: int) -> int:
    if i >= len(text) or text[i] != '"':
        raise JSONCError("the opencode config has an invalid object key")
    i += 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == '"':
            return i + 1
        else:
            i += 1
    raise JSONCError("the opencode config has an unclosed string")


def _value_end(text: str, i: int) -> int:
    i = _skip_ws(text, i)
    if i >= len(text):
        raise JSONCError("the opencode config ends inside a value")
    if text[i] == '"':
        return _string_end(text, i)
    if text[i] == "{":
        i = _skip_ws(text, i + 1)
        if i < len(text) and text[i] == "}":
            return i + 1
        while i < len(text):
            i = _string_end(text, i)
            i = _skip_ws(text, i)
            if i >= len(text) or text[i] != ":":
                raise JSONCError("the opencode config has an invalid object")
            i = _value_end(text, i + 1)
            i = _skip_ws(text, i)
            if i < len(text) and text[i] == ",":
                i = _skip_ws(text, i + 1)
                if i < len(text) and text[i] == "}":
                    return i + 1
                continue
            if i < len(text) and text[i] == "}":
                return i + 1
            break
        raise JSONCError("the opencode config has an unclosed object")
    if text[i] == "[":
        i = _skip_ws(text, i + 1)
        if i < len(text) and text[i] == "]":
            return i + 1
        while i < len(text):
            i = _value_end(text, i)
            i = _skip_ws(text, i)
            if i < len(text) and text[i] == ",":
                i = _skip_ws(text, i + 1)
                if i < len(text) and text[i] == "]":
                    return i + 1
                continue
            if i < len(text) and text[i] == "]":
                return i + 1
            break
        raise JSONCError("the opencode config has an unclosed array")
    start = i
    while i < len(text) and text[i] not in " \t\r\n,]}":
        i += 1
    if i == start:
        raise JSONCError("the opencode config has an empty value")
    return i


def _member_span(text: str, object_start: int, wanted: str) -> tuple[int, int] | None:
    i = _skip_ws(text, object_start + 1)
    if i < len(text) and text[i] == "}":
        return None
    while i < len(text):
        key_start = i
        key_end = _string_end(text, i)
        key = json5.loads(text[key_start:key_end])
        i = _skip_ws(text, key_end)
        if i >= len(text) or text[i] != ":":
            raise JSONCError("the opencode config has an invalid object")
        value_start = _skip_ws(text, i + 1)
        value_end = _value_end(text, value_start)
        if key == wanted:
            return value_start, value_end
        i = _skip_ws(text, value_end)
        if i < len(text) and text[i] == ",":
            i = _skip_ws(text, i + 1)
            if i < len(text) and text[i] == "}":
                return None
            continue
        return None
    return None


def _indent_at(text: str, pos: int) -> str:
    start = text.rfind("\n", 0, pos) + 1
    prefix = text[start:pos]
    return prefix[:len(prefix) - len(prefix.lstrip())]


def _json_text(value, indent: str) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2).replace("\n", "\n" + indent)


def _has_trailing_comma(text: str, object_start: int, close: int) -> bool:
    i = _skip_ws(text, object_start + 1)
    if i >= close:
        return False
    while i < close:
        i = _string_end(text, i)
        i = _skip_ws(text, i)
        if i >= close or text[i] != ":":
            raise JSONCError("the opencode config has an invalid object")
        i = _skip_ws(text, _value_end(text, i + 1))
        if i >= close:
            return False
        if text[i] != ",":
            return False
        i = _skip_ws(text, i + 1)
        return i == close
    return False


def _insert_member(text: str, object_start: int, key: str, value) -> str:
    close = _value_end(text, object_start) - 1
    prefix = _indent_at(text, object_start)
    member_indent = prefix + "  "
    empty = _skip_ws(text, object_start + 1) == close
    comma = "" if empty or _has_trailing_comma(text, object_start, close) else ","
    addition = f'{comma}\n{member_indent}{json.dumps(key)}: {_json_text(value, member_indent)}\n{prefix}'
    return text[:close] + addition + text[close:]


def upsert_provider(text: str, provider: str, block: dict) -> str:
    """Replace only provider.<name>, preserving every other byte of the JSONC file."""
    loads(text)  # validate before editing
    root = _skip_ws(text, 0)
    if root >= len(text) or text[root] != "{":
        raise JSONCError("the opencode config must be an object")
    provider_span = _member_span(text, root, "provider")
    if provider_span is None:
        return _insert_member(text, root, "provider", {provider: block})
    start, _end = provider_span
    if _skip_ws(text, start) >= len(text) or text[_skip_ws(text, start)] != "{":
        raise JSONCError("the opencode provider setting must be an object")
    local_span = _member_span(text, start, provider)
    if local_span is None:
        return _insert_member(text, start, provider, block)
    value_start, value_end = local_span
    indent = _indent_at(text, value_start)
    return text[:value_start] + _json_text(block, indent) + text[value_end:]
