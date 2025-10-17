"""
Real-time Face Recognition Pipeline with WebSocket Support
"""

import asyncio
import cv2
import numpy as np
import json
import base64
import os
import sys
from datetime import datetime
from typing import Dict, List, Optional
import aiohttp
from aiohttp import web, WSMsgType

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from integration_layer import FaceRecognitionIntegrator, get_integrator

class RealTimeProcessor:
    """Real-time face recognition processing pipeline"""

    def __init__(self, camera_id: str, stream_url: str):
        self.camera_id = camera_id
        self.stream_url = stream_url
        self.integrator = get_integrator()
        self.is_running = False
        self.cap = None
        self.websocket_clients = set()

    async def start(self):
        """Start real-time processing"""
        self.is_running = True
        self.cap = cv2.VideoCapture(self.stream_url)

        if not self.cap.isOpened():
            raise Exception(f"Could not open camera stream: {self.stream_url}")

        # Start processing loop
        asyncio.create_task(self._processing_loop())

    async def stop(self):
        """Stop real-time processing"""
        self.is_running = False
        if self.cap:
            self.cap.release()

    async def _processing_loop(self):
        """Main processing loop"""
        while self.is_running:
            try:
                ret, frame = self.cap.read()
                if not ret:
                    await asyncio.sleep(0.1)
                    continue

                # Process frame through integrator
                results = await self.integrator.process_face_detection(frame, self.camera_id)

                # Broadcast results to WebSocket clients
                await self.broadcast_results(results)

                # Small delay to prevent overwhelming the system
                await asyncio.sleep(0.033)  # ~30 FPS

            except Exception as e:
                print(f"Processing error for camera {self.camera_id}: {e}")
                await asyncio.sleep(1)

    async def broadcast_results(self, results: List[Dict]):
        """Broadcast results to WebSocket clients"""
        if not self.websocket_clients:
            return

        message = {
            'type': 'detection_results',
            'camera_id': self.camera_id,
            'timestamp': datetime.now().isoformat(),
            'results': results
        }

        # Send to all connected clients
        disconnected_clients = set()
        for client in self.websocket_clients:
            try:
                await client.send_str(json.dumps(message))
            except Exception as e:
                print(f"WebSocket error: {e}")
                disconnected_clients.add(client)

        # Remove disconnected clients
        self.websocket_clients -= disconnected_clients

    async def add_websocket_client(self, websocket):
        """Add WebSocket client"""
        self.websocket_clients.add(websocket)

    async def remove_websocket_client(self, websocket):
        """Remove WebSocket client"""
        self.websocket_clients.discard(websocket)

