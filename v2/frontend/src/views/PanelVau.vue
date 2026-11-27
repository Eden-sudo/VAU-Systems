<script setup>
import { ref, onMounted } from 'vue'
import { storeToRefs } from 'pinia'
import { useVauStore } from '../stores/vauStore'

const vauStore = useVauStore()

// Extraemos los estados reactivos centralizados del Store
const { cameras, activeCamera, logsPanel, vauData } = storeToRefs(vauStore)

const isVideoLive = ref(false)

onMounted(() => {
  // Pequeño retardo visual para simular el enganche del frame
  setTimeout(() => isVideoLive.value = true, 500)
})
</script>

<template>
  <div class="flex flex-col gap-6 min-h-full pb-8">
      
    <!-- Cabecera de Telemetría Rápida de la Jetson -->
    <header class="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-gray-900 p-4 rounded-xl border border-gray-800 shadow-lg gap-4">
      <div>
        <h2 class="text-xl font-bold text-gray-100 flex items-center gap-2">
          👁 VAU-Systems Monitoreo
          <!-- Badge de Qwen eliminado según solicitado -->
        </h2>
      </div>
      <div class="flex flex-wrap items-center gap-2 sm:gap-4 bg-gray-800 px-4 py-2 rounded-lg sm:rounded-full border border-gray-700 w-full sm:w-auto">
        <span class="text-xs font-mono text-gray-300">GPU: {{ vauData.hardware.temp_gpu || 0 }}°C</span>
        <span class="text-xs font-mono text-gray-300">RAM: {{ vauData.hardware.ram_uso }}</span>
        <span class="text-xs font-mono text-emerald-400 font-bold">{{ vauData.hardware.fps || 0 }} FPS</span>
      </div>
    </header>

    <div class="grid grid-cols-1 xl:grid-cols-3 gap-6">
        
      <div class="flex flex-col gap-3 xl:col-span-2">
        <div class="bg-gray-900 border border-gray-800 rounded-xl overflow-hidden shadow-lg relative w-full aspect-video flex items-center justify-center bg-black">
          <img    
            v-if="isVideoLive && cameras.length > 0"    
            :src="cameras.find(c => c.id === activeCamera)?.url || cameras[0]?.url"    
            class="w-full h-full object-contain"
            alt="Feed de Inferencia en Vivo"
          />
          <div v-else class="w-full h-full flex items-center justify-center bg-black">
            <span class="text-red-500 font-mono animate-pulse text-sm sm:text-base">
              {{ cameras.length === 0 ? '[ ADQUIRIENDO CANALES DESDE EL ORQUESTADOR ]' : '[ RECONECTANDO CON EL FEED DE VIDEO ]' }}
            </span>
          </div>
          <div class="absolute top-4 left-4 bg-black/70 backdrop-blur px-2 py-1 rounded border border-gray-600">
            <span class="text-xs font-mono text-emerald-400">● STREAM CAM-0{{ activeCamera || 'X' }}</span>
          </div>
        </div>
          
        <div class="flex gap-2 overflow-x-auto pb-2 custom-scrollbar">
          <button v-for="cam in cameras" :key="cam.id" @click="activeCamera = cam.id"
            class="flex-1 min-w-[120px] py-2 text-xs font-mono rounded border transition-colors whitespace-nowrap"
            :class="activeCamera === cam.id ? 'bg-cyan-900/50 border-cyan-500 text-cyan-400' : 'bg-gray-900 border-gray-800 text-gray-500 hover:bg-gray-800'">
            {{ cam.name }}
          </button>
        </div>
      </div>

      <div class="bg-gray-901 p-5 rounded-xl border shadow-md flex flex-col h-auto transition-colors duration-300"
           :class="(vauData.veredicto.estado === 'CRITICO' || vauData.veredicto.estado === 'ALERTA') ? 'border-red-500/50 bg-red-950/20' : 'border-gray-800'">
        <h3 class="text-gray-400 text-xs font-bold uppercase tracking-widest mb-4">Resolución Cognitiva VLM</h3>
          
        <div class="flex items-center gap-3 mb-4">
          <div class="w-3 h-3 rounded-full shrink-0" :class="(vauData.veredicto.estado === 'CRITICO' || vauData.veredicto.estado === 'ALERTA') ? 'bg-red-500 animate-pulse' : 'bg-emerald-500'"></div>
          <span class="text-xl sm:text-2xl font-black truncate" :class="(vauData.veredicto.estado === 'CRITICO' || vauData.veredicto.estado === 'ALERTA') ? 'text-red-400' : 'text-emerald-400'">
            {{ vauData.veredicto.estado }}
          </span>
        </div>
          
        <div class="mb-4">
          <div class="w-full bg-gray-800 rounded-full h-2 mb-1">
            <div class="h-2 rounded-full transition-all duration-500"    
                 :class="vauData.veredicto.riesgo > 6 ? 'bg-red-500' : (vauData.veredicto.riesgo > 3 ? 'bg-amber-500' : 'bg-emerald-500')"
                 :style="{ width: `${vauData.veredicto.riesgo * 10}%` }"></div>
          </div>
          <span class="text-[10px] text-gray-500 font-mono">ÍNDICE DE AMENAZA: {{ vauData.veredicto.riesgo }}/10</span>
        </div>

        <p class="text-xs font-medium text-gray-300 leading-relaxed bg-gray-950 p-3 rounded border border-gray-800 grow overflow-y-auto custom-scrollbar min-h-[100px] xl:max-h-[220px]">
          "{{ vauData.veredicto.descripcion }}"
        </p>
      </div>
    </div>

    <div class="bg-gray-900 p-4 rounded-xl border border-gray-800 shadow-md flex flex-col h-[200px]">
      <h3 class="text-gray-400 text-xs font-bold uppercase tracking-widest mb-3">Terminal de Tubería Local</h3>
      <div class="flex-1 overflow-y-auto space-y-1.5 pr-2 custom-scrollbar">
        <div v-for="log in logsPanel" :key="log.id" class="font-mono text-[10px] sm:text-[11px] p-2 rounded bg-black border-l-2 break-words"
             :class="{
               'border-emerald-500 text-emerald-400': log.type === 'success',
               'border-red-500 text-red-400': log.type === 'alert',
               'border-red-600 text-red-500': log.type === 'error',
               'border-blue-500 text-gray-400': log.type === 'info'
             }">
          <span class="opacity-50 mr-2 shrink-0"> Rhine-Core [{{ log.time }}] </span>
          {{ log.msg }}
        </div>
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
