def split_utf16(text: str, max_units: int) -> list[str]:
    pages: list[str] = []
    current: list[str] = []
    current_units = 0
    for character in text:
        units = 2 if ord(character) > 0xFFFF else 1
        if current and current_units + units > max_units:
            pages.append("".join(current))
            current = []
            current_units = 0
        current.append(character)
        current_units += units
    pages.append("".join(current))
    return pages
