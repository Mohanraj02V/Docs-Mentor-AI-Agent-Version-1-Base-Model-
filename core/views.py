'''
import json
import logging
import asyncio
import time
from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.views import View
from django.core.cache import cache
from asgiref.sync import sync_to_async, async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone
from channels.db import database_sync_to_async

from .models import ProcessingRequest, UserProfile, BatchRequest
from .utils.scrapers import ContentScraper
from .utils.chunkers import ContentChunker
from .utils.ai_processors import AIProcessor
from .utils.formatters import ContentFormatter
from .utils.cache import ContentCache

logger = logging.getLogger(__name__)

# Async database helper functions
@database_sync_to_async
def get_or_create_user_profile(user, model_name):
    profile, created = UserProfile.objects.get_or_create(user=user)
    if created:
        profile.preferred_model = model_name
        profile.save()
    return profile

@database_sync_to_async
def create_processing_request(user, url, model_name, status='pending'):
    return ProcessingRequest.objects.create(
        user=user,
        url=url,
        status=status,
        model_used=model_name
    )

@database_sync_to_async
def save_processing_request(processing_request):
    processing_request.save()

@database_sync_to_async
def get_user_profile(user):
    return UserProfile.objects.get(user=user)

@database_sync_to_async
def update_user_profile_stats(profile):
    profile.usage_count += 1
    profile.last_used = timezone.now()
    profile.save()

@database_sync_to_async
def get_processing_request(request_id):
    return ProcessingRequest.objects.get(id=request_id)

@database_sync_to_async
def create_batch_request(user, name, urls_json, status='pending'):
    return BatchRequest.objects.create(
        user=user,
        name=name,
        urls=urls_json,
        status=status
    )

@database_sync_to_async
def save_batch_request(batch_request):
    batch_request.save()

@database_sync_to_async
def get_user_processing_requests(user, limit=50):
    return list(ProcessingRequest.objects.filter(user=user).order_by('-created_at')[:limit])

# Create thread-safe versions of utility methods
@sync_to_async
def scraper_is_supported_url(url):
    scraper = ContentScraper()
    return scraper.is_supported_url(url)

@sync_to_async
def scraper_extract_main_content(url):
    scraper = ContentScraper()
    return scraper.extract_main_content(url)

@sync_to_async
def chunker_chunk_by_headings(content):
    chunker = ContentChunker()
    return chunker.chunk_by_headings(content)

@sync_to_async
def formatter_combine_chunks(chunks):
    formatter = ContentFormatter()
    return formatter.combine_chunks(chunks)

@sync_to_async
def formatter_markdown_to_html(markdown_text):
    formatter = ContentFormatter()
    return formatter.markdown_to_html(markdown_text)

@sync_to_async
def formatter_create_download_content(html_content, url):
    formatter = ContentFormatter()
    return formatter.create_download_content(html_content, url)

class IndexView(View):
    """Main page with URL input form"""
    def get(self, request):
        return render(request, 'core/index.html', {
            'models': ['llama3.1:8b', 'llama2:7b', 'codellama:7b']
        })


@method_decorator(csrf_exempt, name='dispatch')
class ProcessDocumentationView(View):
    """Process a documentation URL with progress tracking"""
    
    async def post(self, request):
        try:
            data = json.loads(request.body)
            url = data.get('url', '').strip()
            model_name = data.get('model', 'llama3.1:8b')
            session_key = request.session.session_key
            
            if not url:
                return JsonResponse({'error': 'URL is required'}, status=400)
            
            # Get or create user profile for authenticated users
            user = None
            if request.user.is_authenticated:
                user = request.user
                await get_or_create_user_profile(user, model_name)
            
            # Check cache first
            cache_manager = ContentCache()
            cached_result = await cache_manager.get_cached_content(url)
            
            if cached_result:
                # Return cached result
                processing_request = await create_processing_request(
                    user=user,
                    url=url,
                    model_name=model_name,
                    status='cached'
                )
                processing_request.original_content = cached_result['original_content']
                processing_request.processed_content = cached_result['processed_content']
                processing_request.processing_time = 0
                processing_request.content_hash = cached_result['content_hash']
                await save_processing_request(processing_request)
                
                return JsonResponse({
                    'success': True,
                    'request_id': str(processing_request.id),
                    'status': 'cached',
                    'message': 'Content served from cache'
                })
            
            # Create processing request
            processing_request = await create_processing_request(user, url, model_name)
            
            # Start async processing
            asyncio.create_task(self.process_content(processing_request, session_key))
            
            return JsonResponse({
                'success': True,
                'request_id': str(processing_request.id),
                'status': 'processing',
                'message': 'Processing started'
            })
            
        except Exception as e:
            logger.error(f"Error in process_documentation: {str(e)}")
            return JsonResponse({'error': f'Processing failed: {str(e)}'}, status=500)
    
    async def process_content(self, processing_request, session_key):
        """Async content processing with progress updates"""
        channel_layer = get_channel_layer()
        request_id = str(processing_request.id)
        
        try:
            # Update status to processing
            processing_request.status = 'processing'
            await save_processing_request(processing_request)
            
            # Send progress update
            await self.send_progress(channel_layer, session_key, request_id, 10, 'Extracting content from URL...')
            
            # Initialize utilities
            ai_processor = AIProcessor(processing_request.model_used)
            cache_manager = ContentCache()
            
            start_time = time.time()
            
            # Check if URL is supported - using async wrapper
            is_supported = await scraper_is_supported_url(processing_request.url)
            if not is_supported:
                raise Exception('URL is not from a supported documentation site')
            
            # Extract content - using async wrapper
            await self.send_progress(channel_layer, session_key, request_id, 25, 'Extracting content...')
            original_content = await scraper_extract_main_content(processing_request.url)
            
            if not original_content:
                raise Exception('Could not extract content from the URL')
            
            processing_request.original_content = original_content
            await save_processing_request(processing_request)
            
            # Chunk content - using async wrapper
            await self.send_progress(channel_layer, session_key, request_id, 40, 'Chunking content...')
            chunks = await chunker_chunk_by_headings(original_content)
            
            if not chunks:
                raise Exception('Content could not be chunked properly')
            
            # Process chunks with AI
            await self.send_progress(channel_layer, session_key, request_id, 50, 'Processing with AI...')
            
            # Create progress callback
            async def progress_callback(progress):
                await self.send_progress(
                    channel_layer, session_key, request_id, 
                    50 + progress * 0.4, 
                    f'AI processing: {progress:.1f}%'
                )
            
            processed_chunks = await ai_processor.process_chunks_parallel(
                chunks, 
                max_concurrent=2,
                progress_callback=progress_callback
            )
            
            # Combine and format results
            await self.send_progress(channel_layer, session_key, request_id, 90, 'Formatting results...')
            combined_markdown = await formatter_combine_chunks(processed_chunks)
            html_content = await formatter_markdown_to_html(combined_markdown)
            
            # Update processing request
            processing_time = time.time() - start_time
            processing_request.processed_content = html_content
            processing_request.processing_time = processing_time
            processing_request.status = 'completed'
            await save_processing_request(processing_request)
            
            # Cache the result
            await cache_manager.cache_content(
                processing_request.url,
                original_content,
                html_content,
                processing_request.content_hash
            )
            
            # Update user profile if authenticated
            if processing_request.user:
                profile = await get_user_profile(processing_request.user)
                await update_user_profile_stats(profile)
            
            # Send completion message
            await self.send_progress(
                channel_layer, session_key, request_id, 100, 
                'Processing complete!', 
                {'completed': True, 'processing_time': processing_time}
            )
            
        except Exception as e:
            logger.error(f"Error processing request {request_id}: {str(e)}")
            
            # Update processing request with error
            processing_request.status = 'failed'
            processing_request.error_message = str(e)
            await save_processing_request(processing_request)
            
            # Send error message
            await self.send_progress(
                channel_layer, session_key, request_id, 0, 
                f'Processing failed: {str(e)}', 
                {'error': True, 'error_message': str(e)}
            )
    
    async def send_progress(self, channel_layer, session_key, request_id, progress, message, extra_data=None):
        """Send progress update via WebSocket"""
        if not session_key:
            return
            
        data = {
            'type': 'progress.update',
            'request_id': request_id,
            'progress': progress,
            'message': message,
        }
        
        if extra_data:
            data.update(extra_data)
        
        try:
            await channel_layer.group_send(
                f"session_{session_key}",
                {
                    'type': 'progress_update',
                    'request_id': request_id,
                    'progress': progress,
                    'message': message,
                    'data': extra_data or {}
                }
            )
        except Exception as e:
            logger.error(f"Error sending progress update: {str(e)}")


class ResultView(View):
    """Display processing result"""
    async def get(self, request, request_id):
        try:
            processing_request = await get_processing_request(request_id)
            context = {
                'processing_request': processing_request,
                'original_url': processing_request.url
            }
            return render(request, 'core/result.html', context)
        except ProcessingRequest.DoesNotExist:
            return render(request, 'core/error.html', {'error': 'Request not found'})


class DownloadResultView(View):
    """Download processed result as Markdown"""
    async def get(self, request, request_id):
        try:
            processing_request = await get_processing_request(request_id)
            
            download_content = await formatter_create_download_content(
                processing_request.processed_content, 
                processing_request.url
            )
            
            response = HttpResponse(download_content, content_type='text/markdown')
            response['Content-Disposition'] = f'attachment; filename="simplified_documentation_{request_id}.md"'
            return response
            
        except ProcessingRequest.DoesNotExist:
            return HttpResponse('Request not found', status=404)


@method_decorator(login_required, name='dispatch')
class HistoryView(View):
    """View processing history for authenticated users"""
    async def get(self, request):
        requests = await get_user_processing_requests(request.user)
        return render(request, 'core/history.html', {'requests': requests})


@method_decorator(login_required, name='dispatch')
class BatchProcessView(View):
    """Process multiple URLs in batch"""
    
    async def post(self, request):
        try:
            data = json.loads(request.body)
            urls = data.get('urls', [])
            model_name = data.get('model', 'llama3.1:8b')
            batch_name = data.get('name', f'Batch {timezone.now().strftime("%Y-%m-%d %H:%M")}')
            
            if not urls:
                return JsonResponse({'error': 'URLs are required'}, status=400)
            
            # Create batch request
            batch_request = await create_batch_request(
                request.user,
                batch_name,
                json.dumps(urls),
                'pending'
            )
            
            # Start async batch processing
            asyncio.create_task(self.process_batch(batch_request, model_name))
            
            return JsonResponse({
                'success': True,
                'batch_id': str(batch_request.id),
                'message': 'Batch processing started'
            })
            
        except Exception as e:
            logger.error(f"Error in batch processing: {str(e)}")
            return JsonResponse({'error': f'Batch processing failed: {str(e)}'}, status=500)
    
    async def process_batch(self, batch_request, model_name):
        """Process a batch of URLs"""
        try:
            urls = json.loads(batch_request.urls)
            
            for i, url in enumerate(urls):
                # Process each URL
                processing_request = await create_processing_request(
                    batch_request.user, 
                    url, 
                    model_name
                )
                
                # Process the URL (simplified version)
                original_content = await scraper_extract_main_content(url)
                if original_content:
                    chunks = await chunker_chunk_by_headings(original_content)
                    if chunks:
                        ai_processor = AIProcessor(model_name)
                        processed_chunks = await ai_processor.process_chunks_parallel(chunks)
                        combined_markdown = await formatter_combine_chunks(processed_chunks)
                        html_content = await formatter_markdown_to_html(combined_markdown)
                        
                        processing_request.original_content = original_content
                        processing_request.processed_content = html_content
                        processing_request.status = 'completed'
                        await save_processing_request(processing_request)
            
            # Update batch request status
            batch_request.status = 'completed'
            batch_request.completed_at = timezone.now()
            await save_batch_request(batch_request)
            
        except Exception as e:
            logger.error(f"Error processing batch {batch_request.id}: {str(e)}")
            batch_request.status = 'failed'
            await save_batch_request(batch_request)
'''

