<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { storeToRefs } from 'pinia'
import { useVauStore } from './stores/vauStore'
import { citepConfig } from './config.js'

// Importación de las vistas modulares
import PanelVau from './views/PanelVau.vue'
import EstadoMaquina from './views/EstadoMaquina.vue'
import Historial from './views/Historial.vue'
import Analisis from './views/Analisis.vue'

const activeTab = ref('monitor')
const vauStore = useVauStore()

// Extraemos el estado reactivo centralizado del store
const { isConnected, registroMaestro } = storeToRefs(vauStore)

// Mapeamos dinámicamente los datos unificados del hardware para mantener compatibilidad con EstadoMaquina.vue
const statsMaquina = computed(() => {
  return {
    gpu_util: vauStore.vauData.hardware.gpu_util,
    cpu_util: vauStore.vauData.hardware.fps, // Usamos los FPS del pipeline como métrica activa
    temp_gpu: vauStore.vauData.hardware.temp_gpu,
    ram_uso: vauStore.vauData.hardware.ram_uso
  }
})

onMounted(() => {
  vauStore.conectarServidor()
})

onUnmounted(() => {
  vauStore.desconectar()
})
</script>

<template>
  <div class="flex flex-col md:flex-row h-screen w-full bg-gray-950 text-gray-100 overflow-hidden">
      
    <header class="md:hidden flex justify-between items-center p-4 bg-gray-900 border-b border-gray-800 shrink-0 shadow-md z-20">
      <h1 class="text-lg font-black text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-blue-500">
        {{ citepConfig.getAppName() }}
      </h1>
      <div class="flex items-center gap-2">
        <span class="text-[10px] text-gray-400 font-mono">{{ isConnected ? 'ONLINE' : 'OFFLINE' }}</span>
        <div :class="isConnected ? 'bg-emerald-500' : 'bg-red-500'" class="w-3 h-3 rounded-full animate-pulse shadow-[0_0_8px_currentColor]"></div>
      </div>
    </header>

    <aside class="bg-gray-900 flex flex-row md:flex-col border-t md:border-t-0 md:border-r border-gray-800 shadow-2xl z-20 shrink-0 order-last md:order-first md:w-64 pb-safe md:pb-0">
        
      <div class="hidden md:block p-6 border-b border-gray-800">
        <h1 class="text-xl font-black text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-blue-500">
          {{ citepConfig.getAppName() }}
        </h1>
        <div class="flex items-center gap-2 mt-2 bg-black/50 p-2 rounded border border-gray-800">
          <div :class="isConnected ? 'bg-emerald-500' : 'bg-red-500'" class="w-2 h-2 rounded-full animate-pulse shadow-[0_0_8px_currentColor]"></div>
          <span class="text-[10px] text-gray-400 font-mono tracking-widest truncate">
            IP: {{ citepConfig.SERVER_IP }}
          </span>
        </div>
      </div>

      <nav class="flex-1 flex flex-row md:flex-col justify-around md:justify-start p-2 md:p-4 md:space-y-2">
        <!-- 1. PANEL (MONITOR) -->
        <button @click="activeTab = 'monitor'"    
                :class="activeTab === 'monitor' ? 'text-cyan-400 md:bg-gray-800 md:border-gray-700 md:shadow-inner' : 'text-gray-500 hover:text-gray-300 md:hover:bg-gray-800 border-transparent'"    
                class="flex flex-col md:flex-row flex-1 md:flex-none items-center justify-center md:justify-start p-2 md:p-3 rounded-lg md:border transition-all font-mono gap-1 md:gap-3">
          <span class="text-xl md:text-sm">👁</span>
          <span class="text-[10px] md:text-sm">Panel</span>
        </button>
          
        <!-- 2. SERVIDOR -->
        <button @click="activeTab = 'maquina'"    
                :class="activeTab === 'maquina' ? 'text-cyan-400 md:bg-gray-800 md:border-gray-700 md:shadow-inner' : 'text-gray-500 hover:text-gray-300 md:hover:bg-gray-800 border-transparent'"    
                class="flex flex-col md:flex-row flex-1 md:flex-none items-center justify-center md:justify-start p-2 md:p-3 rounded-lg md:border transition-all font-mono gap-1 md:gap-3">
          <span class="text-xl md:text-sm">⚙</span>
          <span class="text-[10px] md:text-sm">Servidor</span>
        </button>

        <!-- 3. ANÁLISIS -->
        <button @click="activeTab = 'analisis'"    
                :class="activeTab === 'analisis' ? 'text-cyan-400 md:bg-gray-800 md:border-gray-700 md:shadow-inner' : 'text-gray-500 hover:text-gray-300 md:hover:bg-gray-800 border-transparent'"    
                class="flex flex-col md:flex-row flex-1 md:flex-none items-center justify-center md:justify-start p-2 md:p-3 rounded-lg md:border transition-all font-mono gap-1 md:gap-3">
          <span class="text-xl md:text-sm">🔍</span>
          <span class="text-[10px] md:text-sm">Análisis</span>
        </button>
          
        <!-- 4. REGISTROS -->
        <button @click="activeTab = 'historial'"    
                :class="activeTab === 'historial' ? 'text-cyan-400 md:bg-gray-800 md:border-gray-700 md:shadow-inner' : 'text-gray-500 hover:text-gray-300 md:hover:bg-gray-800 border-transparent'"    
                class="flex flex-col md:flex-row flex-1 md:flex-none items-center justify-center md:justify-start p-2 md:p-3 rounded-lg md:border transition-all font-mono gap-1 md:gap-3">
          <span class="text-xl md:text-sm">📜</span>
          <span class="text-[10px] md:text-sm">Registros</span>
        </button>

        <!-- 5. COMANDOS / TERMINAL (Propuesta deshabilitada) -->
        <button disabled
                class="flex flex-col md:flex-row flex-1 md:flex-none items-center justify-center md:justify-start p-2 md:p-3 rounded-lg border border-transparent font-mono gap-1 md:gap-3 text-gray-700 opacity-50 cursor-not-allowed">
          <span class="text-xl md:text-sm">💻</span>
          <span class="text-[10px] md:text-sm flex flex-col md:flex-row items-center gap-1">
            Comandos
            <span class="text-[8px] bg-gray-800 text-gray-500 px-1 rounded hidden md:inline-block">WIP</span>
          </span>
        </button>
      </nav>
        
      <div class="hidden md:block p-4 border-t border-gray-800 text-[10px] text-gray-600 font-mono text-center">
        v1.0.0-rc | ZeroMQ Async
      </div>
    </aside>

    <main class="flex-1 p-4 md:p-8 overflow-y-auto bg-gray-950">
      <transition name="fade" mode="out-in">
        <keep-alive>
          <PanelVau v-if="activeTab === 'monitor'" />
          <EstadoMaquina v-else-if="activeTab === 'maquina'"    
                         :ip="citepConfig.SERVER_IP"    
                         :isConnected="isConnected"    
                         :stats="statsMaquina" />
          <Historial v-else-if="activeTab === 'historial'"    
                     :logs="registroMaestro" />
          <Analisis v-else-if="activeTab === 'analisis'" />
        </keep-alive>
      </transition>
    </main>
  </div>
</template>

<style>
.pb-safe {
  padding-bottom: env(safe-area-inset-bottom);
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
  transform: translateY(5px);
}
</style>
