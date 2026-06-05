import re
from typing import Dict, Optional
import tldextract


class DataCleaner:
    """Clean and normalize lead data"""
    
    @staticmethod
    def clean_company_name(name: str) -> str:
        """Normalize company name"""
        if not name:
            return ""
        
        name = re.sub(r'\s+', ' ', name).strip()
        name = re.sub(r'\s*\|\s*LinkedIn$', '', name, flags=re.IGNORECASE)
        name = name.strip(' |-–—')
        
        return name.title()
    
    @staticmethod
    def clean_website(website: Optional[str]) -> Optional[str]:
        """Normalize website URL"""
        if not website:
            return None
        
        website = website.strip()
        
        if not website.startswith(('http://', 'https://')):
            website = f"https://{website}"
        
        try:
            from urllib.parse import urlparse
            parsed = urlparse(website)
            domain = parsed.netloc.lower().replace('www.', '')
            return f"{parsed.scheme}://{domain}{parsed.path.rstrip('/')}"
        except:
            return None
    
    @staticmethod
    def clean_location(location: Optional[str]) -> Dict[str, Optional[str]]:
        """Parse location into components"""
        if not location:
            return {"country": None, "city": None}
        
        parts = [p.strip() for p in location.split(',')]
        
        return {
            "city": parts[0] if len(parts) >= 1 else None,
            "country": parts[-1] if len(parts) >= 2 else None
        }
    
    @classmethod
    def clean_lead_data(cls, raw_data: Dict) -> Dict:
        """Clean complete lead dictionary"""
        
        cleaned = {}
        
        cleaned["company_name"] = cls.clean_company_name(
            raw_data.get("company_name", "")
        )
        
        cleaned["website"] = cls.clean_website(raw_data.get("website"))
        cleaned["email"] = raw_data.get("email")
        cleaned["phone"] = raw_data.get("phone")
        
        location_data = cls.clean_location(raw_data.get("location"))
        cleaned["city"] = location_data["city"]
        cleaned["country"] = location_data["country"]
        cleaned["location"] = raw_data.get("location")
        
        cleaned["industry"] = raw_data.get("industry")
        cleaned["description"] = raw_data.get("description")
        cleaned["address"] = raw_data.get("address")
        
        cleaned["source"] = raw_data.get("source", "unknown")
        cleaned["confidence_score"] = raw_data.get("confidence_score", 0.5)
        
        return cleaned


