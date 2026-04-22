"""
End-to-end integration test.
Requires a running backend (docker-compose up) or use pytest-asyncio with test DB.
"""
import pytest
import httpx


BASE_URL = "http://localhost:8000/api/v1"


@pytest.mark.asyncio
async def test_health_check() -> None:
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE_URL}/health")
    assert r.status_code == 200
    data = r.json()
    assert "status" in data


@pytest.mark.asyncio
async def test_list_skills() -> None:
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE_URL}/skills")
    assert r.status_code == 200
    skills = r.json()
    assert len(skills) >= 4
    skill_ids = [s["skill_id"] for s in skills]
    assert "research_analyst" in skill_ids
    assert "writing_coach" in skill_ids
    assert "code_reviewer" in skill_ids
    assert "sql_assistant" in skill_ids


@pytest.mark.asyncio
async def test_chat_returns_sse() -> None:
    async with httpx.AsyncClient(timeout=30.0) as client:
        async with client.stream(
            "POST",
            f"{BASE_URL}/chat",
            json={"message": "What skills do you have?"},
        ) as r:
            assert r.status_code == 200
            content = ""
            async for line in r.aiter_lines():
                content += line
            assert "final_response" in content
