// src/config.js
export const citepConfig = {
    SYSTEM_MODE: 'VAU',  
    
    // Si estamos en desarrollo (Vite), forzamos el puerto 8000 de FastAPI.
    // Si estamos en producción, usamos el host actual.
    getServerHost() {
        if (import.meta.env.DEV) {
            return `${window.location.hostname}:8000`; // Modo dev en tu Arch Linux
        }
        return window.location.host; // Modo producción
    },
    
    getAppName() {
        return this.SYSTEM_MODE === 'VAU' ? 'VAU-System (Visión)' : 'CITEP-IoT (LoRa Predictive)';
    },

    getWsUrl() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        return `${protocol}//${this.getServerHost()}/ws/telemetria`;
    },
    
    getVideoUrl() {
        const protocol = window.location.protocol === 'https:' ? 'https:' : 'http:';
        return `${protocol}//${this.getServerHost()}/video_feed`;
    }
}


