import asyncio
from typing import Dict, Optional

from app.scrapers.website_crawler import WebsiteCrawler
from app.scrapers.contact_extractor import ContactExtractor
from app.processors.data_cleaner import DataCleaner
from app.utils.logger import logger


class DataEnricher:
    """Enrich lead data by crawling websites and extracting contacts"""

    @staticmethod
    async def enrich_lead(lead_data: Dict) -> Dict:
        """
        Enrich a single lead with website data
        
        Args:
            lead_data: Dictionary with at minimum company_name and website
        
        Returns:
            Enriched lead dictionary with email, phone, etc.
        """
        
        enriched = lead_data.copy()

        website = lead_data.get("website")

        if not website:
            logger.debug(f"No website for {lead_data.get('company_name')}, skipping enrichment")
            enriched["status"] = "incomplete"
            enriched["confidence_score"] = 0.3
            return enriched

        try:
            # Crawl website
            async with WebsiteCrawler() as crawler:
                crawl_result = await crawler.crawl_website(website)

            # Extract contacts
            contact_data = ContactExtractor.extract_from_crawl_data(
                crawl_result,
                website
            )

            # Merge contact data
            enriched["email"] = contact_data.get("email")
            enriched["phone"] = contact_data.get("phone")

            # Calculate confidence score
            enriched["confidence_score"] = DataEnricher.calculate_confidence(enriched)

            # Set status
            if enriched["email"] or enriched["phone"]:
                enriched["status"] = "enriched"
            else:
                enriched["status"] = "incomplete"

            logger.info(
                f"✅ Enriched {enriched['company_name']}: "
                f"email={bool(enriched['email'])}, "
                f"phone={bool(enriched['phone'])}"
            )

        except Exception as e:
            logger.error(f"Failed to enrich {lead_data.get('company_name')}: {e}")
            enriched["status"] = "error"
            enriched["confidence_score"] = 0.2

        return enriched

    @staticmethod
    async def enrich_leads_batch(leads: list) -> list:
        """
        Enrich multiple leads concurrently
        
        Args:
            leads: List of lead dictionaries
        
        Returns:
            List of enriched leads
        """
        tasks = [DataEnricher.enrich_lead(lead) for lead in leads]
        enriched_leads = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter out exceptions
        valid_leads = []
        for i, lead in enumerate(enriched_leads):
            if isinstance(lead, Exception):
                logger.error(f"Enrichment failed for lead {i}: {lead}")
            else:
                valid_leads.append(lead)

        return valid_leads

    @staticmethod
    def calculate_confidence(lead_data: Dict) -> float:
        """
        Calculate confidence score based on available data
        
        Score components:
        - Has email: +0.4
        - Has phone: +0.2
        - Has website: +0.2
        - Has industry: +0.1
        - Has location: +0.1
        
        Returns:
            Float between 0.0 and 1.0
        """
        score = 0.0

        if lead_data.get("email"):
            score += 0.4

        if lead_data.get("phone"):
            score += 0.2

        if lead_data.get("website"):
            score += 0.2

        if lead_data.get("industry"):
            score += 0.1

        if lead_data.get("country") or lead_data.get("city"):
            score += 0.1

        return min(score, 1.0)

