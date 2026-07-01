class UIManager {
    constructor() {
        this.table = document.getElementById('table');
        this.phaseTitle = document.getElementById('phase-title');
        this.roleDisplay = document.getElementById('role-display');
        this.popupMessage = document.getElementById('popup-message');
        this.timerDisplay = document.getElementById('timer');
        this.storyContainer = document.getElementById('story-container');
        this.gameContainer = document.getElementById('game-container');
        
        this.selectedPlayerId = null;
        this.localTimer = null;
        this.localEndTime = 0;
    }

    renderPlayers(players, myUserId) {
        if (window.gameState.phase === 'Lobby') {
            const lobbyList = document.getElementById('lobby-list');
            lobbyList.innerHTML = '';
            players.forEach(p => {
                const dot = p.is_connected ? 'online' : 'offline';
                const readyText = p.is_ready ? '<span style="color:var(--accent-green)">ГОТОВ</span>' : '<span style="color:var(--accent-red)">ЖДЕМ</span>';
                lobbyList.innerHTML += `<div class="list-item"><span>${p.username} ${readyText}</span> <div class="status-dot ${dot}"></div></div>`;
            });
            
            const startBtn = document.getElementById('start-btn');
            startBtn.style.display = 'block';
            if (players.length < 3) {
                startBtn.disabled = true;
                startBtn.innerText = `Ждем игроков (${players.length}/3)`;
            } else {
                startBtn.disabled = false;
                const me = players.find(p => p.user_id === window.myUserId);
                startBtn.innerText = me && me.is_ready ? "ОТМЕНИТЬ ГОТОВНОСТЬ" : "ГОТОВ";
            }
            return;
        }

        this.table.innerHTML = '';
        const total = players.length;
        const radius = 42; 
        
        const me = players.find(p => p.user_id === myUserId);
        
        players.forEach((player, index) => {
            const angle = (index / total) * (2 * Math.PI) - (Math.PI / 2); 
            const x = 50 + radius * Math.cos(angle);
            const y = 50 + radius * Math.sin(angle);

            const card = document.createElement('div');
            card.className = 'player-card';
            card.id = `player-${player.user_id}`;
            card.style.left = `${x}%`;
            card.style.top = `${y}%`;
            
            if (!player.is_alive) card.classList.add('dead');
            if (player.has_acted) card.classList.add('acted');
            if (player.user_id === myUserId) card.classList.add('me');
            
            
            if (me && window.gameState.votes && window.gameState.votes[me.user_id] === player.user_id && (window.gameState.phase === 'Day_Voting' || window.gameState.phase === 'Vote_Reveal')) {
                card.classList.add('selected');
            }
            
            const avatar = document.createElement('div');
            avatar.className = 'avatar';
            
            let avatarImg = 'avatar_unknown.png';
            if (player.user_id === myUserId || window.gameState.phase === 'Game_Over' || player.role) {
                if (player.role === 'Мафия') avatarImg = 'avatar_mafia.png';
                else if (player.role === 'Комиссар') avatarImg = 'avatar_commissar.png';
                else if (player.role === 'Доктор') avatarImg = 'avatar_doctor.png';
                else if (player.role === 'Мирный' || player.role === 'Подставной') avatarImg = 'avatar_citizen.png';
            }
            avatar.style.backgroundImage = `url('/static/assets/${avatarImg}')`;
            
            const name = document.createElement('div');
            name.className = 'player-name';
            name.innerText = player.username;
            if (!player.is_connected) {
                name.style.color = '#9ca3af';
                name.innerText += ' (Оффлайн)';
            }

            card.appendChild(avatar);
            card.appendChild(name);

            
            if (window.gameState.phase === 'Day_Voting') {
                if (player.has_voted) {
                    const badge = document.createElement('div');
                    badge.className = 'vote-badge secret';
                    badge.innerText = 'ГОЛОС ПОДАН';
                    card.appendChild(badge);
                }
            } else if (window.gameState.phase === 'Vote_Reveal') {
                
                if (window.gameState.votes && window.gameState.votes[player.user_id]) {
                    const targetId = window.gameState.votes[player.user_id];
                    const badge = document.createElement('div');
                    if (targetId === 'skip') {
                        badge.className = 'vote-badge skip';
                        badge.innerText = '➔ ПРОПУСК';
                    } else {
                        const targetPlayer = players.find(p => p.user_id === targetId);
                        const targetName = targetPlayer ? targetPlayer.username : '?';
                        badge.className = 'vote-badge target';
                        badge.innerText = `➔ ${targetName}`;
                    }
                    card.appendChild(badge);
                }

                
                if (window.gameState.votes) {
                    const voteCount = Object.values(window.gameState.votes).filter(tId => tId === player.user_id).length;
                    if (voteCount > 0) {
                        const countBubble = document.createElement('div');
                        countBubble.className = 'vote-count';
                        countBubble.innerText = `☠ ${voteCount}`;
                        card.appendChild(countBubble);
                    }
                }
            }

            card.addEventListener('click', () => {
                if (!me || !me.is_alive || !player.is_alive) return;
                
                if (window.gameState.phase === 'Day_Voting') {
                    if (player.user_id === myUserId) return; 
                    window.audio.playClick();
                    window.gameSocket.send('vote', { target_id: player.user_id });
                } else if (window.gameState.phase === 'Night') {
                    if (me.role !== 'Мирный') {
                        
                        if (player.user_id === myUserId && me.role !== 'Доктор') return;

                        window.audio.playClick();
                        window.gameSocket.send('night_action', { target_id: player.user_id });
                        document.querySelectorAll('.player-card').forEach(c => c.classList.remove('selected'));
                        card.classList.add('selected');
                    }
                }
            });

            this.table.appendChild(card);
        });
    }

    updatePhase(phase) {
        const bgColors = {
            'Lobby': '#ffffff',
            'Intro_Story': '#111111',
            'Role_Reveal': '#111111',
            'Day_Discussion': '#ffffff',
            'Day_Voting': '#f8fafc',
            'Vote_Reveal': '#0f172a',
            'Night': '#020617',
            'Night_Report': '#111111',
            'Game_Over': '#ffffff'
        };

        const phaseNames = {
            'Lobby': 'ЛОББИ',
            'Intro_Story': 'ИСТОРИЯ',
            'Role_Reveal': 'ВАША РОЛЬ',
            'Day_Discussion': 'ОБСУЖДЕНИЕ',
            'Day_Voting': 'ГОЛОСОВАНИЕ',
            'Vote_Reveal': 'ИТОГИ ГОЛОСОВАНИЯ',
            'Night': 'НОЧЬ',
            'Night_Report': 'ИТОГИ НОЧИ',
            'Game_Over': 'КОНЕЦ ИГРЫ'
        };
        
        const color = bgColors[phase] || '#ffffff';
        document.documentElement.style.backgroundColor = color;
        document.body.style.backgroundColor = color;
        
        const metaTheme = document.getElementById('meta-theme-color');
        if (metaTheme) {
            metaTheme.setAttribute('content', color);
        }

        const isDark = phase === 'Intro_Story' || phase === 'Role_Reveal' || phase === 'Night' || phase === 'Night_Report' || phase === 'Vote_Reveal';
        document.body.classList.toggle('dark-theme', isDark);
        
        if (isDark) {
            document.body.style.color = '#ffffff';
        } else {
            document.body.style.color = '#000000';
        }

        this.phaseTitle.innerText = phaseNames[phase] || phase;

        const skipBtn = document.getElementById('skip-action-btn');
        if (skipBtn) skipBtn.style.display = 'none';

        if (phase === 'Lobby') {
            window.switchScreen('screen-lobby');
            this.roleDisplay.style.display = 'none';
            this.hideActionHint();
            return;
        } 
        
        if (phase !== 'Game_Over') {
            window.switchScreen('screen-game');
            const me = window.gameState.players.find(p => p.user_id === window.myUserId);
            if (me && me.role && phase !== 'Intro_Story' && phase !== 'Role_Reveal') {
                this.roleDisplay.style.display = 'block';
                this.roleDisplay.innerText = `ВЫ: ${me.role}`;
                this.roleDisplay.setAttribute('data-role', me.role);
                this.roleDisplay.style.color = ''; 
            } else {
                this.roleDisplay.style.display = 'none';
            }
        }

        if (phase === 'Intro_Story') {
            this.gameContainer.style.display = 'none';
            this.storyContainer.style.display = 'block';
            this.typeText("Вы с друзьями оказались в заброшенном отеле...\nНо кто-то из вас скрывает тёмную тайну.");
        } else if (phase === 'Role_Reveal') {
            this.gameContainer.style.display = 'none';
            this.storyContainer.style.display = 'block';
            const me = window.gameState.players.find(p => p.user_id === window.myUserId);
            if (me) {
                this.storyContainer.innerText = `ВЫ — ${me.role.toUpperCase()}`;
                const flash = document.getElementById('flash-bg');
                if (me.role === 'Мафия') flash.style.backgroundColor = 'rgba(239, 68, 68, 0.8)';
                else if (me.role === 'Комиссар') flash.style.backgroundColor = 'rgba(59, 130, 246, 0.8)';
                else if (me.role === 'Доктор') flash.style.backgroundColor = 'rgba(6, 182, 212, 0.8)';
                else if (me.role === 'Подставной') flash.style.backgroundColor = 'rgba(234, 179, 8, 0.8)';
                else flash.style.backgroundColor = 'rgba(34, 197, 94, 0.8)';
                
                flash.style.opacity = 1;
                setTimeout(() => flash.style.opacity = 0, 1500);
            }
        } else if (phase === 'Night_Report') {
            this.gameContainer.style.display = 'none';
            this.storyContainer.style.display = 'block';
            this.typeText(window.gameState.night_report_text || "Ночь прошла...");
        } else {
            this.storyContainer.style.display = 'none';
            this.gameContainer.style.display = 'flex';
        }

        this.showActionHint(window.gameState.action_hint || '');
    }

    showActionHint(text) {
        let hint = document.getElementById('big-hint');
        if (!hint) return;
        if (text) {
            hint.innerText = text;
            hint.style.display = 'block';
        } else {
            hint.style.display = 'none';
        }

        const me = window.gameState.players.find(p => p.user_id === window.myUserId);
        const skipBtn = document.getElementById('skip-action-btn');
        if (!skipBtn || !me || !me.is_alive) return;
        
        if (window.gameState.phase === 'Day_Voting' && !me.has_voted) {
            skipBtn.innerText = 'Пропустить голосование';
            skipBtn.style.display = 'block';
            skipBtn.onclick = () => {
                window.audio.playClick();
                window.gameSocket.send('vote', { target_id: 'skip' });
                skipBtn.style.display = 'none';
            };
        } else if (window.gameState.phase === 'Night' && me.role !== 'Мирный' && !me.has_acted) {
            skipBtn.innerText = 'Пропустить ход';
            skipBtn.style.display = 'block';
            skipBtn.onclick = () => {
                window.audio.playClick();
                window.gameSocket.send('night_action', { target_id: 'skip' });
                skipBtn.style.display = 'none';
            };
        } else {
            skipBtn.style.display = 'none';
        }
    }

    hideActionHint() {
        const hint = document.getElementById('big-hint');
        if (hint) hint.style.display = 'none';
        const skipBtn = document.getElementById('skip-action-btn');
        if (skipBtn) skipBtn.style.display = 'none';
    }

    typeText(text) {
        if (this.currentStoryText === text) return;
        this.currentStoryText = text;
        if (this.typeInterval) clearInterval(this.typeInterval);
        
        this.storyContainer.innerText = '';
        let i = 0;
        this.typeInterval = setInterval(() => {
            if (i < text.length) {
                this.storyContainer.innerText += text.charAt(i);
                if (i % 3 === 0) window.audio.playTick();
                i++;
            } else {
                clearInterval(this.typeInterval);
            }
        }, 50);
    }

    updateTimer(seconds) {
        const now = Date.now();
        const currentRemaining = this.localEndTime ? Math.max(0, Math.floor((this.localEndTime - now) / 1000)) : 0;
        
        if (Math.abs(currentRemaining - seconds) <= 1.5 && this.localTimer !== null) {
            return;
        }

        clearInterval(this.localTimer);
        if (seconds <= 0) {
            this.timerDisplay.innerText = "00:00";
            this.localEndTime = 0;
            this.localTimer = null;
            return;
        }
        this.localEndTime = now + seconds * 1000;
        
        const updateText = () => {
            let left = Math.max(0, Math.floor((this.localEndTime - Date.now()) / 1000));
            const min = Math.floor(left / 60).toString().padStart(2, '0');
            const sec = (left % 60).toString().padStart(2, '0');
            this.timerDisplay.innerText = `${min}:${sec}`;
            
            if (left <= 10 && left > 0) window.audio.playTick(); 
            if (left <= 0) {
                clearInterval(this.localTimer);
                this.localTimer = null;
            }
        };
        
        updateText();
        this.localTimer = setInterval(updateText, 1000);
    }

    updateLog(messages) {
        
    }

    showPopup(message) {
        this.popupMessage.innerText = message;
        this.popupMessage.classList.remove('popup-anim');
        void this.popupMessage.offsetWidth;
        this.popupMessage.classList.add('popup-anim');
    }

    showGameover(winner, players) {
        window.switchScreen('screen-gameover');
        document.body.style.backgroundColor = '#ffffff';
        document.body.style.color = '#000000';
        document.getElementById('go-winner').innerText = winner + " победили!";
        const st = document.getElementById('go-stats');
        st.innerHTML = "";
        players.forEach(p => {
            let color = '#22c55e'; 
            if (p.role === 'Мафия') color = '#ef4444';
            else if (p.role === 'Комиссар') color = '#3b82f6';
            else if (p.role === 'Доктор') color = '#06b6d4';
            else if (p.role === 'Подставной') color = '#eab308';
            const statusColor = p.is_alive ? 'var(--accent-green)' : 'var(--accent-red)';
            st.innerHTML += `<div class="list-item"><span style="color: ${statusColor};">${p.username}</span> <span style="color: ${color}">${p.role || ''}</span></div>`;
        });

        const rstBtn = document.getElementById('restart-btn');
        if (rstBtn) {
            rstBtn.disabled = true;
            rstBtn.onclick = () => {
                window.audio.playClick();
                window.gameSocket.send('restart_game');
            };
            setTimeout(() => {
                rstBtn.disabled = false;
            }, 10000);
        }
    }
}

window.ui = new UIManager();
