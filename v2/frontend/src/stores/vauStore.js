// src/stores/vauStore.js
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { citepConfig } from '../config'

export const useVauStore = defineStore('vau', () => {
  // --- ESTADO GLOBAL ---
  const isConnected = ref(false)
  const registroMaestro = ref([]) // Logs históricos de la pestaña "Registros"
  
  // Datos específicos del Panel de Monitoreo (PanelVau)
  const cameras = ref([])
  const activeCamera = ref(null)
  const logsPanel = ref([]) // Terminal pequeña de la UI de monitoreo
  
  const vauData = ref({
    veredicto: {
      estado: 'INICIALIZANDO',
      riesgo: 0,
      descripcion: 'Esperando flujo de inferencia Edge-AI...'
    },
    hardware: {
      fps: 0,
      gpu_util: 0,
      temp_gpu: 0,
      ram_uso: 'Calculando...'
    }
  })

  // --- ACCIONES ---
  const agregarLogMaestro = (origen, nivel, mensaje) => {
    registroMaestro.value.unshift({
      id: Date.now() + Math.random(),
      timestamp: new Date().toLocaleTimeString(),
      origen,
      nivel,
      mensaje
    })
    if (registroMaestro.value.length > 500) registroMaestro.value.pop()
  }

  const agregarLogPanel = (msg, type = 'info') => {
    logsPanel.value.unshift({
      id: Date.now(),
      time: new Date().toLocaleTimeString(),
      msg,
      type
    })
    if (logsPanel.value.length > 30) logsPanel.value.pop()
  }

  let ws = null

  const conectarServidor = () => {
    if (ws) ws.close()
    
    console.log("[VAU Core] Abriendo canal unificado en:", citepConfig.getWsUrl())
    ws = new WebSocket(citepConfig.getWsUrl())

    ws.onopen = () => {
      isConnected.value = true
      agregarLogMaestro('OS', 'INFO', "Conexión unificada establecida con FastAPI / ZeroMQ.")
      agregarLogPanel('Conexión ZeroMQ establecida con el Jetson Core.', 'success')
    }

    ws.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data)

        // 1. Inicialización de Cámaras disponibles en el Edge
        if (payload.tipo === 'config_camaras') {
          cameras.value = payload.datos
          if (cameras.value.length > 0 && activeCamera.value === null) {
            activeCamera.value = cameras.value[0].id
          }
          agregarLogPanel('Lista de canales de video inicializada desde el backend.', 'info')
        }

        // 2. Resolución Semántica del VLM (Alertas Críticas o Despejado)
        if (payload.tipo === 'alerta') {
          vauData.value.veredicto = payload.datos
          
          if (payload.datos.estado === 'CRITICO' || payload.datos.estado === 'ALERTA') {
            agregarLogMaestro('VAU', 'CRITICO', `[Amenaza] Riesgo: ${payload.datos.riesgo}/10 - ${payload.datos.descripcion}`)
            agregarLogPanel(`[ALERTA] RIESGO ${payload.datos.riesgo}/10: ${payload.datos.descripcion}`, 'alert')
          } else {
            agregarLogMaestro('VAU', 'INFO', 'Resolución de cuadro sin anomalías detectadas.')
            agregarLogPanel(`Analizado de forma segura. Perímetro despejado.`, 'info')
          }
        }

        // 3. Telemetría de rendimiento y estadísticas de Hardware
        if (payload.tipo === 'telemetria' || payload.tipo === 'hardware_stats') {
          if (payload.datos.fps) vauData.value.hardware.fps = payload.datos.fps
          if (payload.datos.gpu_util !== undefined) vauData.value.hardware.gpu_util = payload.datos.gpu_util
          if (payload.datos.temp_gpu) {
            vauData.value.hardware.temp_gpu = payload.datos.temp_gpu
            // Mapeo dinámico al estado general que lee EstadoMaquina
            if (payload.datos.temp_gpu > 75) {
              agregarLogMaestro('OS', 'WARNING', `Temperatura crítica detectada en nodo de inferencia: ${payload.datos.temp_gpu}°C`)
            }
          }
          if (payload.datos.ram_uso) vauData.value.hardware.ram_uso = payload.datos.ram_uso
        }

      } catch (e) {
        console.error("[!] Error parseando trama de datos central:", e)
      }
    }

    ws.onclose = () => {
      isConnected.value = false
      agregarLogPanel('Conexión perdida con el orquestador. Reintentando...', 'error')
      agregarLogMaestro('OS', 'CRITICO', "Cierre de canal de telemetría. Intentando reconexión automática en 5s...")
      setTimeout(conectarServidor, 5000)
    }
  }

  const desconectar = () => {
    if (ws) {
      ws.onclose = null
      ws.close()
      isConnected.value = false
    }
  }

  return {
    isConnected,
    registroMaestro,
    cameras,
    activeCamera,
    logsPanel,
    vauData,
    conectarServidor,
    desconectar
  }
})
