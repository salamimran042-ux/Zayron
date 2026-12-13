from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.auth.token_verifier import AuthenticatedUser
from app.main import app


def authenticated_user():
    return AuthenticatedUser(subject="00000000-0000-0000-0000-000000000001", claims={})


def post_chat(payload):
    # Do not enter TestClient's lifespan: these are route-contract tests and
    # must not require a live staging database.
    return TestClient(app).post("/api/v1/chat/stream", json=payload)


def test_chat_stream_requires_bearer_auth():
    response = post_chat({
        "requestId": "request-1",
        "conversationId": None,
        "messages": [{"role": "user", "content": "Hello"}],
    })
    assert response.status_code == 401


def test_chat_stream_validates_request_and_reports_provider_not_configured():
    app.dependency_overrides[get_current_user] = authenticated_user
    try:
        response = post_chat({
            "requestId": "request-1",
            "conversationId": None,
            "messages": [{"role": "user", "content": "Hello"}],
        })
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    assert response.status_code == 503
    assert response.json() == {
        "code": "SERVICE_UNAVAILABLE",
        "message": "The Zayron chat model provider is not configured.",
    }


def test_chat_stream_rejects_assistant_as_final_message():
    app.dependency_overrides[get_current_user] = authenticated_user
    try:
        response = post_chat({
            "requestId": "request-2",
            "conversationId": None,
            "messages": [{"role": "assistant", "content": "A previous answer"}],
        })
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    assert response.status_code == 422


def test_chat_stream_rejects_oversized_single_message():
    app.dependency_overrides[get_current_user] = authenticated_user
    try:
        response = post_chat({
            "requestId": "request-3",
            "conversationId": None,
            "messages": [{"role": "user", "content": "x" * 32_001}],
        })
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    assert response.status_code == 422


def test_chat_stream_rejects_oversized_combined_history():
    app.dependency_overrides[get_current_user] = authenticated_user
    try:
        response = post_chat({
            "requestId": "request-4",
            "conversationId": None,
            "messages": [
                {"role": "assistant", "content": "a" * 24_000},
                {"role": "user", "content": "b" * 24_001},
            ],
        })
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    assert response.status_code == 422
