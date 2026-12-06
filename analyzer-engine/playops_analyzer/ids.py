"""Stable identifiers. IDs depend only on declaration names, never on file paths or order.

Contract names must be unique within a project; duplicates are reported as diagnostics.
"""

def contract_id(name: str) -> str:
    return f"contract:{name}"


def function_id(contract: str, full_name: str) -> str:
    return f"fn:{contract}.{full_name}"


def variable_id(contract: str, name: str) -> str:
    return f"var:{contract}.{name}"


def modifier_id(contract: str, name: str) -> str:
    return f"mod:{contract}.{name}"


def event_id(contract: str, name: str) -> str:
    return f"event:{contract}.{name}"


def external_id(label: str) -> str:
    return f"ext:{label}"