import json
import logging
import time
from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.views import View
from django.core.cache import cache
from django.utils import timezone

from .models import ProcessingRequest, BatchRequest
from .utils.scrapers import ContentScraper
from .utils.chunkers import ContentChunker
from .utils.ai_processors import AIProcessor
from .utils.formatters import ContentFormatter
from .utils.cache import ContentCache

logger = logging.getLogger(__name__)

class IndexView(View):
    """Main page with URL input form"""
    def get(self, request):
        return render(request, 'core/index.html', {
            'models': ['llama3.1:8b', 'llama2:7b', 'codellama:7b']
        })


@method_decorator(csrf_exempt, name='dispatch')
class ProcessDocumentationView(View):
    """Process a documentation URL"""
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            url = data.get('url', '').strip()
            model_name = data.get('model', 'llama3.1:8b')
            
            if not url:
                return JsonResponse({'error': 'URL is required'}, status=400)
            
            # Set user to None or authenticated user
            user = request.user if request.user.is_authenticated else None
            
            # Check cache first
            cache_manager = ContentCache()
            cached_result = cache_manager.get_cached_content(url)
            
            if cached_result:
                # Return cached result
                processing_request = ProcessingRequest.objects.create(
                    user=user,
                    url=url,
                    model_used=model_name,
                    status='cached'
                )
                processing_request.original_content = cached_result['original_content']
                processing_request.processed_content = cached_result['processed_content']
                processing_request.processing_time = 0
                processing_request.content_hash = cached_result['content_hash']
                processing_request.save()
                
                return JsonResponse({
                    'success': True,
                    'request_id': str(processing_request.id),
                    'status': 'cached',
                    'message': 'Content served from cache'
                })
            
            # Create processing request
            processing_request = ProcessingRequest.objects.create(
                user=user,
                url=url,
                model_used=model_name,
                status='processing'
            )
            
            # Process content synchronously
            result = self.process_content(processing_request)
            
            if result['success']:
                return JsonResponse({
                    'success': True,
                    'request_id': str(processing_request.id),
                    'status': 'completed',
                    'message': 'Processing complete'
                })
            else:
                return JsonResponse({
                    'error': result['error'],
                    'request_id': str(processing_request.id)
                }, status=500)
            
        except Exception as e:
            logger.error(f"Error in process_documentation: {str(e)}")
            return JsonResponse({'error': f'Processing failed: {str(e)}'}, status=500)
    
    def process_content(self, processing_request):
        """Synchronous content processing"""
        try:
            # Initialize utilities
            scraper = ContentScraper()
            chunker = ContentChunker()
            ai_processor = AIProcessor(processing_request.model_used)
            formatter = ContentFormatter()
            cache_manager = ContentCache()
            
            start_time = time.time()
            
            # Check if URL is supported
            if not scraper.is_supported_url(processing_request.url):
                raise Exception('URL is not from a supported documentation site')
            
            # Extract content
            original_content = scraper.extract_main_content(processing_request.url)
            
            if not original_content:
                raise Exception('Could not extract content from the URL')
            
            processing_request.original_content = original_content
            processing_request.save()
            
            # Chunk content
            chunks = chunker.chunk_by_headings(original_content)
            
            if not chunks:
                raise Exception('Content could not be chunked properly')
            
            # Process chunks with AI
            processed_chunks = []
            total_chunks = len(chunks)
            
            for i, chunk in enumerate(chunks):
                try:
                    result = ai_processor.process_chunk(chunk)
                    processed_chunks.append(result)
                    
                    # Update progress
                    progress = (i + 1) / total_chunks * 100
                    logger.info(f"Processed chunk {i+1}/{total_chunks} - {progress:.1f}%")
                    
                except Exception as e:
                    logger.error(f"Error processing chunk {i}: {str(e)}")
                    processed_chunks.append(f"Error processing this section: {str(e)}")
            
            # Combine and format results
            combined_markdown = formatter.combine_chunks(processed_chunks)
            html_content = formatter.markdown_to_html(combined_markdown)
            
            # Update processing request
            processing_time = time.time() - start_time
            processing_request.processed_content = html_content
            processing_request.processing_time = processing_time
            processing_request.status = 'completed'
            processing_request.save()
            
            # Cache the result
            cache_manager.cache_content(
                processing_request.url,
                original_content,
                html_content,
                processing_request.content_hash
            )
            
            return {'success': True}
            
        except Exception as e:
            logger.error(f"Error processing request {processing_request.id}: {str(e)}")
            
            # Update processing request with error
            processing_request.status = 'failed'
            processing_request.error_message = str(e)
            processing_request.save()
            
            return {'success': False, 'error': str(e)}


