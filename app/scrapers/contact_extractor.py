import re
from typing import List, Dict, Optional, Set

import phonenumbers
import tldextract

from app.utils.logger import logger


class ContactExtractor:
    """
    Production-grade contact extractor
    
    Features:
    - Email extraction with validation
    - Phone number extraction (international)
    - Domain matching
    - Blacklist filtering
    - Priority scoring
    """
    
    EMAIL_REGEX = re.compile(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    )
    
    EMAIL_BLACKLIST = {
        'example', 'test', 'noreply', 'no-reply', 'donotreply',
        'privacy', 'unsubscribe', 'admin', 'webmaster'
    }
    
    PRIORITY_PREFIXES = [
        'sales', 'hello', 'hi', 'info', 'contact',
        'support', 'business', 'inquiry'
    ]
    
    @classmethod
    def extract_from_crawl_data(
        cls,
        crawl_result: Dict[str, List[str]],
        website: str
    ) -> Dict[str, any]:
        """
        Extract contacts from crawled website data
        
        Args:
            crawl_result: {'pages': [...], 'texts': [...]}
            website: Company website URL
        
        Returns:
            {
                'email': str,
                'phone': str,
                'all_emails': List[str],
                'all_phones': List[str],
                'pages_crawled': int
            }
        """
        
        # Get domain
        try:
            extracted = tldextract.extract(website)
            domain = f"{extracted.domain}.{extracted.suffix}".lower()
        except:
            domain = None
        
        # Combine texts
        combined_text = ' '.join(crawl_result.get('texts', []))
        
        # Extract emails
        emails = cls.extract_emails(combined_text, domain)
        
        # Extract phones
        phones = cls.extract_phones(combined_text)
        
        return {
            'email': emails[0] if emails else None,
            'phone': phones[0] if phones else None,
            'all_emails': emails[:5],
            'all_phones': phones[:3],
            'pages_crawled': len(crawl_result.get('pages', []))
        }
    
    @classmethod
    def extract_emails(cls, text: str, target_domain: str = None) -> List[str]:
        """Extract and validate emails"""
        
        found_emails: Set[str] = set()
        matches = cls.EMAIL_REGEX.findall(text)
        
        for email in matches:
            email = email.lower().strip()
            
            # Basic validation
            if '@' not in email or email.count('@') != 1:
                continue
            
            local, domain = email.split('@')
            
            # Blacklist check
            if any(bad in email for bad in cls.EMAIL_BLACKLIST):
                continue
            
            # Domain matching
            if target_domain:
                if target_domain.lower() not in domain.lower():
                    continue
            
            found_emails.add(email)
        
        return cls._prioritize_emails(list(found_emails))
    
    @classmethod
    def _prioritize_emails(cls, emails: List[str]) -> List[str]:
        """Sort emails by business priority"""
        
        priority = []
        others = []
        
        for email in emails:
            local = email.split('@')[0].lower()
            
            if any(local.startswith(p) for p in cls.PRIORITY_PREFIXES):
                priority.append(email)
            else:
                others.append(email)
        
        return priority + others
    
    @classmethod
    def extract_phones(cls, text: str, country: str = 'US') -> List[str]:
        """Extract and validate phone numbers"""
        
        found_phones: Set[str] = set()
        
        try:
            for match in phonenumbers.PhoneNumberMatcher(text, country):
                phone = match.number
                
                if phonenumbers.is_valid_number(phone):
                    formatted = phonenumbers.format_number(
                        phone,
                        phonenumbers.PhoneNumberFormat.E164
                    )
                    found_phones.add(formatted)
        
        except Exception as e:
            logger.debug(f"Phone extraction error: {e}")
        
        return list(found_phones)



