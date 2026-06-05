import random
from typing import List, Dict
from faker import Faker

fake = Faker()


class MockDatabase:
    """Generate realistic mock company data"""

    INDUSTRIES = [
        "Software Development",
        "E-commerce",
        "Healthcare",
        "Financial Services",
        "Real Estate",
        "Marketing Agency",
        "Consulting",
        "Manufacturing",
        "Retail",
        "Technology"
    ]

    COMPANY_SIZES = [
        "1-10",
        "11-50",
        "51-200",
        "201-500",
        "501-1000",
        "1000+"
    ]

    def generate_companies(
        self,
        industry: str,
        location: str,
        count: int = 100
    ) -> List[Dict]:
        """Generate mock companies"""
        
        companies = []
        
        for i in range(count):
            company_name = fake.company()
            domain = company_name.lower().replace(' ', '').replace(',', '')
            
            company = {
                "company_name": company_name,
                "industry": industry or random.choice(self.INDUSTRIES),
                "location": location or fake.city(),
                "country": self._extract_country(location),
                "website": f"https://www.{domain}.com",
                "linkedin_url": f"https://www.linkedin.com/company/{domain}",
                "email": f"contact@{domain}.com",
                "phone": fake.phone_number(),
                "company_size": random.choice(self.COMPANY_SIZES),
                "description": fake.catch_phrase(),
                "confidence_score": round(random.uniform(0.7, 1.0), 2),
                "status": "new"
            }
            
            companies.append(company)
        
        return companies

    def _extract_country(self, location: str) -> str:
        """Extract country from location string"""
        if not location:
            return "United States"
        
        # Simple heuristics
        if "UK" in location or "London" in location:
            return "United Kingdom"
        elif "Canada" in location or "Toronto" in location or "Vancouver" in location:
            return "Canada"
        elif "Australia" in location or "Sydney" in location:
            return "Australia"
        else:
            return "United States"