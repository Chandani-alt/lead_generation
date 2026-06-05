import json
import hashlib
from typing import Optional, List, Dict
import redis.asyncio as redis

from app.config import settings
from app.utils.logger import logger


class CacheManager:
    """Redis-based cache for discovery results"""
    
    def __init__(self):
        self.redis_client = None
        self.ttl = settings.cache_ttl
    
    async def connect(self):
        """Connect to Redis"""
        try:
            self.redis_client = await redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True
            )
            await self.redis_client.ping()
            logger.info("✅ Redis cache connected")
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}")
            self.redis_client = None
    
    def _generate_cache_key(self, industry: str, location: str) -> str:
        """Generate cache key"""
        key = f"{industry}:{location}".lower()
        hash_key = hashlib.md5(key.encode()).hexdigest()
        return f"discovery:{hash_key}"
    
    async def get_discovery_cache(
        self,
        industry: str,
        location: str,
        limit: int
    ) -> Optional[List[Dict]]:
        """Get cached discovery results"""
        
        if not self.redis_client:
            return None
        
        try:
            cache_key = self._generate_cache_key(industry, location)
            cached_data = await self.redis_client.get(cache_key)
            
            if cached_data:
                companies = json.loads(cached_data)
                logger.info(f"⚡ Cache HIT: {len(companies)} companies")
                return companies[:limit]
        
        except Exception as e:
            logger.debug(f"Cache get error: {e}")
        
        return None
    
    async def set_discovery_cache(
        self,
        industry: str,
        location: str,
        companies: List[Dict]
    ):
        """Cache discovery results"""
        
        if not self.redis_client:
            return
        
        try:
            cache_key = self._generate_cache_key(industry, location)
            await self.redis_client.setex(
                cache_key,
                self.ttl,
                json.dumps(companies)
            )
            logger.info(f"✅ Cached {len(companies)} companies")
        
        except Exception as e:
            logger.debug(f"Cache set error: {e}")
    
    async def close(self):
        """Close Redis connection"""
        if self.redis_client:
            await self.redis_client.close()


# Global cache manager
cache_manager = CacheManager()
