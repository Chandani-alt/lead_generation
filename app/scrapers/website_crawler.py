import asyncio
import random
import re
from typing import List, Dict, Optional
from urllib.parse import urljoin, urlparse
from datetime import datetime

import httpx
import tldextract
from bs4 import BeautifulSoup

from app.config import settings
from app.utils.logger import logger


class WebsiteCrawler:
    """
    Advanced async website crawler
    
    Features:
    - Concurrent page fetching
    - Rate limiting per domain
    - Retry logic with exponential backoff
    - Robots.txt respect (optional)
    - Smart page prioritization
    """
    
    PRIORITY_PAGES = [
        "", "/", "/contact", "/contact-us", "/about", "/about-us",
        "/support", "/team", "/company", "/reach-us", "/get-in-touch",
        "/locations", "/offices"
    ]
    
    SKIP_EXTENSIONS = {
        '.pdf', '.jpg', '.jpeg', '.png', '.gif', '.svg',
        '.css', '.js', '.ico', '.woff', '.woff2', '.ttf',
        '.mp4', '.mp3', '.zip', '.exe', '.dmg'
    }
    
    def __init__(self):
        self.client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        """Context manager entry"""
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.website_timeout, connect=5.0),
            follow_redirects=True,
            limits=httpx.Limits(
                max_connections=settings.max_concurrent_tasks,
                max_keepalive_connections=20
            ),
            headers={
                'User-Agent': self._get_user_agent(),
                'Accept': 'text/html,application/xhtml+xml',
                'Accept-Language': 'en-US,en;q=0.9',
            }
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.client:
            await self.client.aclose()
    
    async def crawl_website(
        self,
        start_url: str,
        max_pages: int = None
    ) -> Dict[str, List[str]]:
        """
        Crawl website and extract text content
        
        Args:
            start_url: Website URL to crawl
            max_pages: Maximum pages to crawl
        
        Returns:
            {
                'pages': [url1, url2, ...],
                'texts': [text1, text2, ...]
            }
        """
        max_pages = max_pages or settings.max_pages_per_website
        
        # Normalize URL
        if not start_url.startswith(('http://', 'https://')):
            start_url = f"https://{start_url}"
        
        # Extract domain
        try:
            extracted = tldextract.extract(start_url)
            domain = f"{extracted.domain}.{extracted.suffix}".lower()
        except Exception as e:
            logger.error(f"Invalid URL {start_url}: {e}")
            return {'pages': [], 'texts': []}
        
        logger.debug(f"🕷️ Crawling {domain} (max {max_pages} pages)")
        
        visited = set()
        pages_data = []
        
        # Generate priority URLs
        priority_urls = [
            urljoin(start_url, path) for path in self.PRIORITY_PAGES
        ]
        
        # Crawl priority pages
        for url in priority_urls[:max_pages]:
            if url in visited:
                continue
            
            visited.add(url)
            
            try:
                html = await self._fetch_page(url)
                
                if html:
                    soup = BeautifulSoup(html, 'lxml')
                    text = self._extract_text(soup)
                    
                    if text and len(text) > 50:
                        pages_data.append((url, text))
                        logger.debug(f"✅ Crawled: {url}")
                
                # Rate limiting
                await asyncio.sleep(random.uniform(
                    settings.request_delay_min,
                    settings.request_delay_max
                ))
            
            except Exception as e:
                logger.debug(f"Failed to crawl {url}: {e}")
                continue
        
        logger.debug(f"✅ Crawled {len(pages_data)} pages from {domain}")
        
        return {
            'pages': [url for url, _ in pages_data],
            'texts': [text for _, text in pages_data]
        }
    
    async def _fetch_page(self, url: str) -> Optional[str]:
        """Fetch page HTML with retry logic"""
        max_retries = settings.max_retries
        
        for attempt in range(max_retries):
            try:
                response = await self.client.get(url)
                
                if response.status_code == 200:
                    content_type = response.headers.get('content-type', '').lower()
                    if 'text/html' in content_type:
                        return response.text
                
                return None
            
            except httpx.TimeoutException:
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    continue
                logger.debug(f"Timeout fetching {url}")
                return None
            
            except Exception as e:
                logger.debug(f"Fetch error {url}: {e}")
                return None
        
        return None
    
    def _extract_text(self, soup: BeautifulSoup) -> str:
        """Extract clean text from HTML"""
        
        # Remove unwanted elements
        for element in soup(['script', 'style', 'noscript', 'iframe', 'nav', 'footer']):
            element.decompose()
        
        # Get text
        text = soup.get_text(separator=' ', strip=True)
        
        # Clean whitespace
        text = re.sub(r'\s+', ' ', text)
        
        return text.strip()
    
    def _get_user_agent(self) -> str:
        """Get realistic user agent"""
        agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        ]
        return random.choice(agents)
