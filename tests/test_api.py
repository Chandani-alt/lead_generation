import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    """Test health check endpoint"""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_root_endpoint(client: AsyncClient):
    """Test root endpoint"""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True


@pytest.mark.asyncio
async def test_get_leads(client: AsyncClient):
    """Test get leads endpoint"""
    response = await client.get("/leads?limit=10")
    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_search_leads(client: AsyncClient):
    """Test search endpoint"""
    response = await client.get("/search?q=software")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True


@pytest.mark.asyncio
async def test_stats_endpoint(client: AsyncClient):
    """Test stats endpoint"""
    response = await client.get("/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total_leads" in data["data"]


@pytest.mark.asyncio
async def test_scrape_validation(client: AsyncClient):
    """Test scraping input validation"""
    # Missing keyword
    response = await client.post("/scrape", json={})
    assert response.status_code == 422

    # Invalid max_pages
    response = await client.post("/scrape", json={
        "keyword": "test",
        "max_pages": 100
    })
    assert response.status_code == 422

