import json


def sse_event(
    event_type: str,
    **payload,
) -> str:

    data = {
        "type": event_type,
        **payload,
    }

    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
