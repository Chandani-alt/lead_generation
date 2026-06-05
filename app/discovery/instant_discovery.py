import random
from typing import Dict, List
from datetime import datetime

from app.database import db
from app.utils.logger import logger


class InstantDiscovery:
    """Fast discovery engine"""

    def __init__(self):
        logger.info("✅ InstantDiscovery initialized")

    async def discover_fast(
        self,
        industry: str,
        location: str,
        limit: int = 100,
        use_cache: bool = True
    ) -> Dict:
        """
        Discover companies and save to database
        """
        
        logger.info(f"🔍 Discovering: {industry} in {location} (limit: {limit})")
        
        # Generate mock companies
        companies = self._generate_mock_companies(industry, location, limit)
        
        logger.info(f"📊 Generated {len(companies)} companies")
        
        # Save to database
        saved_count = await self._save_to_database(companies)
        
        logger.info(f"💾 Saved {saved_count}/{len(companies)} to database")
        
        return {
            'companies': companies,
            'source': 'mock_generator',
            'cached': False
        }

    def _generate_mock_companies(self, industry: str, location: str, count: int) -> List[Dict]:
        """Generate mock company data"""
        companies = []
        
        for i in range(count):
            company = {
                "company_name": f"{industry.title()} Company {i+1}",
                "industry": industry,
                "location": location,
                "country": "United States",
                "website": f"https://www.company{i+1}.com",
                "email": f"contact@company{i+1}.com",
                "phone": f"+1-555-{random.randint(1000, 9999)}",
                "linkedin_url": f"https://linkedin.com/company/company{i+1}",
                "company_size": random.choice(["1-10", "11-50", "51-200", "201-500"]),
                "confidence_score": round(random.uniform(0.7, 1.0), 2)
            }
            companies.append(company)
        
        return companies

    async def _save_to_database(self, companies: List[Dict]) -> int:
        """Save companies to MongoDB"""
        saved = 0
        
        for company in companies:
            try:
                company['discovered_from'] = 'mock_generator'
                company['discovered_at'] = datetime.utcnow().isoformat()
                
                result = await db.insert_lead(company)
                
                if result:
                    saved += 1
                    logger.debug(f"✅ Saved: {company['company_name']}")
                else:
                    logger.debug(f"⚠️ Duplicate: {company['company_name']}")
                    
            except Exception as e:
                logger.error(f"❌ Error saving {company.get('company_name')}: {e}")
                continue
        
        return saved