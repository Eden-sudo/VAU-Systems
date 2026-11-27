<script setup>
import { ref } from 'vue'

// --- ESTADO ---
const origenSeleccionado = ref('historial') // 'historial' o 'local'
const videoUrl = ref('')
const videoPlayer = ref(null)
const statusAnalisis = ref('IDLE') // IDLE, ANALIZANDO, LISTO
const queryUsuario = ref('')
const ladronDetectado = ref(false)

// Simulación de videos ya procesados en la base de datos del servidor
const videosHistorial = ref([
  { id: 1, fecha: 'Hoy - 14:15:22', camara: 'Cam 2 (Entrada)', duracion: '02:45', descripcion: 'Detección de movimiento sospechoso en perímetro.', url: '' },
  { id: 2, fecha: 'Ayer - 03:10:05', camara: 'Cam Principal (Patio)', duracion: '01:20', descripcion: 'Análisis despejado sin anomalías.', url: '' },
  { id: 3, fecha: '24 May - 22:40:12', camara: 'Cam 3 (Pasillo)', duracion: '05:00', descripcion: 'Pérdida momentánea de señal oclusiva.', url: '' }
])

const videoActivoId = ref(null)

// Historial de respuestas del Agente VLM
const respuestasAgente = ref([
  { id: 1, tipo: 'sistema', texto: 'Agente Forense Inicializado. Selecciona un video del historial o sube un archivo propio para comenzar el escrutinio de metadatos.' }
])

// --- ACCIONES ---
const seleccionarVideoHistorial = (video) => {
  videoActivoId.value = video.id
  // Aquí asignarías la URL real del backend, ej: `${citepConfig.getApiUrl()}/videos/${video.id}`
  videoUrl.value = video.url || 'https://www.w3schools.com/html/mov_bbb.mp4' // Mock temporal
  statusAnalisis.value = 'LISTO'
  
  respuestasAgente.value.push({
    id: Date.now(),
    tipo: 'sistema',
    texto: `Cargado registro de ${video.camara} del [${video.fecha}]. Metadatos e indexación de texto listos para consulta de GPU.`
  })
}

const manejarSubidaVideo = (event) => {
  const file = event.target.files[0]
  if (!file) return

  videoActivoId.value = null
  videoUrl.value = URL.createObjectURL(file)
  statusAnalisis.value = 'ANALIZANDO'
  
  respuestasAgente.value.push({
    id: Date.now(),
    tipo: 'sistema',
    texto: `Procesando archivo local: "${file.name}". Ejecutando segmentación preliminar YOLO para indexado de texto de bajo consumo...`
  })

  // Simulación de procesamiento asíncrono en el backend
  setTimeout(() => {
    statusAnalisis.value = 'LISTO'
    respuestasAgente.value.push({
      id: Date.now(),
      tipo: 'sistema',
      texto: `Análisis local finalizado. Descriptores de escena guardados en caché temporal. Puedes proceder con el prompt.`
    })
  }, 2500)
}

const enviarConsulta = () => {
  if (!queryUsuario.value.trim()) return

  const query = queryUsuario.value
  respuestasAgente.value.push({ id: Date.now(), tipo: 'usuario', texto: query })
  queryUsuario.value = ''

  // Simulación de la respuesta del agente (búsqueda de texto sobre metadatos indexados)
  setTimeout(() => {
    const queryLower = query.toLowerCase()
    if (queryLower.includes('robo') || queryLower.includes('ladron') || queryLower.includes('entró')) {
      ladronDetectado.value = true
      // Forzar al reproductor a ir al segundo donde ocurre el evento (ej: segundo 2)
      if (videoPlayer.value) videoPlayer.value.currentTime = 2

      respuestasAgente.value.push({
        id: Date.now(),
        tipo: 'agente-alerta',
        texto: 'MATCH ENCONTRADO (Confianza VLM: 92%): En el segundo 00:02 se observa un sujeto con vestimenta oscura cruzando el cuadrante inferior izquierdo de forma evasiva. Se ha desplegado el tensor de tracking posicional.'
      })
    } else {
      respuestasAgente.value.push({
        id: Date.now(),
        tipo: 'agente-ok',
        texto: 'Consulta procesada. No se encontraron registros semánticos que coincidan con la descripción solicitada en los metadatos de este fragmento.'
      })
    }
  }, 1200)
}
</script>

