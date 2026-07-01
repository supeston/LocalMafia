import asyncio
from backend.roles import Role
class Player:
    def __init__(self, user_id: str, username: str):
        self.user_id = user_id
        self.username = username
        self.websocket = None
        self.is_alive = True
        self.role = Role.CITIZEN
        self.voted_for = None
        self.night_action_target = None
        self.is_ready = False
    @property
    def is_connected(self):
        return self.websocket is not None
    def reset_for_new_game(self):
        self.is_alive = True
        self.role = Role.CITIZEN
        self.voted_for = None
        self.night_action_target = None
        self.is_ready = False
    def sanitize_for_client(self, viewer_user_id: str=None, game_phase: str='Lobby'):
        show_role = False
        if game_phase == 'Game_Over' or game_phase == 'Lobby' or (not self.is_alive):
            show_role = True
        elif viewer_user_id == self.user_id:
            show_role = True
        data = {'user_id': self.user_id, 'username': self.username, 'is_alive': self.is_alive, 'is_connected': self.is_connected, 'has_voted': self.voted_for is not None, 'has_acted': self.night_action_target is not None, 'is_ready': self.is_ready}
        if show_role:
            data['role'] = self.role.value
        return data
    async def send_json(self, data: dict):
        if self.is_connected:
            try:
                await self.websocket.send_json(data)
            except Exception:
                self.websocket = None