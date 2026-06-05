import asyncio
import random
import json
from typing import List, Dict, Optional
from urllib.parse import quote_plus
from pathlib import Path
from datetime import datetime, timedelta

from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from playwright.async_api import TimeoutError as PlaywrightTimeout

from app.config import settings
from app.utils.logger import logger


class LinkedInScraperError(Exception):
    """Custom exception for LinkedIn scraping errors"""
    pass


class SessionExpiredError(LinkedInScraperError):
    """Raised when LinkedIn session expires"""
    pass


class RateLimitError(LinkedInScraperError):
    """Raised when rate limited by LinkedIn"""
    pass


class LinkedInScraper:
    """
    Production-grade LinkedIn company scraper
    
    Features:
    - Session management with auto-refresh
    - Rate limiting protection
    - Human-like behavior simulation
    - Error recovery and retries
    - Concurrent search support
    - Session persistence
    """

    # Realistic delays (in seconds)
    MIN_DELAY = 2.0
    MAX_DELAY = 5.0
    PAGE_LOAD_DELAY = 3.0
    
    # Rate limiting
    MAX_SEARCHES_PER_HOUR = 40
    MAX_PAGES_PER_SEARCH = 5
    
    # Selectors (subject to change - LinkedIn updates frequently)
    SELECTORS = {
        'company_card': '.entity-result__item',
        'company_link': 'a.app-aware-link',
        'company_subtitle': '.entity-result__primary-subtitle',
        'company_location': '.entity-result__secondary-subtitle',
        'company_metadata': '.entity-result__summary',
        'next_button': 'button[aria-label*="Next"]',
        'website_link': 'a[data-test-id="about-us-website"]',
    }

    def __init__(self, session_name: str = "default"):
        """
        Initialize LinkedIn scraper
        
        Args:
            session_name: Name for session file (allows multiple accounts)
        """
        self.session_name = session_name
        self.session_file = Path(f"sessions/linkedin_{session_name}.json")
        self.session_file.parent.mkdir(exist_ok=True)
        
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        
        # Rate limiting tracking
        self.requests_this_hour = 0
        self.hour_start = datetime.now()
        
        # Session health
        self.session_valid = False
        self.last_request = None

    async def initialize(self, headless: bool = True) -> None:
        """
        Initialize browser with anti-detection measures
        
        Args:
            headless: Run browser in headless mode
        """
        try:
            logger.info(f"Initializing LinkedIn scraper (session: {self.session_name})")
            
            self.playwright = await async_playwright().start()
            
            # Launch browser with stealth flags
            self.browser = await self.playwright.chromium.launch(
                headless=headless,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-web-security',
                    '--disable-features=IsolateOrigins,site-per-process',
                    '--disable-site-isolation-trials',
                ]
            )
            
            # Context options with realistic fingerprint
            context_options = {
                'viewport': {'width': 1920, 'height': 1080},
                'user_agent': self._get_random_user_agent(),
                'locale': 'en-US',
                'timezone_id': 'America/New_York',
                'permissions': ['geolocation'],
                'geolocation': {'longitude': -74.0060, 'latitude': 40.7128},  # NYC
                'color_scheme': 'light',
                'device_scale_factor': 1,
            }
            
            # Load existing session if available
            if self.session_file.exists():
                try:
                    context_options['storage_state'] = str(self.session_file)
                    logger.info(f"Loaded existing session from {self.session_file}")
                except Exception as e:
                    logger.warning(f"Failed to load session: {e}")
            
            self.context = await self.browser.new_context(**context_options)
            
            # Inject anti-detection scripts
            await self.context.add_init_script(self._get_stealth_script())
            
            # Validate session
            await self._validate_session()
            
            logger.info("✓ LinkedIn scraper initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize LinkedIn scraper: {e}")
            await self.close()
            raise LinkedInScraperError(f"Initialization failed: {e}")

    async def _validate_session(self) -> bool:
        """Check if current session is valid"""
        page = await self.context.new_page()
        
        try:
            await page.goto("https://www.linkedin.com/feed/", timeout=30000)
            await asyncio.sleep(2)
            
            # Check if redirected to login
            if "login" in page.url or "authwall" in page.url:
                logger.warning("Session expired - login required")
                self.session_valid = False
                return False
            
            self.session_valid = True
            logger.info("✓ Session is valid")
            return True
            
        except Exception as e:
            logger.error(f"Session validation failed: {e}")
            self.session_valid = False
            return False
        finally:
            await page.close()

    async def login_interactive(self) -> None:
        """
        Interactive login - user logs in manually
        
        This method opens a browser window and waits for the user to log in.
        Session is saved after successful login.
        """
        if self.context is None:
            await self.initialize(headless=False)
        
        page = await self.context.new_page()
        
        try:
            logger.info("Opening LinkedIn login page...")
            await page.goto("https://www.linkedin.com/login")
            
            print("\n" + "="*60)
            print("   🔐 LINKEDIN LOGIN REQUIRED")
            print("="*60)
            print("\n1. Complete the login in the opened browser window")
            print("2. Solve any CAPTCHA if prompted")
            print("3. Wait for the feed/home page to load")
            print("4. Press ENTER here when done...\n")
            
            # Wait for user to press Enter
            await asyncio.get_event_loop().run_in_executor(None, input)
            
            # Verify login was successful
            if "feed" in page.url or "mynetwork" in page.url:
                await self._save_session()
                logger.info("✓ Login successful - session saved")
                self.session_valid = True
            else:
                logger.warning("Login may have failed - current URL: " + page.url)
                self.session_valid = False
            
        except Exception as e:
            logger.error(f"Interactive login failed: {e}")
            raise LinkedInScraperError(f"Login failed: {e}")
        finally:
            await page.close()

    async def _save_session(self) -> None:
        """Save current session state"""
        if self.context:
            await self.context.storage_state(path=str(self.session_file))
            logger.info(f"Session saved to {self.session_file}")

    async def scrape_companies(
        self,
        keyword: str,
        max_pages: int = 5,
        filters: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Scrape companies from LinkedIn search
        
        Args:
            keyword: Search keyword (e.g., "AI startup", "SaaS companies")
            max_pages: Maximum number of result pages to scrape
            filters: Additional filters (location, industry, size)
        
        Returns:
            List of company dictionaries
        """
        if not self.session_valid:
            raise SessionExpiredError("Session is not valid. Please login first.")
        
        # Rate limiting check
        await self._check_rate_limit()
        
        companies = []
        seen_urls = set()
        
        page = await self.context.new_page()
        
        try:
            # Build search URL
            search_url = self._build_search_url(keyword, filters)
            logger.info(f"🔍 Searching LinkedIn: {keyword}")
            
            await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            await self._human_delay()
            
            for page_num in range(1, max_pages + 1):
                logger.info(f"📄 Processing page {page_num}/{max_pages}")
                
                # Human-like scrolling
                await self._human_scroll(page)
                
                # Wait for results to load
                try:
                    await page.wait_for_selector(
                        self.SELECTORS['company_card'],
                        timeout=15000
                    )
                except PlaywrightTimeout:
                    logger.warning("No company results found")
                    break
                
                # Extract company data from current page
                page_companies = await self._extract_companies_from_page(page)
                
                for company in page_companies:
                    if company['linkedin_url'] not in seen_urls:
                        seen_urls.add(company['linkedin_url'])
                        companies.append(company)
                        logger.info(f"  ✓ Found: {company['company_name']}")
                
                # Try to navigate to next page
                if page_num < max_pages:
                    has_next = await self._goto_next_page(page)
                    if not has_next:
                        logger.info("No more pages available")
                        break
                    
                    await self._human_delay(extra_long=True)
            
            logger.info(f"✅ Scraped {len(companies)} companies total")
            
            # Update rate limit counter
            self.requests_this_hour += 1
            self.last_request = datetime.now()
            
            return companies
            
        except PlaywrightTimeout as e:
            logger.error(f"Timeout during scraping: {e}")
            raise LinkedInScraperError(f"Scraping timeout: {e}")
        except Exception as e:
            logger.error(f"LinkedIn scraping failed: {e}")
            raise LinkedInScraperError(f"Scraping error: {e}")
        finally:
            await page.close()

    async def _extract_companies_from_page(self, page: Page) -> List[Dict]:
        """Extract all companies from current page"""
        companies = []
        
        try:
            # Get all company cards
            cards = await page.query_selector_all(self.SELECTORS['company_card'])
            
            for card in cards:
                try:
                    company_data = await self._extract_company_data(card)
                    if company_data:
                        companies.append(company_data)
                except Exception as e:
                    logger.debug(f"Failed to extract company card: {e}")
                    continue
            
        except Exception as e:
            logger.error(f"Error extracting companies from page: {e}")
        
        return companies

    async def _extract_company_data(self, card) -> Optional[Dict]:
        """Extract data from a single company card"""
        try:
            # Company name and URL
            link_elem = await card.query_selector(self.SELECTORS['company_link'])
            if not link_elem:
                return None
            
            company_name = await link_elem.inner_text()
            company_name = company_name.strip()
            
            linkedin_url = await link_elem.get_attribute('href')
            if not linkedin_url:
                return None
            
            # Clean LinkedIn URL (remove query parameters)
            linkedin_url = linkedin_url.split('?')[0]
            
            # Industry/subtitle
            industry = None
            subtitle_elem = await card.query_selector(self.SELECTORS['company_subtitle'])
            if subtitle_elem:
                industry = await subtitle_elem.inner_text()
                industry = industry.strip()
            
            # Location
            location = None
            location_elem = await card.query_selector(self.SELECTORS['company_location'])
            if location_elem:
                location = await location_elem.inner_text()
                location = location.strip()
            
            # Company size (from metadata)
            company_size = None
            metadata_elem = await card.query_selector(self.SELECTORS['company_metadata'])
            if metadata_elem:
                metadata_text = await metadata_elem.inner_text()
                if "employees" in metadata_text.lower():
                    company_size = metadata_text.strip()
            
            return {
                'company_name': company_name,
                'linkedin_url': linkedin_url,
                'industry': industry,
                'location': location,
                'company_size': company_size,
                'website': None,  # Will be enriched later
                'discovered_from': 'linkedin',
                'discovered_at': datetime.utcnow().isoformat(),
            }
            
        except Exception as e:
            logger.debug(f"Company extraction error: {e}")
            return None

    async def get_company_website(self, linkedin_url: str) -> Optional[str]:
        """
        Visit company profile and extract website URL
        
        Args:
            linkedin_url: LinkedIn company page URL
        
        Returns:
            Company website URL or None
        """
        await self._check_rate_limit()
        
        page = await self.context.new_page()
        
        try:
            # Visit about page
            about_url = f"{linkedin_url.rstrip('/')}/about/"
            await page.goto(about_url, timeout=30000)
            await self._human_delay()
            
            # Look for website link
            website_elem = await page.query_selector(self.SELECTORS['website_link'])
            
            if not website_elem:
                # Try alternative selector
                website_elem = await page.query_selector(
                    'a[href*="http"]:has-text("Website")'
                )
            
            if website_elem:
                website = await website_elem.get_attribute('href')
                logger.info(f"  ✓ Found website: {website}")
                return website
            
            logger.debug(f"No website found for {linkedin_url}")
            return None
            
        except Exception as e:
            logger.error(f"Failed to get website for {linkedin_url}: {e}")
            return None
        finally:
            await page.close()

    async def _check_rate_limit(self) -> None:
        """Check and enforce rate limiting"""
        now = datetime.now()
        
        # Reset counter if hour has passed
        if (now - self.hour_start) > timedelta(hours=1):
            self.requests_this_hour = 0
            self.hour_start = now
        
        # Check if rate limit exceeded
        if self.requests_this_hour >= self.MAX_SEARCHES_PER_HOUR:
            wait_seconds = 3600 - (now - self.hour_start).total_seconds()
            if wait_seconds > 0:
                logger.warning(
                    f"⚠️  Rate limit reached. Waiting {wait_seconds:.0f}s..."
                )
                raise RateLimitError(
                    f"Rate limit exceeded. Wait {wait_seconds:.0f} seconds."
                )

    def _build_search_url(self, keyword: str, filters: Optional[Dict] = None) -> str:
        """Build LinkedIn search URL with filters"""
        encoded_keyword = quote_plus(keyword)
        
        base_url = (
            f"https://www.linkedin.com/search/results/companies/"
            f"?keywords={encoded_keyword}"
            f"&origin=GLOBAL_SEARCH_HEADER"
        )
        
        # Add filters if provided
        if filters:
            # Location filter
            if location := filters.get('location'):
                base_url += f"&location={quote_plus(location)}"
            
            # Company size filter
            if size := filters.get('company_size'):
                # LinkedIn uses size codes (e.g., "B" for 11-50)
                base_url += f"&companySize={size}"
        
        return base_url

    async def _human_scroll(self, page: Page) -> None:
        """Simulate human-like scrolling behavior"""
        scroll_count = random.randint(3, 6)
        
        for _ in range(scroll_count):
            # Random scroll distance
            scroll_distance = random.randint(300, 800)
            
            await page.evaluate(f"window.scrollBy(0, {scroll_distance})")
            
            # Random pause
            await asyncio.sleep(random.uniform(0.5, 1.5))
        
        # Scroll back up sometimes (human-like)
        if random.random() < 0.3:
            await page.evaluate("window.scrollBy(0, -400)")
            await asyncio.sleep(random.uniform(0.3, 0.8))

    async def _human_delay(self, extra_long: bool = False) -> None:
        """Random human-like delay"""
        if extra_long:
            delay = random.uniform(self.MAX_DELAY, self.MAX_DELAY + 3.0)
        else:
            delay = random.uniform(self.MIN_DELAY, self.MAX_DELAY)
        
        await asyncio.sleep(delay)

    async def _goto_next_page(self, page: Page) -> bool:
        """Navigate to next page of results"""
        try:
            next_button = await page.query_selector(self.SELECTORS['next_button'])
            
            if not next_button:
                return False
            
            # Check if disabled
            is_disabled = await next_button.get_attribute('disabled')
            if is_disabled:
                return False
            
            # Click and wait for navigation
            await next_button.click()
            await page.wait_for_load_state("domcontentloaded")
            
            return True
            
        except Exception as e:
            logger.debug(f"Pagination error: {e}")
            return False

    def _get_random_user_agent(self) -> str:
        """Get a random realistic user agent"""
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
        ]
        return random.choice(user_agents)

    def _get_stealth_script(self) -> str:
        """Get anti-detection JavaScript"""
        return """
        // Overwrite the `navigator.webdriver` property
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined,
        });
        
        // Overwrite the `navigator.plugins` property
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5],
        });
        
        // Overwrite the `navigator.languages` property
        Object.defineProperty(navigator, 'languages', {
            get: () => ['en-US', 'en'],
        });
        
        // Overwrite chrome property
        window.chrome = {
            runtime: {},
        };
        
        // Permissions
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
        );
        """

    async def close(self) -> None:
        """Clean up resources"""
        try:
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            
            logger.info("LinkedIn scraper closed")
            
        except Exception as e:
            logger.error(f"Error closing scraper: {e}")


# ============================================================================
# USAGE EXAMPLE
# ============================================================================

async def example_usage():
    """Example of how to use the LinkedIn scraper"""
    
    scraper = LinkedInScraper(session_name="default")
    
    try:
        # Initialize
        await scraper.initialize(headless=False)
        
        # Login if needed (one-time)
        if not scraper.session_valid:
            await scraper.login_interactive()
        
        # Scrape companies
        companies = await scraper.scrape_companies(
            keyword="AI startup",
            max_pages=3,
            filters={
                'location': 'San Francisco Bay Area',
            }
        )
        
        print(f"\nFound {len(companies)} companies:")
        for company in companies[:5]:
            print(f"  - {company['company_name']}: {company['linkedin_url']}")
        
        # Get website for first company
        if companies:
            website = await scraper.get_company_website(companies[0]['linkedin_url'])
            print(f"\nWebsite: {website}")
        
    finally:
        await scraper.close()


if __name__ == "__main__":
    asyncio.run(example_usage())


