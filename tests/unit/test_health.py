from httpx import ASGITransport, AsyncClient

from faultline.main import create_app


async def test_health_says_ok():
    async with AsyncClient(transport=ASGITransport(create_app()), base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