class WebSocketServer:
    """WebSocket server for real-time communication"""

    def __init__(self, host: str = 'localhost', port: int = 8765):
        self.host = host
        self.port = port
        self.processors: Dict[str, RealTimeProcessor] = {}
        self.websocket_clients: set = set()

    async def start(self):
        """Start WebSocket server"""
        app = web.Application()
        app.router.add_get('/ws', self.websocket_handler)
        app.router.add_static('/', path='.', name='static')

        runner = web.AppRunner(app)
        await runner.setup()

        site = web.TCPSite(runner, self.host, self.port)
        await site.start()

        print(f"✓ WebSocket server started on ws://{self.host}:{self.port}/ws")

    async def websocket_handler(self, request):
        """Handle WebSocket connections"""
        ws = web.WebSocketResponse()
        await ws.prepare(request)

        # Add to global clients
        self.websocket_clients.add(ws)

        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    await self.handle_message(ws, json.loads(msg.data))
                elif msg.type == WSMsgType.ERROR:
                    print(f'WebSocket error: {ws.exception()}')

        finally:
            self.websocket_clients.discard(ws)

        return ws

    async def handle_message(self, websocket, message: Dict):
        """Handle incoming WebSocket messages"""
        msg_type = message.get('type')

        if msg_type == 'start_camera':
            await self.start_camera_processor(message)
        elif msg_type == 'stop_camera':
            await self.stop_camera_processor(message)
        elif msg_type == 'frame_data':
            await self.process_frame_data(websocket, message)

    async def start_camera_processor(self, message: Dict):
        """Start camera processor"""
        camera_id = message['camera_id']
        stream_url = message['stream_url']

        if camera_id in self.processors:
            await self.processors[camera_id].stop()

        processor = RealTimeProcessor(camera_id, stream_url)
        self.processors[camera_id] = processor

        try:
            await processor.start()
            await self.broadcast_to_clients({
                'type': 'camera_started',
                'camera_id': camera_id,
                'status': 'success'
            })
        except Exception as e:
            await self.broadcast_to_clients({
                'type': 'camera_started',
                'camera_id': camera_id,
                'status': 'error',
                'error': str(e)
            })

    async def stop_camera_processor(self, message: Dict):
        """Stop camera processor"""
        camera_id = message['camera_id']

        if camera_id in self.processors:
            await self.processors[camera_id].stop()
            del self.processors[camera_id]

        await self.broadcast_to_clients({
            'type': 'camera_stopped',
            'camera_id': camera_id
        })

    async def process_frame_data(self, websocket, message: Dict):
        """Process frame data from client"""
        try:
            # Decode base64 frame
            frame_data = base64.b64decode(message['frame'])
            nparr = np.frombuffer(frame_data, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

            camera_id = message['camera_id']

            # Process frame
            results = await self.integrator.process_face_detection(frame, camera_id)

            # Send results back to client
            response = {
                'type': 'frame_processed',
                'camera_id': camera_id,
                'results': results,
                'timestamp': datetime.now().isoformat()
            }

            await websocket.send_str(json.dumps(response))

        except Exception as e:
            await websocket.send_str(json.dumps({
                'type': 'error',
                'error': str(e)
            }))

    async def broadcast_to_clients(self, message: Dict):
        """Broadcast message to all connected clients"""
        if not self.websocket_clients:
            return

        message_str = json.dumps(message)
        disconnected_clients = set()

        for client in self.websocket_clients:
            try:
                await client.send_str(message_str)
            except Exception as e:
                print(f"Broadcast error: {e}")
                disconnected_clients.add(client)

        # Remove disconnected clients
        self.websocket_clients -= disconnected_clients

class CameraManager:
    """Camera management for multiple sources"""

    def __init__(self):
        self.cameras: Dict[str, Dict] = {}
        self.websocket_server = None

    async def initialize(self):
        """Initialize camera manager"""
        self.websocket_server = WebSocketServer()
        await self.websocket_server.start()

    async def add_camera(self, camera_id: str, stream_url: str, camera_type: str = 'ip_webcam'):
        """Add camera for processing"""
        self.cameras[camera_id] = {
            'stream_url': stream_url,
            'type': camera_type,
            'status': 'disconnected'
        }

        # Send start command to WebSocket server
        await self.websocket_server.broadcast_to_clients({
            'type': 'start_camera',
            'camera_id': camera_id,
            'stream_url': stream_url
        })

    async def remove_camera(self, camera_id: str):
        """Remove camera from processing"""
        if camera_id in self.cameras:
            del self.cameras[camera_id]

        await self.websocket_server.broadcast_to_clients({
            'type': 'stop_camera',
            'camera_id': camera_id
        })

    def get_camera_status(self) -> Dict[str, Dict]:
        """Get status of all cameras"""
        return self.cameras.copy()

# Global instances
camera_manager = CameraManager()

async def initialize_system():
    """Initialize the complete real-time system"""
    await camera_manager.initialize()
    await get_integrator().initialize()
    print("✓ Real-time Face Recognition System initialized")

# HTTP API endpoints for camera management
async def create_app():
    """Create aiohttp application"""
    app = web.Application()

    async def index(request):
        """Serve main interface"""
        return web.FileResponse('./index.html')

    async def get_cameras(request):
        """Get camera status"""
        return web.json_response(camera_manager.get_camera_status())

    async def add_camera(request):
        """Add new camera"""
        data = await request.json()
        await camera_manager.add_camera(
            data['camera_id'],
            data['stream_url'],
            data.get('type', 'ip_webcam')
        )
        return web.json_response({'status': 'camera_added'})

    async def remove_camera(request):
        """Remove camera"""
        camera_id = request.match_info['camera_id']
        await camera_manager.remove_camera(camera_id)
        return web.json_response({'status': 'camera_removed'})

    # Routes
    app.router.add_get('/', index)
    app.router.add_get('/api/cameras', get_cameras)
    app.router.add_post('/api/cameras', add_camera)
    app.router.add_delete('/api/cameras/{camera_id}', remove_camera)

    return app

if __name__ == "__main__":
    async def main():
        """Main function"""
        print("=" * 60)
        print("Real-time Face Recognition System")
        print("=" * 60)

        await initialize_system()

        # Start HTTP server
        app = await create_app()
        runner = web.AppRunner(app)
        await runner.setup()

        site = web.TCPSite(runner, 'localhost', 8080)
        await site.start()

        print("✓ HTTP server started on http://localhost:8080")
        print("✓ WebSocket server on ws://localhost:8765/ws")
        print("=" * 60)

        # Keep running
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down...")
            await runner.cleanup()

    asyncio.run(main())
