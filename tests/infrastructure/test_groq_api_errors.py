from job_helper.infrastructure.ai.groq_api_errors import groq_safe_user_message


class RateLimitError(Exception):
    status_code = 429


def test_rate_limit_message_is_safe() -> None:
    message = groq_safe_user_message(RateLimitError("quota"))
    assert "GROQ_API_KEY" not in message
    assert "quota" not in message.lower()
    assert "límite" in message.lower() or "minutos" in message.lower()


def test_connection_message_is_safe() -> None:
    message = groq_safe_user_message(ConnectionError("refused"))
    assert "GROQ_API_KEY" not in message
    assert "refused" not in message
