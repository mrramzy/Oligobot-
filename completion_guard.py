"""Recognize missing or truncated multimodal responses before display."""
UNAVAILABLE = "پاسخ کامل از مدل دریافت نشد. لطفاً کمی بعد دوباره تلاش کنید."


def checked_completion(response, attempt):
    """None requests a single retry on the same backend."""
    if not response.choices:
        return None if attempt == 0 else UNAVAILABLE
    choice = response.choices[0]
    if choice.finish_reason == "content_filter":
        return UNAVAILABLE
    content = choice.message.content
    if choice.finish_reason == "length" or not (content and content.strip()):
        return None if attempt == 0 else UNAVAILABLE
    return content
