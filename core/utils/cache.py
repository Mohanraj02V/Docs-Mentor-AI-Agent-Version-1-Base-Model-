''''
import hashlib
from django.core.cache import cache
from django.conf import settings
import logging
import time
from asgiref.sync import sync_to_async

logger = logging.getLogger(__name__)

class ContentCache:
    """Handles content caching to avoid reprocessing"""
    
    def __init__(self):
        self.cache_timeout = settings.CONTENT_CACHE_TIMEOUT
    
    def generate_content_hash(self, content):
        """Generate SHA256 hash for content"""
        return hashlib.sha256(content.encode()).hexdigest()
    
    async def get_cached_content(self, url):
        """Get cached content for a URL if exists"""
        try:
            content_hash = self.generate_content_hash(url)
            cache_key = f"content_{content_hash}"
            
            # Use sync_to_async for cache operations
            cached_data = await sync_to_async(cache.get)(cache_key)
            
            if cached_data:
                logger.info(f"Cache hit for URL: {url}")
                return cached_data
            
            logger.info(f"Cache miss for URL: {url}")
            return None
            
        except Exception as e:
            logger.error(f"Error accessing cache: {e}")
            return None
    
    async def cache_content(self, url, original_content, processed_content, content_hash=None):
        """Cache processed content"""
        try:
            if not content_hash:
                content_hash = self.generate_content_hash(original_content)
            
            cache_key = f"content_{content_hash}"
            cache_data = {
                'url': url,
                'original_content': original_content,
                'processed_content': processed_content,
                'content_hash': content_hash,
                'cached_at': time.time()
            }
            
            # Use sync_to_async for cache operations
            await sync_to_async(cache.set)(cache_key, cache_data, timeout=self.cache_timeout)
            logger.info(f"Content cached for URL: {url}")
            
        except Exception as e:
            logger.error(f"Error caching content: {e}")
            '''

import hashlib
from django.core.cache import cache
from django.conf import settings
import logging
import time

logger = logging.getLogger(__name__)

class ContentCache:
    """Handles content caching to avoid reprocessing"""
    
    def __init__(self):
        self.cache_timeout = settings.CONTENT_CACHE_TIMEOUT
    
    def generate_content_hash(self, content):
        """Generate SHA256 hash for content"""
        return hashlib.sha256(content.encode()).hexdigest()
    
    def get_cached_content(self, url):
        """Get cached content for a URL if exists"""
        try:
            content_hash = self.generate_content_hash(url)
            cache_key = f"content_{content_hash}"
            cached_data = cache.get(cache_key)
            
            if cached_data:
                logger.info(f"Cache hit for URL: {url}")
                return cached_data
            
            logger.info(f"Cache miss for URL: {url}")
            return None
            
        except Exception as e:
            logger.error(f"Error accessing cache: {e}")
            return None
    
    def cache_content(self, url, original_content, processed_content, content_hash=None):
        """Cache processed content"""
        try:
            if not content_hash:
                content_hash = self.generate_content_hash(original_content)
            
            cache_key = f"content_{content_hash}"
            cache_data = {
                'url': url,
                'original_content': original_content,
                'processed_content': processed_content,
                'content_hash': content_hash,
                'cached_at': time.time()
            }
            
            cache.set(cache_key, cache_data, timeout=self.cache_timeout)
            logger.info(f"Content cached for URL: {url}")
            
        except Exception as e:
            logger.error(f"Error caching content: {e}")