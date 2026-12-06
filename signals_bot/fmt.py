def is_cop(symbol: str) -> bool:
    return symbol.endswith(".CL")


def money(symbol: str, x: float) -> str:
    return f"COP {x:,.0f}" if is_cop(symbol) else f"${x:,.2f}"
