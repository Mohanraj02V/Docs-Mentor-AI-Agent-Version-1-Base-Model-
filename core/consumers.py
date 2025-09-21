import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
import logging

logger = logging.getLogger(__name__)

class ProgressConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for progress updates"""
    
    async def connect(self):
        self.session_id = self.scope['session'].session_key
        if not self.session_id:
            # Create a session if one doesn't exist
            self.scope['session'].create()
            self.session_id = self.scope['session'].session_key
            
        self.group_name = f'session_{self.session_id}'
        
        # Join session group
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )
        
        await self.accept()
        logger.info(f"WebSocket connected for session: {self.session_id}")
    
    async def disconnect(self, close_code):
        # Leave session group
        await self.channel_layer.group_discard(
            self.group_name,
            self.channel_name
        )
        logger.info(f"WebSocket disconnected for session: {self.session_id}")
    
    async def receive(self, text_data):
        # Handle incoming messages (if needed)
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'ping':
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'message': 'pong'
                }))
                
        except json.JSONDecodeError:
            logger.warning("Received invalid JSON from WebSocket")
    
    async def progress_update(self, event):
        """Send progress update to client"""
        await self.send(text_data=json.dumps({
            'type': 'progress',
            'request_id': event['request_id'],
            'progress': event['progress'],
            'message': event['message'],
            'data': event.get('data', {})
        }))