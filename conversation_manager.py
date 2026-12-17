"""Bound recent chat context locally, without an extra model request."""


class ConversationManager:
    def manage(self, history, *, expanded=False):
        """Keep the newest dialogue within the configured character and message budgets."""
        count, remaining, per_message = (14, 7000, 1800) if expanded else (6, 2400, 800)
        selected = []
        for message in reversed(history):
            if message.get("role") not in {"user", "assistant"}:
                continue
            content = message.get("content")
            if not isinstance(content, str) or not content.strip():
                continue
            limit = min(per_message, remaining)
            if limit <= 0 or len(selected) == count:
                break
            if len(content) > limit:
                content = content[:limit - 1].rstrip() + "…"
            selected.append({"role": message["role"], "content": content})
            remaining -= len(content)
        return list(reversed(selected))
