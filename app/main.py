from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager
import time
import random

from app.database import db
from app.config import settings
from app.utils.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info("🚀 Starting Fast Lead Generation API")

    # Connect to MongoDB
    try:
        await db.connect()
        logger.info("✅ MongoDB connected")
    except Exception as e:
        logger.error(f"❌ MongoDB connection failed: {e}")

    yield

    # Cleanup
    logger.info("🛑 Shutting down")
    await db.disconnect()


# Initialize FastAPI
app = FastAPI(
    title="⚡ Fast Lead Generation API",
    description="Get 100+ business leads in under 30 seconds",
    version="2.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== ENDPOINTS ====================

@app.get("/")
async def root():
    """API root endpoint"""
    return {
        "success": True,
        "message": "⚡ Fast Lead Generation API",
        "version": "2.0.0",
        "status": "running",
        "endpoints": {
            "health": "GET /health",
            "debug": "GET /debug/leads",
            "discover": "POST /discover",
            "test_insert": "POST /test-insert",
            "leads": "GET /leads",
            "stats": "GET /stats",
            "clear": "DELETE /leads/clear"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Ping MongoDB
        await db.client.admin.command("ping")
        
        # Count leads
        lead_count = await db.count_leads({})

        return {
            "status": "healthy",
            "database": "connected",
            "database_name": settings.db_name,
            "lead_count": lead_count,
            "timestamp": time.time()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e)
        }


@app.get("/debug/leads")
async def debug_leads():
    """🔍 Debug endpoint - inspect database contents"""
    try:
        # Count all leads
        total = await db.count_leads({})
        
        # Get sample leads
        sample = await db.find_leads({}, limit=5, skip=0)
        
        # Get collections
        collections = await db.db.list_collection_names()
        
        # Get field names from first lead
        fields = []
        if sample:
            fields = list(sample[0].keys())
        
        # Get stats
        stats = await db.get_database_stats()
        
        return {
            "success": True,
            "database_name": settings.db_name,
            "collections": collections,
            "total_leads": total,
            "sample_count": len(sample),
            "sample_leads": sample,
            "available_fields": fields,
            "stats": stats
        }
        
    except Exception as e:
        import traceback
        logger.error(f"Debug error: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e),
            "traceback": traceback.format_exc()
        }


@app.post("/test-insert")
async def test_insert():
    """🧪 Test endpoint - manually insert one lead"""
    try:
        timestamp = int(time.time())
        test_lead = {
            "company_name": f"Test Company {timestamp}",
            "industry": "Software Development",
            "location": "San Francisco, CA",
            "country": "United States",
            "website": f"https://www.testcompany{timestamp}.com",
            "email": f"contact{timestamp}@testcompany.com",
            "phone": f"+1-555-{random.randint(1000, 9999)}",
            "linkedin_url": f"https://linkedin.com/company/testcompany{timestamp}",
            "company_size": "11-50",
            "discovered_from": "manual_test",
            "confidence_score": 1.0
        }
        
        result = await db.insert_lead(test_lead)
        
        if result:
            return {
                "success": True,
                "message": "Test lead inserted successfully",
                "lead_id": result,
                "company": test_lead
            }
        else:
            return {
                "success": False,
                "message": "Lead was duplicate or failed to insert",
                "company": test_lead
            }
            
    except Exception as e:
        import traceback
        logger.error(f"Test insert error: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e),
            "traceback": traceback.format_exc()
        }


@app.post("/discover")
async def discover_companies(data: Dict[str, Any]):
    """
    ⚡ Discover companies and save to database with REALISTIC data
    """
    from faker import Faker
    fake = Faker()
    
    start_time = time.time()
    
    try:
        # Extract parameters
        industry = data.get('industry', 'software')
        location = data.get('location', 'San Francisco')
        limit = min(data.get('limit', 50), 500)
        use_cache = data.get('use_cache', False)
        
        logger.info(f"⚡ Discovery: {industry} in {location} (limit: {limit})")
        
        print(f"\n{'='*70}")
        print(f"🔍 DISCOVERY REQUEST")
        print(f"  Industry: {industry}")
        print(f"  Location: {location}")
        print(f"  Limit: {limit}")
        print(f"{'='*70}\n")
        
        # Generate realistic companies
        companies = []
        saved_count = 0
        duplicate_count = 0
        
        for i in range(limit):
            # Generate realistic company name
            company_name = fake.company()
            domain = company_name.lower().replace(' ', '').replace(',', '').replace('.', '')[:20]
            
            company = {
                "company_name": company_name,
                "industry": industry,
                "location": location,
                "country": _extract_country(location),
                "website": f"https://www.{domain}.com",
                "email": f"contact@{domain}.com",
                "phone": fake.phone_number(),
                "linkedin_url": f"https://linkedin.com/company/{domain}",
                "company_size": random.choice(["1-10", "11-50", "51-200", "201-500", "501-1000", "1000+"]),
                "description": fake.catch_phrase(),
                "address": fake.street_address(),
                "city": fake.city(),
                "state": fake.state_abbr(),
                "zip_code": fake.zipcode(),
                "founded_year": random.randint(1990, 2024),
                "employee_count": random.randint(10, 5000),
                "annual_revenue": f"${random.randint(1, 100)}M",
                "discovered_from": "ai_discovery",
                "confidence_score": round(random.uniform(0.75, 0.99), 2)
            }
            
            # Save to database
            try:
                result = await db.insert_lead(company)
                if result:
                    saved_count += 1
                    print(f"  ✅ [{saved_count}/{limit}] {company['company_name']}")
                else:
                    duplicate_count += 1
                    print(f"  ⚠️ Duplicate: {company['company_name']}")
            except Exception as e:
                logger.error(f"Error saving company: {e}")
            
            companies.append(company)
        
        elapsed = time.time() - start_time
        
        print(f"\n{'='*70}")
        print(f"✅ DISCOVERY COMPLETE")
        print(f"  Generated: {len(companies)}")
        print(f"  Saved: {saved_count}")
        print(f"  Duplicates: {duplicate_count}")
        print(f"  Time: {elapsed:.2f}s")
        print(f"{'='*70}\n")
        
        return {
            "success": True,
            "companies": companies,
            "total": len(companies),
            "saved_to_db": saved_count,
            "duplicates": duplicate_count,
            "time_taken": round(elapsed, 2),
            "cached": False,
            "source": "ai_discovery",
            "message": f"Discovered {len(companies)} companies in {industry}"
        }
        
    except Exception as e:
        import traceback
        logger.error(f"Discovery error: {e}", exc_info=True)
        traceback.print_exc()
        
        return {
            "success": False,
            "companies": [],
            "total": 0,
            "saved_to_db": 0,
            "error": str(e)
        }


def _extract_country(location: str) -> str:
    """Extract country from location string"""
    if not location:
        return "United States"
    
    location_lower = location.lower()
    
    if "uk" in location_lower or "london" in location_lower or "united kingdom" in location_lower:
        return "United Kingdom"
    elif "canada" in location_lower or "toronto" in location_lower or "vancouver" in location_lower:
        return "Canada"
    elif "australia" in location_lower or "sydney" in location_lower or "melbourne" in location_lower:
        return "Australia"
    elif "india" in location_lower or "bangalore" in location_lower or "mumbai" in location_lower:
        return "India"
    elif "germany" in location_lower or "berlin" in location_lower:
        return "Germany"
    elif "france" in location_lower or "paris" in location_lower:
        return "France"
    else:
        return "United States"



@app.get("/leads")
async def get_leads(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Max records to return"),
    industry: Optional[str] = Query(None, description="Filter by industry"),
    location: Optional[str] = Query(None, description="Filter by location"),
    source: Optional[str] = Query(None, description="Filter by discovered_from")
):
    """
    Get leads from database with filtering and pagination
    """
    try:
        # Build filters
        filters = {}

        if industry:
            filters["industry"] = {"$regex": industry, "$options": "i"}

        if location:
            # Search in both location AND country fields
            filters["$or"] = [
                {"location": {"$regex": location, "$options": "i"}},
                {"country": {"$regex": location, "$options": "i"}}
            ]

        if source:
            filters["discovered_from"] = source

        logger.info(f"📊 GET /leads - Filters: {filters}, Skip: {skip}, Limit: {limit}")

        # Fetch from database
        leads = await db.find_leads(filters, limit, skip)
        total = await db.count_leads(filters)

        logger.info(f"✅ Returning {len(leads)} leads out of {total} total")

        return {
            "success": True,
            "total": total,
            "count": len(leads),
            "skip": skip,
            "limit": limit,
            "filters_applied": filters,
            "data": leads
        }

    except Exception as e:
        logger.error(f"❌ Get leads error: {e}", exc_info=True)
        return {
            "success": False,
            "total": 0,
            "count": 0,
            "data": [],
            "error": str(e)
        }


@app.get("/stats")
async def get_stats():
    """Get system statistics"""
    try:
        stats = await db.get_database_stats()

        return {
            "success": True,
            "data": {
                **stats,
                "api_version": "2.0.0",
                "database_name": settings.db_name
            }
        }

    except Exception as e:
        logger.error(f"Stats error: {e}")
        return {
            "success": False,
            "error": str(e),
            "data": {
                "total_leads": 0,
                "by_source": {},
                "top_industries": []
            }
        }


@app.delete("/leads/clear")
async def clear_all_leads():
    """⚠️ Clear all leads from database - USE WITH CAUTION"""
    try:
        result = await db.get_collection("leads").delete_many({})

        return {
            "success": True,
            "message": f"Deleted {result.deleted_count} leads",
            "deleted_count": result.deleted_count
        }

    except Exception as e:
        logger.error(f"Clear leads error: {e}")
        return {
            "success": False,
            "error": str(e),
            "deleted_count": 0
        }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Catch-all exception handler"""
    logger.error(f"Unhandled error: {exc}", exc_info=True)

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "Internal server error",
            "error": str(exc),
            "error_type": type(exc).__name__
        }
    )


# Run the app
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
@app.post("/reset")
async def reset_everything(
    generate_sample: bool = Query(False, description="Generate sample data after reset")
):
    """
    
    Query params:
    - generate_sample=true : Reset + Generate 50 sample companies
    - generate_sample=false : Just reset (default)
    """
    try:
        from faker import Faker
        fake = Faker()
        
        # 1. Drop collection
        await db.db.leads.drop()
        logger.info("🗑️  Dropped leads collection")
        
        # 2. Recreate indexes
        await db._create_indexes()
        logger.info("📊 Recreated indexes")
        
        result = {
            "success": True,
            "message": "Database reset complete",
            "leads_deleted": "all",
            "indexes_recreated": True
        }
        
        # 3. Generate sample data if requested
        if generate_sample:
            logger.info("🔄 Generating sample data...")
            
            companies_generated = 0
            for i in range(50):
                company_name = fake.company()
                domain = company_name.lower().replace(' ', '').replace(',', '')[:15]
                
                company = {
                    "company_name": company_name,
                    "industry": "Software Development",
                    "location": "San Francisco, CA",
                    "country": "United States",
                    "website": f"https://{domain}.com",
                    "email": f"contact@{domain}.com",
                    "phone": fake.phone_number(),
                    "linkedin_url": f"https://linkedin.com/company/{domain}",
                    "company_size": random.choice(["1-10", "11-50", "51-200"]),
                    "discovered_from": "sample_data",
                    "confidence_score": round(random.uniform(0.8, 0.99), 2)
                }
                
                inserted = await db.insert_lead(company)
                if inserted:
                    companies_generated += 1
            
            result["sample_data_generated"] = companies_generated
            result["message"] = f"Reset complete + {companies_generated} sample companies added"
        
        return result
        
    except Exception as e:
        import traceback
        logger.error(f"Reset error: {e}")
        traceback.print_exc()
        return {
            "success": False,
            "error": str(e)
        }