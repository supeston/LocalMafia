window.gameState = { players: [], phase: 'Lobby', message_log: [], votes: {} };
window.myUserId = localStorage.getItem('mafia_user_id');
window.myUsername = localStorage.getItem('mafia_username');

document.addEventListener('DOMContentLoaded', () => {
    
    
    if (!window.myUserId) {
        window.myUserId = 'user_' + Math.random().toString(36).substr(2, 9);
        localStorage.setItem('mafia_user_id', window.myUserId);
    }

    
    const switchScreen = (id) => {
        document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
        document.getElementById(id).classList.add('active');
    };

    if (window.myUsername) {
        window.audio.init();
        window.gameSocket.connect();
    } else {
        switchScreen('screen-welcome');
        setTimeout(() => {
            switchScreen('screen-rules');
        }, 2000);
    }

    
    const rulesContent = document.getElementById('rules-content');
    const rulesBtn = document.getElementById('rules-btn');
    
    rulesContent.addEventListener('scroll', () => {
        if (rulesContent.scrollTop + rulesContent.clientHeight >= rulesContent.scrollHeight - 10) {
            rulesBtn.disabled = false;
        }
    });

    rulesBtn.addEventListener('click', () => {
        window.audio.playClick();
        switchScreen('screen-login');
    });

    const joinBtn = document.getElementById('join-btn');
    const usernameInput = document.getElementById('username-input');

    joinBtn.addEventListener('click', () => {
        const val = usernameInput.value.trim();
        if (val.length > 0) {
            window.audio.playClick();
            window.audio.init();
            window.myUsername = val;
            localStorage.setItem('mafia_username', val);
            window.gameSocket.connect();
        }
    });

    
    document.getElementById('start-btn').addEventListener('click', () => {
        window.audio.playClick();
        try {
            const docEl = document.documentElement;
            const requestFS = docEl.requestFullscreen || docEl.mozRequestFullScreen || docEl.webkitRequestFullscreen || docEl.msRequestFullscreen;
            if (requestFS) {
                const promise = requestFS.call(docEl);
                if (promise && typeof promise.catch === 'function') {
                    promise.catch(err => {
                        console.log("Fullscreen request rejected:", err.message);
                    });
                }
            }
        } catch (e) {
            console.log("Fullscreen request failed synchronously", e);
        }
        window.gameSocket.send('toggle_ready');
    });

    
    window.switchScreen = switchScreen;
});
