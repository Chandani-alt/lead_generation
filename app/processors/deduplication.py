from typing import Dict, Optional
from app.database import db
from app.utils.logger import logger


class DeduplicationService:
    """Handle lead deduplication logic"""

    @staticmethod
    async def check_duplicate(lead_data: Dict) -> Optional[str]:
        """
        Check if lead already exists in database
        
        Returns:
            "email", "website", "linkedin", or None
        """
        
        leads_collection = db.get_collection("leads")

        # Check by email
        if lead_data.get("email"):
            existing = await leads_collection.find_one(
                {"email": lead_data["email"]}
            )
            if existing:
                logger.debug(f"Duplicate email: {lead_data['email']}")
                return "email"

        # Check by website
        if lead_data.get("website"):
            existing = await leads_collection.find_one(
                {"website": lead_data["website"]}
            )
            if existing:
                logger.debug(f"Duplicate website: {lead_data['website']}")
                return "website"

        # Check by LinkedIn URL
        if lead_data.get("linkedin_url"):
            existing = await leads_collection.find_one(
                {"linkedin_url": lead_data["linkedin_url"]}
            )
            if existing:
                logger.debug(f"Duplicate LinkedIn: {lead_data['linkedin_url']}")
                return "linkedin"

        return None

    @staticmethod
    async def filter_duplicates(leads: list) -> Dict[str, list]:
        """
        Filter list of leads for duplicates
        
        Returns:
            {
                "new": [...],
                "duplicates": [...]
            }
        """
        new_leads = []
        duplicates = []

        for lead in leads:
            duplicate_type = await DeduplicationService.check_duplicate(lead)
            
            if duplicate_type:
                lead["duplicate_reason"] = duplicate_type
                duplicates.append(lead)
            else:
                new_leads.append(lead)

        logger.info(
            f"Filtered leads: {len(new_leads)} new, {len(duplicates)} duplicates"
        )

        return {
            "new": new_leads,
            "duplicates": duplicates
        }