class ResultView(View):
    """Display processing result"""
    def get(self, request, request_id):
        try:
            processing_request = ProcessingRequest.objects.get(id=request_id)
            context = {
                'processing_request': processing_request,
                'original_url': processing_request.url
            }
            return render(request, 'core/result.html', context)
        except ProcessingRequest.DoesNotExist:
            return render(request, 'core/error.html', {'error': 'Request not found'})


class DownloadResultView(View):
    """Download processed result as Markdown"""
    def get(self, request, request_id):
        try:
            processing_request = ProcessingRequest.objects.get(id=request_id)
            formatter = ContentFormatter()
            
            download_content = formatter.create_download_content(
                processing_request.processed_content, 
                processing_request.url
            )
            
            response = HttpResponse(download_content, content_type='text/markdown')
            response['Content-Disposition'] = f'attachment; filename="simplified_documentation_{request_id}.md"'
            return response
            
        except ProcessingRequest.DoesNotExist:
            return HttpResponse('Request not found', status=404)


@method_decorator(login_required, name='dispatch')
class HistoryView(View):
    """View processing history for authenticated users"""
    def get(self, request):
        requests = ProcessingRequest.objects.filter(user=request.user).order_by('-created_at')[:50]
        return render(request, 'core/history.html', {'requests': requests})


