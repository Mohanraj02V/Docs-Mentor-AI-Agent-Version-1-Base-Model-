'''
import ollama
import asyncio
from typing import List, Callable
import time
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

class AIProcessor:
    """Handles AI processing of content chunks with multiple model support"""
    
    def __init__(self, model_name=None):
        self.model_name = model_name or settings.DEFAULT_OLLAMA_MODEL
        self.available_models = self.get_available_models()
        
        # Validate model
        if self.model_name not in self.available_models:
            logger.warning(f"Model {self.model_name} not available, using default")
            self.model_name = settings.DEFAULT_OLLAMA_MODEL
        
        self.system_prompt = """
        You are a senior software engineer and a world-class teacher. Your task is to explain highly technical concepts in simple, easy-to-understand language. Always follow these rules:

        1. **Rewrite the provided text clearly and concisely.**
        2. **Create a simple real-world analogy to explain the concept.**
        3. **Provide a practical, relevant code example in Python. Explain the code briefly.**
        4. **Output your answer in structured Markdown using these headings:**
           - ### Simplified Explanation
           - ### Real-World Analogy
           - ### Code Example

        Only respond with the simplified guide. Do not repeat the original text or acknowledge this request.
        """
    
    def get_available_models(self):
        """Get list of available Ollama models"""
        try:
            models = ollama.list()
            return [model['name'] for model in models.get('models', [])]
        except Exception as e:
            logger.error(f"Error getting available models: {e}")
            return settings.OLLAMA_MODELS
    
    async def process_chunk(self, chunk_text: str, retries: int = 3) -> str:
        """Process a single chunk of text with the AI model with retry logic"""
        if not chunk_text or len(chunk_text.strip()) < 50:
            return ""
        
        user_prompt = f"Please process the following technical documentation text:\n\n{chunk_text}"
        
        for attempt in range(retries):
            try:
                response = await asyncio.to_thread(
                    ollama.chat,
                    model=self.model_name,
                    messages=[
                        {'role': 'system', 'content': self.system_prompt},
                        {'role': 'user', 'content': user_prompt}
                    ],
                    options={
                        'temperature': 0.7,
                        'top_p': 0.9,
                        'num_predict': 512
                    }
                )
                return response['message']['content']
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1} failed for chunk: {e}")
                if attempt == retries - 1:
                    logger.error(f"All retries failed for chunk: {e}")
                    return f"Error processing this section: {str(e)}"
                await asyncio.sleep(1 * (attempt + 1))  # Exponential backoff
    
    async def process_chunks_parallel(self, chunks: List[str], max_concurrent: int = 2, 
                                    progress_callback: Callable = None) -> List[str]:
        """Process multiple chunks in parallel with progress tracking"""
        if not chunks:
            return []
        
        results = [""] * len(chunks)
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def process_with_semaphore(index, chunk):
            async with semaphore:
                result = await self.process_chunk(chunk)
                results[index] = result
                
                # Report progress if callback provided
                if progress_callback:
                    progress = (index + 1) / len(chunks) * 100
                    await progress_callback(progress)
                
                return result
        
        tasks = []
        for i, chunk in enumerate(chunks):
            tasks.append(process_with_semaphore(i, chunk))
        
        await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle exceptions
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                results[i] = f"Error: {str(result)}"
        
        return results


class ModelManager:
    """Manage multiple AI models"""
    
    def __init__(self):
        self.processors = {}
        
    def get_processor(self, model_name=None):
        """Get or create a processor for the specified model"""
        if model_name not in self.processors:
            self.processors[model_name] = AIProcessor(model_name)
        return self.processors[model_name]
    
    def get_available_models(self):
        """Get available models"""
        if not self.processors:
            # Initialize with default model to get available models
            processor = AIProcessor()
            return processor.available_models
        return list(self.processors.keys())


# Global model manager
model_manager = ModelManager()
'''

import ollama
import time
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

class AIProcessor:
    """Handles AI processing of content chunks with multiple model support"""
    
    def __init__(self, model_name=None):
        self.model_name = model_name or settings.DEFAULT_OLLAMA_MODEL
        self.available_models = self.get_available_models()
        
        # Validate model
        if self.model_name not in self.available_models:
            logger.warning(f"Model {self.model_name} not available, using default")
            self.model_name = settings.DEFAULT_OLLAMA_MODEL
        
        self.system_prompt = """
        You are a senior software engineer and a world-class teacher. Your task is to explain highly technical concepts in simple, easy-to-understand language. Always follow these rules:

        1. **Rewrite the provided text clearly and concisely.**
        2. **Create a simple real-world analogy to explain the concept.**
        3. **Provide a practical, relevant code example in Python. Explain the code briefly.**
        4. **Output your answer in structured Markdown using these headings:**
           - ### Simplified Explanation
           - ### Real-World Analogy
           - ### Code Example

        Only respond with the simplified guide. Do not repeat the original text or acknowledge this request.
        """
    
    def get_available_models(self):
        """Get list of available Ollama models"""
        try:
            models = ollama.list()
            return [model['name'] for model in models.get('models', [])]
        except Exception as e:
            logger.error(f"Error getting available models: {e}")
            return settings.OLLAMA_MODELS
    
    def process_chunk(self, chunk_text: str, retries: int = 3) -> str:
        """Process a single chunk of text with the AI model with retry logic"""
        if not chunk_text or len(chunk_text.strip()) < 50:
            return ""
        
        user_prompt = f"Please process the following technical documentation text:\n\n{chunk_text}"
        
        for attempt in range(retries):
            try:
                response = ollama.chat(
                    model=self.model_name,
                    messages=[
                        {'role': 'system', 'content': self.system_prompt},
                        {'role': 'user', 'content': user_prompt}
                    ],
                    options={
                        'temperature': 0.7,
                        'top_p': 0.9,
                        'num_predict': 512
                    }
                )
                return response['message']['content']
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1} failed for chunk: {e}")
                if attempt == retries - 1:
                    logger.error(f"All retries failed for chunk: {e}")
                    return f"Error processing this section: {str(e)}"
                time.sleep(1 * (attempt + 1))  # Exponential backoff
    
    def process_chunks(self, chunks: list, progress_callback=None) -> list:
        """Process multiple chunks sequentially"""
        if not chunks:
            return []
        
        results = []
        total_chunks = len(chunks)
        
        for i, chunk in enumerate(chunks):
            result = self.process_chunk(chunk)
            results.append(result)
            
            # Call progress callback if provided
            if progress_callback:
                progress = (i + 1) / total_chunks * 100
                progress_callback(progress, f"Processed chunk {i+1}/{total_chunks}")
        
        return results


class ModelManager:
    """Manage multiple AI models"""
    
    def __init__(self):
        self.processors = {}
        
    def get_processor(self, model_name=None):
        """Get or create a processor for the specified model"""
        if model_name not in self.processors:
            self.processors[model_name] = AIProcessor(model_name)
        return self.processors[model_name]
    
    def get_available_models(self):
        """Get available models"""
        if not self.processors:
            # Initialize with default model to get available models
            processor = AIProcessor()
            return processor.available_models
        return list(self.processors.keys())


# Global model manager
model_manager = ModelManager()