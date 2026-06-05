import asyncio
from typing import List, Dict
from celery import Task

from app.celery import celery_app
from app.scrapers.website_crawler import WebsiteCrawler
from app.scrapers.contact_extractor import ContactExtractor
from app.processors.data_cleaner import DataCleaner
from app.database import db
from app.utils.logger import logger


class ProgressTask(Task):
    """Task with progress tracking"""
    
    def update_progress(self, current: int, total: int, message: str = ""):
        self.update_state(
            state='PROGRESS',
            meta={'current': current, 'total': total, 'message': message}
        )


@celery_app.task(
    base=ProgressTask,
    bind=True,
    soft_time_limit=3600,
    time_limit=3700
)
def enrich_companies_batch(self, company_data_list: List[Dict]):
    """
    Enrich multiple companies in background
    
    This runs after fast discovery returns results
    """
    total = len(company_data_list)
    enriched = 0
    errors = 0
    
    logger.info(f"🔄 Starting background enrichment: {total} companies")
    
    for i, company_data in enumerate(company_data_list):
        try:
            # Update progress
            self.update_progress(
                i + 1, total,
                f"Enriching {company_data.get('company_name', 'Unknown')}"
            )
            
            # Enrich single company
            result = asyncio.run(_enrich_single_company(company_data))
            
            if result:
                enriched += 1
            
        except Exception as e:
            logger.error(f"Enrichment error: {e}")
            errors += 1
    
    logger.info(f"✅ Enrichment complete: {enriched}/{total} successful")
    
    return {
        'total': total,
        'enriched': enriched,
        'errors': errors
    }


async def _enrich_single_company(company_data: Dict) -> bool:
    """Enrich single company with website crawling"""
    
    website = company_data.get('website')
    
    if not website:
        return False
    
    try:
        # Crawl website
        async with WebsiteCrawler() as crawler:
            crawl_result = await crawler.crawl_website(website)
        
        # Extract contacts
        contacts = ContactExtractor.extract_from_crawl_data(
            crawl_result,
            website
        )
        
        # Update company data
        company_data.update({
            'email': contacts.get('email'),
            'phone': contacts.get('phone'),
            'enriched': True
        })
        
        # Clean data
        company_data = DataCleaner.clean_lead_data(company_data)
        
        # Update in database
        await db.insert_lead(company_data)
        
        logger.info(f"✅ Enriched: {company_data['company_name']}")
        return True
    
    except Exception as e:
        logger.error(f"Failed to enrich {company_data.get('company_name')}: {e}")
        return False