<template>
  <div class="flex flex-col lg:flex-row gap-6 min-h-full pb-8 text-gray-300">
    
    <div class="flex-1 flex flex-col gap-4">
      
      <div class="bg-gray-900 border border-gray-800 p-3 rounded-xl flex gap-2 shadow-lg">
        <button 
          @click="origenSeleccionado = 'historial'"
          class="flex-1 py-2 text-xs font-mono font-bold rounded-lg transition-colors"
          :class="origenSeleccionado === 'historial' ? 'bg-cyan-900/50 border border-cyan-600 text-cyan-400' : 'bg-gray-800 border border-transparent text-gray-400 hover:bg-gray-700'">
          📁 Servidor (Historial Indexado)
        </button>
        <button 
          @click="origenSeleccionado = 'local'"
          class="flex-1 py-2 text-xs font-mono font-bold rounded-lg transition-colors"
          :class="origenSeleccionado === 'local' ? 'bg-cyan-900/50 border border-cyan-600 text-cyan-400' : 'bg-gray-800 border border-transparent text-gray-400 hover:bg-gray-700'">
          📤 Subir Archivo Propio
        </button>
      </div>

      <div class="bg-gray-900 border border-gray-800 rounded-xl p-4 shadow-lg min-h-[140px] flex flex-col justify-center">
        <div v-if="origenSeleccionado === 'historial'" class="space-y-2 max-h-[160px] overflow-y-auto custom-scrollbar pr-1">
          <div v-for="video in videosHistorial" :key="video.id" @click="seleccionarVideoHistorial(video)"
               class="p-2.5 rounded border text-left cursor-pointer transition-all flex justify-between items-center bg-black"
               :class="videoActivoId === video.id ? 'border-cyan-500 bg-cyan-950/10' : 'border-gray-800 hover:border-gray-700'">
            <div class="truncate">
              <p class="text-xs font-mono font-bold text-gray-200">{{ video.fecha }} — <span class="text-cyan-400">{{ video.camara }}</span></p>
              <p class="text-[11px] text-gray-500 truncate mt-0.5">{{ video.descripcion }}</p>
            </div>
            <span class="text-[10px] font-mono bg-gray-800 px-2 py-0.5 rounded text-gray-400 shrink-0 ml-2">⏱ {{ video.duracion }}</span>
          </div>
        </div>

        <div v-else class="flex flex-col items-center justify-center">
          <label class="w-full border border-dashed border-gray-700 hover:border-cyan-500 rounded-xl p-6 text-center cursor-pointer transition-colors bg-black/40 group">
            <span class="text-3xl block mb-1 group-hover:scale-105 transition-transform">🎞</span>
            <span class="text-xs font-mono text-gray-400 group-hover:text-cyan-400 block">Arrastra o selecciona un video local para inyectar al pipeline</span>
            <input type="file" accept="video/*" class="hidden" @change="manejarSubidaVideo" />
          </label>
        </div>
      </div>

      <div class="bg-gray-900 border border-gray-800 rounded-xl overflow-hidden shadow-lg relative w-full aspect-video flex items-center justify-center bg-black">
        <video 
          v-if="videoUrl" 
          ref="videoPlayer" 
          :src="videoUrl" 
          controls 
          class="w-full h-full object-contain">
        </video>
        
        <div v-else class="text-center font-mono p-4">
          <span class="text-gray-600 text-xs sm:text-base">[ SELECCIONA O SUBE UN VIDEO PARA COMENZAR EL ANÁLISIS FORENSE ]</span>
        </div>

        <div v-if="ladronDetectado && videoUrl" 
             class="absolute border-2 border-red-500 bg-red-500/10 pointer-events-none transition-all duration-300 shadow-[0_0_15px_rgba(239,68,68,0.5)]"
             style="top: 25%; left: 40%; width: 20%; height: 55%;">
          <div class="absolute -top-5 left-0 bg-red-500 text-white font-mono font-bold text-[9px] px-1 rounded shadow">
            OBJETIVO_DETECTADO (92%)
          </div>
        </div>

        <div class="absolute top-4 left-4 bg-black/80 backdrop-blur px-2.5 py-1 rounded border border-gray-700 font-mono text-[10px]">
          <span v-if="statusAnalisis === 'IDLE'" class="text-gray-500">○ AGENTE DISPONIBLE</span>
          <span v-else-if="statusAnalisis === 'ANALIZANDO'" class="text-amber-400 animate-pulse">● INDEXANDO PASO YOLO/CPU...</span>
          <span v-else-if="statusAnalisis === 'LISTO'" class="text-emerald-400">● METADATOS CACHEADOS (GPU IDLE)</span>
        </div>
      </div>

    </div>

    <div class="w-full lg:w-[380px] bg-gray-900 border border-gray-800 rounded-xl shadow-lg flex flex-col h-[400px] lg:h-auto min-h-[450px]">
      <div class="p-4 border-b border-gray-800 bg-gray-950 rounded-t-xl flex justify-between items-center">
        <h3 class="text-xs font-bold text-gray-300 uppercase tracking-wider flex items-center gap-2">
          🤖 Interrogador Semántico VLM
        </h3>
        <span class="text-[9px] font-mono bg-blue-950 text-blue-400 px-1.5 py-0.5 rounded border border-blue-900">NLP Local</span>
      </div>

      <div class="flex-1 p-4 overflow-y-auto space-y-3 custom-scrollbar bg-black/30">
        <div v-for="msg in respuestasAgente" :key="msg.id" 
             class="p-3 rounded text-xs font-mono leading-relaxed max-w-[90%] break-words shadow-sm"
             :class="{
               'bg-gray-800/80 border-l-2 border-gray-600 text-gray-300 self-start mr-auto': msg.tipo === 'sistema',
               'bg-cyan-950/40 border border-cyan-800/60 text-cyan-300 self-end ml-auto text-right': msg.tipo === 'usuario',
               'bg-red-950/30 border border-red-900 text-red-300 self-start mr-auto': msg.tipo === 'agente-alerta',
               'bg-emerald-950/30 border border-emerald-900 text-emerald-300 self-start mr-auto': msg.tipo === 'agente-ok'
             }">
          <p class="whitespace-pre-line">{{ msg.texto }}</p>
        </div>
      </div>

      <div class="p-3 border-t border-gray-800 bg-gray-950 rounded-b-xl flex gap-2">
        <input 
          v-model="queryUsuario"
          type="text" 
          :disabled="statusAnalisis !== 'LISTO'"
          placeholder="Ej: ¿Hubo algún robo o intrusión?..." 
          @keyup.enter="enviarConsulta"
          class="flex-1 bg-black border border-gray-800 rounded-lg px-3 py-2 text-xs focus:outline-none focus:border-cyan-500 disabled:opacity-40 font-mono" />
        <button 
          @click="enviarConsulta"
          :disabled="statusAnalisis !== 'LISTO'"
          class="bg-cyan-600 hover:bg-cyan-500 disabled:bg-gray-800 disabled:text-gray-600 text-black px-3 py-2 rounded-lg text-xs font-bold font-mono transition-colors shrink-0">
          EXEC
        </button>
      </div>
    </div>

  </div>
</template>

<style scoped>
.custom-scrollbar::-webkit-scrollbar { width: 4px; height: 4px; }
.custom-scrollbar::-webkit-scrollbar-track { background: #000; }
.custom-scrollbar::-webkit-scrollbar-thumb { background: #374151; border-radius: 4px; }
.custom-scrollbar::-webkit-scrollbar-thumb:hover { background: #4B5563; }
</style>
