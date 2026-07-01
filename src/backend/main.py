import os
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from backend.game_logic import GameState
app = FastAPI(title='Mafia Cinematic 2D')
game_state = GameState()
import sys
if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
    frontend_dir = os.path.join(sys._MEIPASS, 'frontend')
else:
    frontend_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'frontend')
app.mount('/static', StaticFiles(directory=frontend_dir), name='static')
@app.get('/')
async def get_index():
    return FileResponse(os.path.join(frontend_dir, 'index.html'))
@app.websocket('/ws/{user_id}/{username}')
async def websocket_endpoint(websocket: WebSocket, user_id: str, username: str):
    await websocket.accept()
    player = game_state.add_player(user_id, username)
    player.websocket = websocket
    await player.send_json({'type': 'state_update', 'state': game_state.get_state_for_client(user_id)})
    await game_state.broadcast_state()
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            msg_type = message.get('type')
            if msg_type == 'toggle_ready':
                if game_state.phase.value == 'Lobby':
                    player.is_ready = not player.is_ready
                    await game_state.broadcast_state()
                    if len(game_state.players) >= 3:
                        if all((p.is_ready for p in game_state.players.values())):
                            await game_state.start_game()
            elif msg_type == 'vote':
                target_id = message.get('target_id')
                await game_state.handle_vote(user_id, target_id)
            elif msg_type == 'night_action':
                target_id = message.get('target_id')
                await game_state.handle_night_action(user_id, target_id)
            elif msg_type == 'restart_game':
                await game_state.restart_game()
    except WebSocketDisconnect:
        player.websocket = None
        if game_state.phase.value == 'Lobby':
            game_state.remove_player(user_id)
        else:
            await game_state.handle_disconnect(user_id)
        await game_state.broadcast_state()