import asyncio
import random
import time
from typing import Dict, List
from backend.roles import Role, Phase, ROLE_DISTRIBUTION
from backend.player import Player
class GameState:
    def __init__(self):
        self.players: Dict[str, Player] = {}
        self.phase = Phase.LOBBY
        self.phase_end_time = 0
        self.timer_task = None
        self.winner = None
        self.message_log = []
        self.countdown_time = 0
        self.early_end_task = None
        self.night_report_text = ''
    def get_player(self, user_id: str) -> Player:
        return self.players.get(user_id)
    def add_player(self, user_id: str, username: str):
        if user_id not in self.players:
            self.players[user_id] = Player(user_id, username)
        return self.players[user_id]
    def remove_player(self, user_id: str):
        if user_id in self.players and self.phase == Phase.LOBBY:
            del self.players[user_id]
    def get_alive_players(self):
        return [p for p in self.players.values() if p.is_alive]
    def get_state_for_client(self, viewer_user_id: str):
        viewer = self.get_player(viewer_user_id)
        is_spectator = viewer and (not viewer.is_alive)
        action_hint = self._get_action_hint(viewer)
        remaining_time = 0
        if self.phase_end_time > 0:
            remaining_time = max(0, int(self.phase_end_time - time.time()))
        if self.phase == Phase.DAY_VOTING:
            client_votes = {}
            if viewer and viewer.voted_for:
                client_votes[viewer_user_id] = viewer.voted_for
        else:
            client_votes = {p.user_id: p.voted_for for p in self.players.values() if p.voted_for}
        return {'phase': self.phase.value, 'players': [p.sanitize_for_client(viewer_user_id, self.phase.value) for p in self.players.values()], 'winner': self.winner, 'message_log': [], 'countdown_time': remaining_time, 'votes': client_votes, 'is_spectator': is_spectator, 'action_hint': action_hint, 'night_report_text': self.night_report_text}
    def _get_action_hint(self, viewer):
        if not viewer or not viewer.is_alive:
            return 'Вы мертвы. Наблюдайте за игрой.'
        if self.phase == Phase.DAY_DISCUSSION:
            return 'Обсудите, кто может быть мафией.'
        if self.phase == Phase.DAY_VOTING:
            if viewer.voted_for:
                if viewer.voted_for == 'skip':
                    return 'Вы решили пропустить голосование.'
                target = self.get_player(viewer.voted_for)
                name = target.username if target else '?'
                return f'Вы проголосовали против: {name}. Нажмите на другого для переголосования.'
            return 'Нажмите на игрока, чтобы проголосовать за его казнь.'
        if self.phase == Phase.VOTE_REVEAL:
            return 'Итоги голосования раскрыты! Смотрите, кто против кого проголосовал.'
        if self.phase == Phase.NIGHT:
            if viewer.role == Role.MAFIA:
                if viewer.night_action_target:
                    if viewer.night_action_target == 'skip':
                        return 'Вы решили пропустить ход.'
                    t = self.get_player(viewer.night_action_target)
                    return f"Вы убиваете: {(t.username if t else '?')}. Можете передумать."
                return 'Выберите, кого убить этой ночью. Нажмите на жертву.'
            elif viewer.role == Role.DOCTOR:
                if viewer.night_action_target:
                    if viewer.night_action_target == 'skip':
                        return 'Вы решили пропустить ход.'
                    t = self.get_player(viewer.night_action_target)
                    return f"Вы лечите: {(t.username if t else '?')}. Можете передумать."
                return 'Выберите, кого вылечить. Нажмите на игрока.'
            elif viewer.role == Role.COMMISSAR:
                if viewer.night_action_target:
                    if viewer.night_action_target == 'skip':
                        return 'Вы решили пропустить ход.'
                    t = self.get_player(viewer.night_action_target)
                    return f"Вы стреляете: {(t.username if t else '?')}. Можете передумать."
                return 'Выберите, в кого выстрелить этой ночью.'
            else:
                return 'Вы мирный житель. Ждите утра.'
        return ''
    async def broadcast_state(self):
        for player in self.players.values():
            if player.is_connected:
                state = self.get_state_for_client(player.user_id)
                await player.send_json({'type': 'state_update', 'state': state})
    async def broadcast_animation(self, action: str, source_id: str, target_id: str, delay: float=0):
        if delay > 0:
            await asyncio.sleep(delay)
        for player in self.players.values():
            if player.is_connected:
                await player.send_json({'type': 'animation', 'action': action, 'source': source_id, 'target': target_id})
    async def broadcast_popup(self, message: str):
        for player in self.players.values():
            if player.is_connected:
                await player.send_json({'type': 'private_message', 'message': message, 'is_popup': True})
    async def send_private_message(self, user_id: str, message: str, is_popup: bool=False):
        player = self.players.get(user_id)
        if player and player.is_connected:
            await player.send_json({'type': 'private_message', 'message': message, 'is_popup': is_popup})
    async def start_game(self):
        if self.phase != Phase.LOBBY:
            return
        player_count = len(self.players)
        if player_count == 3:
            special = random.choice([Role.COMMISSAR, Role.DOCTOR])
            roles = [Role.MAFIA, special, Role.CITIZEN]
        elif player_count < 3:
            return
        else:
            dist = ROLE_DISTRIBUTION.get(player_count, ROLE_DISTRIBUTION[8])
            roles = dist[:player_count]
        random.shuffle(roles)
        for p, role in zip(self.players.values(), roles):
            p.reset_for_new_game()
            p.role = role
        self.early_end_task = None
        self.night_report_text = ''
        await self.set_phase(Phase.INTRO_STORY)
    async def _sleep_and_transition(self, seconds: int, next_phase: Phase=None, callback=None):
        try:
            await asyncio.sleep(seconds)
            if callback:
                await callback()
            elif next_phase:
                await self.set_phase(next_phase)
        except asyncio.CancelledError:
            pass
    async def set_phase(self, new_phase: Phase):
        self.phase = new_phase
        if self.timer_task and (not self.timer_task.done()):
            self.timer_task.cancel()
            self.timer_task = None
        if self.early_end_task and (not self.early_end_task.done()):
            self.early_end_task.cancel()
            self.early_end_task = None
        if self.phase in [Phase.DAY_DISCUSSION, Phase.DAY_VOTING]:
            for p in self.players.values():
                p.voted_for = None
        if self.phase == Phase.NIGHT:
            for p in self.players.values():
                p.night_action_target = None
        if self.phase == Phase.INTRO_STORY:
            self.countdown_time = 10
            self.phase_end_time = time.time() + 10
            await self.broadcast_state()
            self.timer_task = asyncio.create_task(self._sleep_and_transition(10, Phase.ROLE_REVEAL))
        elif self.phase == Phase.ROLE_REVEAL:
            self.countdown_time = 5
            self.phase_end_time = time.time() + 5
            await self.broadcast_state()
            self.timer_task = asyncio.create_task(self._sleep_and_transition(5, Phase.DAY_DISCUSSION))
        elif self.phase == Phase.DAY_DISCUSSION:
            await self.broadcast_popup('Наступил день. Обсуждайте!')
            self.countdown_time = 30
            self.phase_end_time = time.time() + 30
            await self.broadcast_state()
            self.timer_task = asyncio.create_task(self._sleep_and_transition(30, Phase.DAY_VOTING))
        elif self.phase == Phase.DAY_VOTING:
            await self.broadcast_popup('Голосование началось!')
            self.countdown_time = 90
            self.phase_end_time = time.time() + 90
            await self.broadcast_state()
            self.timer_task = asyncio.create_task(self._sleep_and_transition(90, Phase.VOTE_REVEAL))
        elif self.phase == Phase.VOTE_REVEAL:
            await self.broadcast_popup('Голосование завершено! Раскрываем карты...')
            self.countdown_time = 8
            self.phase_end_time = time.time() + 8
            await self.broadcast_state()
            self.timer_task = asyncio.create_task(self._sleep_and_transition(8, None, self.resolve_voting))
        elif self.phase == Phase.NIGHT:
            await self.broadcast_popup('Наступила ночь. Город засыпает...')
            self.countdown_time = 30
            self.phase_end_time = time.time() + 30
            await self.broadcast_state()
            self.timer_task = asyncio.create_task(self._sleep_and_transition(30, None, self.resolve_night))
        elif self.phase == Phase.NIGHT_REPORT:
            self.countdown_time = 15
            self.phase_end_time = time.time() + 15
            await self.broadcast_state()
            self.timer_task = asyncio.create_task(self._sleep_and_transition(15, None, self.finish_night_report))
    async def finish_night_report(self):
        if not await self.check_win_condition():
            await self.set_phase(Phase.DAY_DISCUSSION)
    async def resolve_voting(self):
        votes = {}
        for p in self.get_alive_players():
            if p.voted_for and p.voted_for != 'skip':
                votes[p.voted_for] = votes.get(p.voted_for, 0) + 1
        if votes:
            max_votes = max(votes.values())
            candidates = [uid for uid, v in votes.items() if v == max_votes]
            if len(candidates) == 1:
                executed = self.get_player(candidates[0])
                executed.is_alive = False
                await self.broadcast_popup(f'{executed.username} был казнён. Роль: {executed.role.value}.')
                await self.broadcast_state()
                await asyncio.sleep(1)
                await self.broadcast_animation('execute', 'town', executed.user_id)
                await asyncio.sleep(2)
            else:
                await self.broadcast_popup('Голоса разделились. Никто не был казнён.')
                await self.broadcast_state()
                await asyncio.sleep(2)
        else:
            await self.broadcast_popup('Никто не проголосовал.')
            await self.broadcast_state()
            await asyncio.sleep(2)
        if not await self.check_win_condition():
            await self.set_phase(Phase.NIGHT)
    async def resolve_night(self):
        mafia_target = None
        doctor_target = None
        commissar_target = None
        mafia_player = None
        doc_player = None
        commissar_player = None
        for p in self.get_alive_players():
            if p.role == Role.MAFIA and p.night_action_target and (p.night_action_target != 'skip'):
                mafia_target = p.night_action_target
                mafia_player = p
            elif p.role == Role.DOCTOR and p.night_action_target and (p.night_action_target != 'skip'):
                doctor_target = p.night_action_target
                doc_player = p
            elif p.role == Role.COMMISSAR and p.night_action_target and (p.night_action_target != 'skip'):
                commissar_target = p.night_action_target
                commissar_player = p
        await self.broadcast_popup('Рассвет. Город просыпается...')
        await self.broadcast_state()
        await asyncio.sleep(2)
        actual_deaths = set()
        saved_names = []
        if mafia_player and mafia_target:
            actual_deaths.add(mafia_target)
        commissar_outcome = None
        if commissar_player and commissar_target:
            target = self.get_player(commissar_target)
            if target:
                if target.role == Role.BAIT:
                    commissar_outcome = 'bait'
                elif target.role == Role.MAFIA:
                    actual_deaths.add(commissar_target)
                    commissar_outcome = 'hit'
                else:
                    actual_deaths.add(commissar_player.user_id)
                    commissar_outcome = 'miss'
        if doctor_target:
            if doctor_target in actual_deaths:
                actual_deaths.remove(doctor_target)
                victim = self.get_player(doctor_target)
                if victim:
                    saved_names.append(victim.username)
        report_lines = []
        report_lines.append('Этой ночью в городе произошло следующее...')
        report_lines.append('')
        if doc_player:
            if doctor_target == 'skip':
                report_lines.append('Доктор решил пропустить эту ночь.')
        if mafia_player:
            if mafia_target == 'skip':
                report_lines.append('Мафия вела себя тихо.')
        if commissar_player:
            if commissar_target == 'skip':
                report_lines.append('Комиссар решил не стрелять.')
            elif commissar_outcome == 'hit':
                report_lines.append('Комиссар совершил точный выстрел и ликвидировал одного из членов мафии.')
            elif commissar_outcome == 'bait':
                report_lines.append('Комиссар совершил выстрел, но он оказался пустым. Никто не пострадал.')
            else:
                report_lines.append('Комиссар совершил выстрел, но промахнулся и погиб от стыда.')
        if saved_names:
            for _ in saved_names:
                report_lines.append('Сегодня ночью убили и вылечили одного человека.')
        killed_details = []
        for uid in actual_deaths:
            victim = self.get_player(uid)
            if victim:
                victim.is_alive = False
                killed_details.append(f'{victim.username} ({victim.role.value})')
        if killed_details:
            report_lines.append(f"Погибли этой ночью: {', '.join(killed_details)}.")
        elif not saved_names:
            report_lines.append('Ночь прошла спокойно. Все живы!')
        self.night_report_text = '\n'.join(report_lines)
        await self.set_phase(Phase.NIGHT_REPORT)
    async def reset_to_lobby_after_delay(self, delay: int):
        await asyncio.sleep(delay)
        self.winner = None
        await self.set_phase(Phase.LOBBY)
    async def check_win_condition(self):
        if self.phase == Phase.GAME_OVER:
            return True
        alive_mafia = sum((1 for p in self.get_alive_players() if p.role == Role.MAFIA))
        alive_town = sum((1 for p in self.get_alive_players() if p.role != Role.MAFIA))
        if alive_mafia == 0:
            self.winner = 'Мирные'
            self.phase = Phase.GAME_OVER
            await self.broadcast_popup('Мирные победили!')
            await self.broadcast_state()
            return True
        elif alive_mafia >= alive_town:
            self.winner = 'Мафия'
            self.phase = Phase.GAME_OVER
            await self.broadcast_popup('Мафия победила!')
            await self.broadcast_state()
            return True
        return False
    async def handle_vote(self, user_id: str, target_id: str):
        if self.phase != Phase.DAY_VOTING:
            return
        voter = self.get_player(user_id)
        if voter and voter.is_alive:
            voter.voted_for = target_id
            await self.broadcast_state()
            alive = self.get_alive_players()
            if all((p.voted_for is not None for p in alive)):
                if self.timer_task and (not self.timer_task.done()):
                    self.timer_task.cancel()
                self.countdown_time = 10
                self.phase_end_time = time.time() + 10
                await self.broadcast_state()
                self.timer_task = asyncio.create_task(self._sleep_and_transition(10, Phase.VOTE_REVEAL))
    async def handle_night_action(self, user_id: str, target_id: str):
        if self.phase != Phase.NIGHT:
            return
        actor = self.get_player(user_id)
        if not actor or not actor.is_alive:
            return
        if target_id == 'skip':
            actor.night_action_target = 'skip'
        else:
            target = self.get_player(target_id)
            if not target or not target.is_alive:
                return
            actor.night_action_target = target_id
        await self.broadcast_state()
        alive_actors = [p for p in self.get_alive_players() if p.role in [Role.MAFIA, Role.DOCTOR, Role.COMMISSAR]]
        if all((p.night_action_target is not None for p in alive_actors)):
            if self.timer_task and (not self.timer_task.done()):
                self.timer_task.cancel()
            await self.resolve_night()
    async def handle_disconnect(self, user_id: str):
        player = self.get_player(user_id)
        if self.phase == Phase.DAY_VOTING:
            alive = self.get_alive_players()
            if alive and all((p.voted_for is not None for p in alive)):
                if self.timer_task and (not self.timer_task.done()):
                    self.timer_task.cancel()
                self.countdown_time = 10
                self.phase_end_time = time.time() + 10
                self.timer_task = asyncio.create_task(self._sleep_and_transition(10, Phase.VOTE_REVEAL))
        elif self.phase == Phase.NIGHT:
            alive_actors = [p for p in self.get_alive_players() if p.role in [Role.MAFIA, Role.DOCTOR, Role.COMMISSAR]]
            if alive_actors and all((p.night_action_target is not None for p in alive_actors)):
                if self.timer_task and (not self.timer_task.done()):
                    self.timer_task.cancel()
                await self.resolve_night()
        await self.check_win_condition()
    async def restart_game(self):
        if self.phase != Phase.GAME_OVER:
            return
        self.winner = None
        self.night_report_text = ''
        for p in self.players.values():
            p.is_ready = False
        await self.set_phase(Phase.LOBBY)