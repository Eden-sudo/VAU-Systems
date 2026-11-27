<script setup>
// Recibimos los datos en tiempo real desde el componente padre
defineProps({
  ip: {  
    type: String,  
    default: '127.0.0.1'  
  },
  isConnected: {  
    type: Boolean,  
    default: false  
  },
  stats: {  
    type: Object,  
    default: () => ({ gpu_util: 0, cpu_util: 0, temp_gpu: 0, ram_uso: 'Calculando...' })  
  }
})
</script>

<template>
  <div class="bg-gray-900 border border-gray-800 p-6 rounded-xl shadow-lg h-full flex flex-col overflow-y-auto custom-scrollbar">
    
    <!-- Encabezado -->
    <div class="flex justify-between items-center mb-6 border-b border-gray-800 pb-4 shrink-0">
      <h2 class="text-xl font-bold text-gray-200 uppercase tracking-widest flex items-center gap-2">
        <span class="text-2xl">⚙</span> Estado del Hardware (Jetson)
      </h2>
      <span :class="isConnected ? 'text-emerald-400 bg-emerald-900/30 border-emerald-500' : 'text-red-400 bg-red-900/30 border-red-500'"  
            class="px-3 py-1 text-xs font-mono border rounded animate-pulse">
        {{ isConnected ? 'EN LÍNEA' : 'FUERA DE LÍNEA' }}
      </span>
    </div>

    <!-- Lista Vertical de Métricas -->
    <div class="flex flex-col gap-3 font-mono text-sm mb-6 shrink-0">
       
      <!-- 1. Nodo de Conexión -->
      <div class="p-4 bg-black rounded-lg border border-gray-800 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div class="w-48 shrink-0">
          <p class="text-gray-500 text-[10px] tracking-wider">NODO DE RED</p>
          <p class="text-lg text-gray-300">{{ ip }}</p>
        </div>
        <div class="flex-1 text-right sm:text-left">
          <p :class="isConnected ? 'text-emerald-400' : 'text-red-500'" class="text-xs">
            {{ isConnected ? 'Socket ZMQ/WS Activo' : 'Socket Desconectado' }}
          </p>
        </div>
      </div>

      <!-- 2. GPU (Tegra) -->
      <div class="p-4 bg-black rounded-lg border border-gray-800 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div class="w-48 shrink-0">
          <p class="text-gray-500 text-[10px] tracking-wider">GPU (NÚCLEOS CUDA)</p>
          <p class="text-2xl font-bold" :class="stats.temp_gpu > 75 ? 'text-red-400' : 'text-orange-400'">
            {{ stats.temp_gpu || 0 }}°C
          </p>
        </div>
        <div class="flex-1 w-full">
          <p class="text-gray-400 text-[10px] mb-1">Carga de Trabajo: {{ stats.gpu_util || 0 }}%</p>
          <div class="w-full bg-gray-900 rounded-full h-2">
            <div class="bg-orange-500 h-2 rounded-full transition-all duration-500"  
                 :style="{ width: `${stats.gpu_util || 0}%` }"></div>
          </div>
        </div>
      </div>

      <!-- 3. Pipeline / CPU -->
      <div class="p-4 bg-black rounded-lg border border-gray-800 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div class="w-48 shrink-0">
          <p class="text-gray-500 text-[10px] tracking-wider">RENDIMIENTO PIPELINE</p>
          <p class="text-2xl font-bold text-cyan-400">{{ stats.cpu_util || 0 }} FPS</p>
        </div>
        <div class="flex-1 w-full">
          <p class="text-gray-400 text-[10px] mb-1">Capacidad de Inferencia</p>
          <div class="w-full bg-gray-900 rounded-full h-2">
            <!-- Asumiendo 30 FPS como el 100% ideal para la barra -->
            <div class="bg-cyan-500 h-2 rounded-full transition-all duration-500"  
                 :style="{ width: `${Math.min((stats.cpu_util / 30) * 100, 100) || 0}%` }"></div>
          </div>
        </div>
      </div>

      <!-- 4. Memoria RAM -->
      <div class="p-4 bg-black rounded-lg border border-gray-800 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div class="w-48 shrink-0">
          <p class="text-gray-500 text-[10px] tracking-wider">MEMORIA UNIFICADA</p>
          <p class="text-lg font-bold text-blue-400">{{ stats.ram_uso }}</p>
        </div>
        <div class="flex-1 w-full">
          <p class="text-gray-400 text-[10px]">OS, Buffer Zero-Copy y Tensores VLM</p>
        </div>
      </div>

    </div>

    <!-- Espacio Reservado para Configuraciones Futuras -->
    <div class="flex-1 flex flex-col">
      <h3 class="text-gray-500 text-[10px] font-mono tracking-wider mb-2 uppercase">Configuraciones de Hardware</h3>
      <div class="flex-1 border border-dashed border-gray-800 rounded-lg bg-black/50 flex flex-col items-center justify-center text-center p-6 transition-colors hover:border-gray-700">
        <span class="text-2xl mb-2 opacity-50">🛠️</span>
        <p class="text-gray-600 font-mono text-xs">Módulo de gestión de energía y comandos remotos en desarrollo.</p>
        <p class="text-gray-700 font-mono text-[10px] mt-1">(Ej: nvpmodel, reinicio de servicios, limpieza de VRAM)</p>
      </div>
    </div>

  </div>
</template>

<style scoped>
.custom-scrollbar::-webkit-scrollbar { width: 6px; }
.custom-scrollbar::-webkit-scrollbar-track { background: #000; }
.custom-scrollbar::-webkit-scrollbar-thumb { background: #374151; border-radius: 4px; }
.custom-scrollbar::-webkit-scrollbar-thumb:hover { background: #4B5563; }
</style>
