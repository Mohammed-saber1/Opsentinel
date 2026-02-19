def truncate(text: str, length: int = 100) -> str:
    """Truncate text to a maximum length."""
    if len(text) <= length:
        return text
    return text[:length] + "..."

def snake_to_camel(snake_str: str) -> str:
    """Convert snake_case to CamelCase."""
    components = snake_str.split("_")
    return "".join(x.title() for x in components)
