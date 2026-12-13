import pytest
from pydantic import ValidationError

from app.platform.chat_routes import (
    MAX_CHAT_INPUT_CHARACTERS,
    MAX_CHAT_MESSAGE_CHARACTERS,
    MAX_CHAT_MESSAGES,
    MAX_CHAT_OUTPUT_TOKENS,
    ChatStreamInput,
)


def payload(messages):
    return {
        "requestId": "guardrail-test",
        "conversationId": None,
        "messages": messages,
    }


def test_chat_input_accepts_a_normal_user_turn():
    request = ChatStreamInput.model_validate(
        payload([{"role": "user", "content": "Hello Zayron"}])
    )
    assert request.messages[-1].role == "user"


def test_chat_input_rejects_a_message_over_per_message_limit():
    with pytest.raises(ValidationError):
        ChatStreamInput.model_validate(
            payload([{"role": "user", "content": "x" * (MAX_CHAT_MESSAGE_CHARACTERS + 1)}])
        )


def test_chat_input_rejects_history_over_aggregate_limit():
    with pytest.raises(ValidationError):
        ChatStreamInput.model_validate(
            payload(
                [
                    {"role": "assistant", "content": "a" * 24_001},
                    {"role": "user", "content": "b" * 24_001},
                ]
            )
        )


def test_chat_input_rejects_too_many_messages():
    messages = [{"role": "assistant", "content": "x"}] * (MAX_CHAT_MESSAGES - 1)
    messages.append({"role": "user", "content": "last"})
    with pytest.raises(ValidationError):
        ChatStreamInput.model_validate(payload(messages))


def test_provider_output_is_bounded():
    assert MAX_CHAT_OUTPUT_TOKENS == 2_048
    assert MAX_CHAT_INPUT_CHARACTERS == 48_000
