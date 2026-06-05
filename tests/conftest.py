import pytest
import asyncio
from httpx import AsyncClient

from app.main import app
from app.database import db


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def test_db():
    """Setup test database"""
    await db.connect()
    yield db
    await db.disconnect()


@pytest.fixture
async def client():
    """Create test client"""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def sample_company_data():
    """Sample company data for testing"""
    return {
        "company_name": "Test Company Inc.",
        "website": "https://testcompany.com",
        "linkedin_url": "https://linkedin.com/company/testcompany",
        "industry": "Software Development",
        "location": "San Francisco, CA"
    }


@pytest.fixture
def sample_lead_data():
    """Sample lead data for testing"""
    return {
        "company_name": "Test Company Inc.",
        "website": "https://testcompany.com",
        "email": "contact@testcompany.com",
        "phone": "+14155551234",
        "linkedin_url": "https://linkedin.com/company/testcompany",
        "industry": "Software Development",
        "country": "United States",
        "city": "San Francisco",
        "confidence_score": 0.9,
        "status": "enriched",
        "source": "linkedin"
    }
