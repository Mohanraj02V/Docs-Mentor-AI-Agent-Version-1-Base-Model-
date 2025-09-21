from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import uuid

class ProcessingRequest(models.Model):
    """Store processing requests for caching and history"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cached', 'Cached from previous request'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    url = models.URLField(max_length=500)
    original_content = models.TextField(blank=True)
    processed_content = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    processing_time = models.FloatField(default=0)
    status = models.CharField(max_length=20, default='pending', choices=STATUS_CHOICES)
    error_message = models.TextField(blank=True)
    model_used = models.CharField(max_length=50, default='llama3.1:8b')
    content_hash = models.CharField(max_length=64, blank=True)  # For caching
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['content_hash']),
            models.Index(fields=['url']),
            models.Index(fields=['user', 'created_at']),
        ]
    
    def __str__(self):
        return f"ProcessingRequest: {self.url} - {self.status}"
    
    def save(self, *args, **kwargs):
        # Generate content hash for caching
        if self.original_content and not self.content_hash:
            import hashlib
            self.content_hash = hashlib.sha256(self.original_content.encode()).hexdigest()
        super().save(*args, **kwargs)


class BatchRequest(models.Model):
    """For processing multiple URLs at once"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    name = models.CharField(max_length=100)
    urls = models.TextField()  # JSON string of URLs
    status = models.CharField(max_length=20, default='pending', choices=ProcessingRequest.STATUS_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"BatchRequest: {self.name} - {self.status}"