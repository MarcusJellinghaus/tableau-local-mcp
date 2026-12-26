"""Write and compare values the way Tableau writes them."""


def _value_key(value: str, datatype: str) -> str:
    """Write a value the way Tableau writes it in an alias key or a set member.

    Returns:
        ``"value"`` for strings, ``#value#`` for dates and datetimes, else the
        value as it is.
    """
    if datatype == "string":
        return f'"{value}"'
    if datatype in ("date", "datetime"):
        return f"#{value}#"
    return value


def _bare_key(key: str) -> str:
    """Remove one surrounding pair of '"' or '#' so keys compare by value.

    Returns:
        The key without its surrounding pair, or unchanged if it has none.
    """
    if len(key) >= 2 and key[0] == key[-1] and key[0] in '"#':
        return key[1:-1]
    return key
