import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional

from app.config import settings
from app.database import db
from app.utils.logger import logger


class ExportService:
    """Export leads to CSV and Excel formats"""

    def __init__(self):
        self.export_dir = Path(settings.export_dir)
        self.export_dir.mkdir(exist_ok=True)

    async def export_leads(
        self,
        format: str = "csv",
        filters: Optional[Dict] = None,
        limit: Optional[int] = None
    ) -> str:
        """
        Export leads to file
        
        Args:
            format: "csv" or "excel"
            filters: MongoDB query filters
            limit: Maximum number of leads to export
        
        Returns:
            Path to exported file
        """
        
        logger.info(f"📤 Exporting leads to {format.upper()}")

        # Fetch leads from database
        leads = await self._fetch_leads_for_export(filters, limit)

        if not leads:
            raise ValueError("No leads found matching criteria")

        # Convert to DataFrame
        df = self._leads_to_dataframe(leads)

        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"leads_export_{timestamp}.{format}"
        filepath = self.export_dir / filename

        # Export based on format
        if format == "csv":
            df.to_csv(filepath, index=False, encoding='utf-8')
        elif format == "excel":
            df.to_excel(filepath, index=False, engine='openpyxl')
        else:
            raise ValueError(f"Unsupported format: {format}")

        logger.info(f"✅ Exported {len(leads)} leads to {filepath}")

        return str(filepath)

    async def _fetch_leads_for_export(
        self,
        filters: Optional[Dict],
        limit: Optional[int]
    ) -> List[Dict]:
        """Fetch leads from database"""
        
        leads_collection = db.get_collection("leads")

        filters = filters or {}
        limit = limit or 10000  # Default max

        cursor = leads_collection.find(filters).limit(limit)

        leads = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            leads.append(doc)

        return leads

    def _leads_to_dataframe(self, leads: List[Dict]) -> pd.DataFrame:
        """Convert leads to pandas DataFrame with clean columns"""
        
        # Define column order
        columns = [
            "company_name",
            "email",
            "phone",
            "website",
            "linkedin_url",
            "industry",
            "country",
            "city",
            "company_size",
            "confidence_score",
            "status",
            "source",
            "created_at"
        ]

        # Create DataFrame
        df = pd.DataFrame(leads)

        # Keep only defined columns that exist
        existing_columns = [col for col in columns if col in df.columns]
        df = df[existing_columns]

        # Format datetime
        if "created_at" in df.columns:
            df["created_at"] = pd.to_datetime(df["created_at"]).dt.strftime("%Y-%m-%d %H:%M:%S")

        # Round confidence score
        if "confidence_score" in df.columns:
            df["confidence_score"] = df["confidence_score"].round(2)

        # Fill NaN values
        df = df.fillna("")

        return df

    def get_export_stats(self) -> Dict:
        """Get statistics about exported files"""
        
        files = list(self.export_dir.glob("leads_export_*"))

        return {
            "total_exports": len(files),
            "export_directory": str(self.export_dir),
            "recent_exports": [
                {
                    "filename": f.name,
                    "size_mb": f.stat().st_size / (1024 * 1024),
                    "created": datetime.fromtimestamp(f.stat().st_ctime).isoformat()
                }
                for f in sorted(files, key=lambda x: x.stat().st_ctime, reverse=True)[:5]
            ]
        }
