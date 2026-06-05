from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, TEXT, IndexModel
from pymongo.errors import DuplicateKeyError
from typing import Optional, Dict, Any, List
from datetime import datetime
from bson import ObjectId

from app.config import settings
from app.utils.logger import logger


class Database:
    """MongoDB database manager with connection pooling and error handling"""

    def __init__(self):
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[AsyncIOMotorDatabase] = None

    async def connect(self):
        """Establish MongoDB connection with proper configuration"""
        try:
            self.client = AsyncIOMotorClient(
                settings.mongodb_url,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=10000,
                maxPoolSize=100,
                minPoolSize=10,
                retryWrites=True,
                retryReads=True
            )

            # Verify connection
            await self.client.admin.command("ping")

            self.db = self.client[settings.db_name]

            # Create indexes
            await self._create_indexes()

            logger.info(f"✅ MongoDB connected: {settings.db_name}")

        except Exception as e:
            logger.error(f"❌ MongoDB connection failed: {e}")
            raise

    async def disconnect(self):
        """Close MongoDB connection gracefully"""
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")

    async def _create_indexes(self):
        """Create optimized indexes for lead collection"""
        leads = self.db.leads

        indexes = [
            # Text search index
            IndexModel(
                [("company_name", TEXT), ("industry", TEXT)],
                name="text_search_idx"
            ),

            # Unique constraints for deduplication
            IndexModel(
                [("email", ASCENDING)],
                unique=True,
                sparse=True,
                name="email_unique_idx"
            ),

            IndexModel(
                [("website", ASCENDING)],
                unique=True,
                sparse=True,
                name="website_unique_idx"
            ),

            IndexModel(
                [("linkedin_url", ASCENDING)],
                unique=True,
                sparse=True,
                name="linkedin_unique_idx"
            ),

            # Query optimization indexes
            IndexModel(
                [("industry", ASCENDING)],
                name="industry_idx"
            ),

            IndexModel(
                [("location", ASCENDING)],
                name="location_idx"
            ),

            IndexModel(
                [("country", ASCENDING)],
                name="country_idx"
            ),

            IndexModel(
                [("discovered_from", ASCENDING)],
                name="source_idx"
            ),

            IndexModel(
                [("created_at", ASCENDING)],
                name="created_at_idx"
            ),

            IndexModel(
                [("confidence_score", ASCENDING)],
                name="confidence_idx"
            ),

            # Compound indexes
            IndexModel(
                [("industry", ASCENDING), ("country", ASCENDING)],
                name="industry_country_idx"
            ),

            IndexModel(
                [("industry", ASCENDING), ("location", ASCENDING)],
                name="industry_location_idx"
            )
        ]

        try:
            await leads.create_indexes(indexes)
            logger.info("✅ Database indexes created")
        except Exception as e:
            logger.warning(f"⚠️ Index creation warning: {e}")

    def get_collection(self, name: str):
        """Get collection with connection check"""
        if self.db is None:
            raise RuntimeError("Database not connected")
        return self.db[name]

    def _serialize_document(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        """Convert MongoDB document to JSON-serializable format"""
        if not doc:
            return doc
        
        # Convert ObjectId to string
        if "_id" in doc and isinstance(doc["_id"], ObjectId):
            doc["_id"] = str(doc["_id"])
        
        # Convert datetime to ISO string
        for key, value in doc.items():
            if isinstance(value, datetime):
                doc[key] = value.isoformat()
            elif isinstance(value, ObjectId):
                doc[key] = str(value)
        
        return doc

    async def insert_lead(self, lead_data: Dict[str, Any]) -> Optional[str]:
        """Insert lead with duplicate handling"""
        try:
            # Make a copy to avoid modifying original
            data = lead_data.copy()
            
            # Remove _id if present (let MongoDB generate it)
            if "_id" in data:
                del data["_id"]
            
            # Add timestamp
            data["created_at"] = datetime.utcnow()
            
            # Insert
            result = await self.db.leads.insert_one(data)
            
            logger.debug(f"✅ Inserted lead: {data.get('company_name')} - ID: {result.inserted_id}")
            return str(result.inserted_id)

        except DuplicateKeyError as e:
            # Extract which field caused the duplicate
            error_msg = str(e)
            if "email" in error_msg:
                logger.debug(f"⚠️ Duplicate email: {lead_data.get('email')}")
            elif "website" in error_msg:
                logger.debug(f"⚠️ Duplicate website: {lead_data.get('website')}")
            elif "linkedin_url" in error_msg:
                logger.debug(f"⚠️ Duplicate LinkedIn: {lead_data.get('linkedin_url')}")
            else:
                logger.debug(f"⚠️ Duplicate key: {lead_data.get('company_name')}")
            return None

        except Exception as e:
            logger.error(f"❌ Failed to insert lead: {e}")
            return None

    async def bulk_insert_leads(self, leads: List[Dict[str, Any]]) -> Dict[str, int]:
        """Bulk insert with detailed statistics"""
        inserted = 0
        duplicates = 0
        errors = 0

        for lead in leads:
            result = await self.insert_lead(lead)
            if result:
                inserted += 1
            elif result is None:
                duplicates += 1
            else:
                errors += 1

        return {
            "inserted": inserted,
            "duplicates": duplicates,
            "errors": errors,
            "total": len(leads)
        }

    async def find_leads(
        self,
        filters: Dict[str, Any] = None,
        limit: int = 100,
        skip: int = 0
    ) -> List[Dict[str, Any]]:
        """Find leads with pagination - Returns JSON-serializable data"""
        if filters is None:
            filters = {}

        try:
            logger.debug(f"🔍 Querying leads: filters={filters}, skip={skip}, limit={limit}")

            cursor = self.db.leads.find(filters).skip(skip).limit(limit)
            leads = []

            async for doc in cursor:
                # Serialize document
                serialized_doc = self._serialize_document(doc)
                leads.append(serialized_doc)

            logger.info(f"✅ Retrieved {len(leads)} leads")
            return leads

        except Exception as e:
            logger.error(f"❌ Error in find_leads: {e}", exc_info=True)
            return []

    async def count_leads(self, filters: Dict[str, Any] = None) -> int:
        """Count leads matching filters"""
        if filters is None:
            filters = {}

        try:
            count = await self.db.leads.count_documents(filters)
            logger.debug(f"📊 Count for filters {filters}: {count}")
            return count
        except Exception as e:
            logger.error(f"❌ Error counting leads: {e}")
            return 0

    async def find_one_lead(self, filters: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Find a single lead"""
        try:
            doc = await self.db.leads.find_one(filters)
            if doc:
                return self._serialize_document(doc)
            return None
        except Exception as e:
            logger.error(f"❌ Error finding lead: {e}")
            return None

    async def update_lead(
        self,
        lead_id: str,
        update_data: Dict[str, Any]
    ) -> bool:
        """Update a lead by ID"""
        try:
            # Make a copy
            data = update_data.copy()
            data["updated_at"] = datetime.utcnow()
            
            result = await self.db.leads.update_one(
                {"_id": ObjectId(lead_id)},
                {"$set": data}
            )
            
            return result.modified_count > 0
            
        except Exception as e:
            logger.error(f"❌ Error updating lead: {e}")
            return False

    async def delete_lead(self, lead_id: str) -> bool:
        """Delete a lead by ID"""
        try:
            result = await self.db.leads.delete_one({"_id": ObjectId(lead_id)})
            return result.deleted_count > 0
            
        except Exception as e:
            logger.error(f"❌ Error deleting lead: {e}")
            return False

    async def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        try:
            total_leads = await self.db.leads.count_documents({})
            
            # Get stats by source
            source_pipeline = [
                {"$group": {"_id": "$discovered_from", "count": {"$sum": 1}}}
            ]
            
            sources = {}
            async for doc in self.db.leads.aggregate(source_pipeline):
                sources[doc["_id"] or "unknown"] = doc["count"]
            
            # Get stats by industry (top 10)
            industry_pipeline = [
                {"$group": {"_id": "$industry", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
                {"$limit": 10}
            ]
            
            industries = []
            async for doc in self.db.leads.aggregate(industry_pipeline):
                if doc["_id"]:
                    industries.append({
                        "industry": doc["_id"],
                        "count": doc["count"]
                    })
            
            return {
                "total_leads": total_leads,
                "by_source": sources,
                "top_industries": industries
            }
            
        except Exception as e:
            logger.error(f"❌ Error getting stats: {e}")
            return {
                "total_leads": 0,
                "by_source": {},
                "top_industries": []
            }


# Global database instance
db = Database()
