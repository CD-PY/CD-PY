"""Validate the closed subset used by the bundled Draft 7 schemas."""
from math import isfinite

_TYPES = {
    "object": lambda x: type(x) is dict,
    "array": lambda x: type(x) is list,
    "string": lambda x: type(x) is str,
    "boolean": lambda x: type(x) is bool,
    "integer": lambda x: type(x) is int or (type(x) is float and isfinite(x) and x.is_integer()),
    "null": lambda x: x is None,
}


def check_schema(schema):
    """Reject unsupported keywords at startup rather than silently ignoring them."""
    keywords = {"type", "description", "required", "properties", "additionalProperties",
                "items", "minLength", "maxLength", "maxItems", "minimum", "enum", "const"}
    if type(schema) is not dict or schema.keys() - keywords:
        raise ValueError("Unsupported bundled AI schema")
    kinds = schema.get("type")
    if not kinds or any(kind not in _TYPES for kind in ([kinds] if isinstance(kinds, str) else kinds)):
        raise ValueError("Unsupported bundled AI schema type")
    if type(schema.get("additionalProperties", True)) is not bool:
        raise ValueError("Unsupported AI additionalProperties value")
    for child in schema.get("properties", {}).values():
        check_schema(child)
    if "items" in schema:
        check_schema(schema["items"])


def _json_equal(left, right):
    # The project uses scalar enum/const values. bool and number are distinct.
    if type(left) is bool or type(right) is bool:
        return type(left) is type(right) and left == right
    return left == right


def valid(value, schema):
    kinds = schema["type"]
    if not any(_TYPES[kind](value) for kind in ([kinds] if isinstance(kinds, str) else kinds)):
        return False
    if "enum" in schema and not any(_json_equal(value, item) for item in schema["enum"]):
        return False
    if "const" in schema and not _json_equal(value, schema["const"]):
        return False
    if type(value) is dict:
        props = schema.get("properties", {})
        return (all(key in value for key in schema.get("required", ()))
                and (schema.get("additionalProperties", True) or not (value.keys() - props.keys()))
                and all(valid(value[key], rule) for key, rule in props.items() if key in value))
    if type(value) is list:
        return (len(value) <= schema.get("maxItems", len(value))
                and ("items" not in schema or all(valid(item, schema["items"]) for item in value)))
    if type(value) is str:
        return schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", len(value))
    if type(value) in (int, float) and "minimum" in schema:
        return value >= schema["minimum"]
    return True