@method_decorator(login_required, name='dispatch')
class BatchProcessView(View):
    """Process multiple URLs in batch"""
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            urls = data.get('urls', [])
            model_name = data.get('model', 'llama3.1:8b')
            batch_name = data.get('name', f'Batch {timezone.now().strftime("%Y-%m-%d %H:%M")}')
            
            if not urls:
                return JsonResponse({'error': 'URLs are required'}, status=400)
            
            # Create batch request
            batch_request = BatchRequest.objects.create(
                user=request.user,
                name=batch_name,
                urls=json.dumps(urls),
                status='pending'
            )
            
            # Start processing in background
            self.process_batch(batch_request, model_name)
            
            return JsonResponse({
                'success': True,
                'batch_id': str(batch_request.id),
                'message': 'Batch processing started'
            })
            
        except Exception as e:
            logger.error(f"Error in batch processing: {str(e)}")
            return JsonResponse({'error': f'Batch processing failed: {str(e)}'}, status=500)
    
    def process_batch(self, batch_request, model_name):
        """Process a batch of URLs"""
        try:
            urls = json.loads(batch_request.urls)
            
            for url in urls:
                # Process each URL
                processing_request = ProcessingRequest.objects.create(
                    user=batch_request.user,
                    url=url,
                    model_used=model_name,
                    status='processing'
                )
                
                # Process the URL
                scraper = ContentScraper()
                chunker = ContentChunker()
                ai_processor = AIProcessor(model_name)
                formatter = ContentFormatter()
                
                original_content = scraper.extract_main_content(url)
                if original_content:
                    chunks = chunker.chunk_by_headings(original_content)
                    if chunks:
                        processed_chunks = []
                        for chunk in chunks:
                            result = ai_processor.process_chunk(chunk)
                            processed_chunks.append(result)
                        
                        combined_markdown = formatter.combine_chunks(processed_chunks)
                        html_content = formatter.markdown_to_html(combined_markdown)
                        
                        processing_request.original_content = original_content
                        processing_request.processed_content = html_content
                        processing_request.status = 'completed'
                        processing_request.save()
            
            # Update batch request status
            batch_request.status = 'completed'
            batch_request.completed_at = timezone.now()
            batch_request.save()
            
        except Exception as e:
            logger.error(f"Error processing batch {batch_request.id}: {str(e)}")
            batch_request.status = 'failed'
            batch_request.save()