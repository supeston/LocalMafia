class Animator {
    constructor() {
        this.gameContainer = document.getElementById('game-container');
    }

    playAnimation(action, sourceId, targetId) {
        const sourceCard = document.getElementById(`player-${sourceId}`);
        const targetCard = document.getElementById(`player-${targetId}`);

        if (!targetCard) return;

        if (action === 'execute') {
            
            targetCard.classList.add('shake');
            targetCard.style.transition = 'filter 1s';
            targetCard.style.filter = 'grayscale(100%) brightness(0.5)';
            setTimeout(() => {
                targetCard.classList.remove('shake');
            }, 800);
            return;
        }

        if (!sourceCard) return;

        const sourceRect = sourceCard.getBoundingClientRect();
        const targetRect = targetCard.getBoundingClientRect();
        const containerRect = this.gameContainer.getBoundingClientRect();

        const startX = sourceRect.left + sourceRect.width / 2 - containerRect.left;
        const startY = sourceRect.top + sourceRect.height / 2 - containerRect.top;
        const endX = targetRect.left + targetRect.width / 2 - containerRect.left;
        const endY = targetRect.top + targetRect.height / 2 - containerRect.top;

        const projectile = document.createElement('div');
        projectile.className = 'projectile';

        if (action === 'shoot') { 
            projectile.classList.add('bullet'); 
            window.audio.playShoot(); 
        }
        else if (action === 'slash') { 
            projectile.classList.add('slash-projectile'); 
            window.audio.playShoot(); 
        }
        else if (action === 'investigate') {
            projectile.classList.add('magnifier');
        }
        else if (action === 'heal') {
            projectile.classList.add('shield');
        }

        projectile.style.left = `${startX}px`;
        projectile.style.top = `${startY}px`;
        projectile.style.opacity = '1';

        const angle = Math.atan2(endY - startY, endX - startX) * 180 / Math.PI;
        projectile.style.transform = `rotate(${angle}deg)`;

        this.gameContainer.appendChild(projectile);
        void projectile.offsetWidth;

        
        projectile.style.transition = 'left 1.5s ease-in-out, top 1.5s ease-in-out, opacity 0.3s';
        projectile.style.left = `${endX}px`;
        projectile.style.top = `${endY}px`;

        setTimeout(() => {
            projectile.style.opacity = '0';
            setTimeout(() => projectile.remove(), 300);
            
            if (action === 'shoot' || action === 'slash') {
                targetCard.classList.add('shake');
                
                const avatar = targetCard.querySelector('.avatar');
                if (avatar) {
                    avatar.style.transition = 'box-shadow 0.3s';
                    avatar.style.boxShadow = '0 0 20px 10px rgba(239, 68, 68, 0.8)';
                    setTimeout(() => {
                        avatar.style.boxShadow = '';
                    }, 800);
                }
                setTimeout(() => targetCard.classList.remove('shake'), 800);
            } else if (action === 'investigate') {
                
                const avatar = targetCard.querySelector('.avatar');
                if (avatar) {
                    avatar.style.transition = 'box-shadow 0.3s';
                    avatar.style.boxShadow = '0 0 20px 10px rgba(59, 130, 246, 0.8)';
                    setTimeout(() => {
                        avatar.style.boxShadow = '';
                    }, 800);
                }
            } else if (action === 'heal') {
                
                const avatar = targetCard.querySelector('.avatar');
                if (avatar) {
                    avatar.style.transition = 'box-shadow 0.3s';
                    avatar.style.boxShadow = '0 0 20px 10px rgba(34, 197, 94, 0.8)';
                    setTimeout(() => {
                        avatar.style.boxShadow = '';
                    }, 800);
                }
            }
        }, 1500);
    }
}

window.animator = new Animator();
