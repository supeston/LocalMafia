class GameSocket {
    constructor() {
        this.socket = null;
        this.reconnectTimer = null;
        this.lastPhase = null;
    }

    connect() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/${window.myUserId}/${encodeURIComponent(window.myUsername)}`;
        
        this.socket = new WebSocket(wsUrl);

        this.socket.onopen = () => {
            if (this.reconnectTimer) {
                clearInterval(this.reconnectTimer);
                this.reconnectTimer = null;
            }
        };

        this.socket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleMessage(data);
        };

        this.socket.onclose = () => {
            if (!this.reconnectTimer) {
                this.reconnectTimer = setInterval(() => this.connect(), 2000);
            }
        };
    }

    handleMessage(data) {
        if (data.type === 'state_update') {
            window.gameState = data.state;
            
            if (this.lastPhase !== data.state.phase) {
                if (data.state.phase === 'Day_Voting') window.audio.playAlert();
                if (data.state.phase === 'Night') window.audio.playAlert();
                this.lastPhase = data.state.phase;
            }

            window.ui.updatePhase(data.state.phase);
            window.ui.renderPlayers(data.state.players, window.myUserId);
            window.ui.updateLog(data.state.message_log);
            window.ui.updateTimer(data.state.countdown_time);
            
            
            if (data.state.action_hint) {
                window.ui.showActionHint(data.state.action_hint);
            }
            
            if (data.state.winner) {
                window.ui.showGameover(data.state.winner, data.state.players);
            }
        } 
        else if (data.type === 'animation') {
            window.animator.playAnimation(data.action, data.source, data.target);
        }
        else if (data.type === 'private_message') {
            window.ui.showPopup(data.message);
        }
    }

    send(type, payload = {}) {
        if (this.socket && this.socket.readyState === WebSocket.OPEN) {
            this.socket.send(JSON.stringify({ type, ...payload }));
        }
    }
}

window.gameSocket = new GameSocket();
