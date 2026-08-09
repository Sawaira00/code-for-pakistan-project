def format_number(n) -> str:
    try:
        n = float(n or 0)
    except (TypeError, ValueError):
        return "0"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(int(n))


def dict_to_chart_bars(chart_data: dict, limit: int = 8) -> list[dict]:
    if not chart_data:
        return []
    items = sorted(chart_data.items(), key=lambda x: x[1], reverse=True)[:limit]
    max_val = max(v for _, v in items) or 1
    return [
        {"name": name or "Other", "value": int(val), "pct": round(val / max_val * 100)}
        for name, val in items
    ]


def platform_chart_bars(platform_chart: dict) -> list[dict]:
    return dict_to_chart_bars(platform_chart)
