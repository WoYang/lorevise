def distance(legs: list[int] | None) -> str:
    if legs is None:
        return "Unknown"
    return f"{(sum(legs) + 500) // 1000} km"
