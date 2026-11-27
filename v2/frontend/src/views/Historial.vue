<script setup>
import { ref, computed } from 'vue'

// Recibimos el array maestro de logs desde App.vue
const props = defineProps({
  logs: {
    type: Array,
    default: () => []
  }
})

// Filtro reactivo
const filtroActual = ref('ALL') // 'ALL', 'VAU', 'OS', 'ALERTA'

// Computed para filtrar la lista en vivo
const logsFiltrados = computed(() => {
  if (filtroActual.value === 'ALL') return props.logs
  if (filtroActual.value === 'ALERTA') return props.logs.filter(l => l.nivel === 'CRITICO')
  return props.logs.filter(l => l.origen === filtroActual.value)
})

// Función rápida para descargar el log en texto
const descargarLogs = () => {
  const contenido = props.logs.map(l => `[${l.timestamp}] [${l.origen}] [${l.nivel}]: ${l.mensaje}`).join('\n')
  const blob = new Blob([contenido], { type: 'text/plain' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `vau_system_log_${new Date().toISOString().slice(0,10)}.txt`
  a.click()
  URL.revokeObjectURL(url)
}
</script>

<template>
  <div class="bg-gray-900 border border-gray-800 p-6 rounded-xl h-full flex flex-col shadow-lg">
    
    <!-- HEADER Y CONTROLES -->
    <div class="flex justify-between items-end mb-4 border-b border-gray-800 pb-4 shrink-0">
      <div>
        <h2 class="text-xl font-bold text-gray-200 uppercase tracking-widest flex items-center gap-2">
          <span class="text-2xl">📜</span> Registro Histórico
        </h2>
        <p class="text-xs text-gray-500 font-mono mt-1">Total de eventos en memoria: {{ logs.length }}</p>
      </div>

      <!-- Botonera de Filtros y Exportación -->
      <div class="flex gap-3">
        <div class="bg-black border border-gray-800 rounded p-1 flex font-mono text-xs">
          <button @click="filtroActual = 'ALL'" :class="filtroActual === 'ALL' ? 'bg-gray-800 text-white' : 'text-gray-500 hover:text-gray-300'" class="px-3 py-1 rounded">TODO</button>
          <button @click="filtroActual = 'VAU'" :class="filtroActual === 'VAU' ? 'bg-blue-900/50 text-blue-400' : 'text-gray-500 hover:text-gray-300'" class="px-3 py-1 rounded">IA/VAU</button>
          <button @click="filtroActual = 'OS'" :class="filtroActual === 'OS' ? 'bg-cyan-900/50 text-cyan-400' : 'text-gray-500 hover:text-gray-300'" class="px-3 py-1 rounded">JETSON/OS</button>
          <button @click="filtroActual = 'ALERTA'" :class="filtroActual === 'ALERTA' ? 'bg-red-900/50 text-red-400' : 'text-gray-500 hover:text-gray-300'" class="px-3 py-1 rounded flex items-center gap-1">
            <span class="w-2 h-2 rounded-full bg-red-500 animate-pulse"></span> ALERTAS
          </button>
        </div>
        
        <button @click="descargarLogs" class="bg-emerald-900/40 hover:bg-emerald-900 text-emerald-400 border border-emerald-700 px-4 py-1 rounded font-mono text-xs font-bold transition-colors flex items-center gap-2">
          ↓ EXPORTAR .TXT
        </button>
      </div>
    </div>

    <!-- TERMINAL DE LOGS -->
    <div class="bg-black p-4 rounded-lg border border-gray-800 flex-1 overflow-y-auto custom-scrollbar font-mono text-xs">
      
      <table class="w-full text-left border-collapse">
        <thead class="text-gray-500 border-b border-gray-800 sticky top-0 bg-black">
          <tr>
            <th class="py-2 px-3 font-normal w-40">TIMESTAMP</th>
            <th class="py-2 px-3 font-normal w-24">ORIGEN</th>
            <th class="py-2 px-3 font-normal w-24">NIVEL</th>
            <th class="py-2 px-3 font-normal">MENSAJE</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="log in logsFiltrados" :key="log.id" 
              class="border-b border-gray-900/50 hover:bg-gray-900/50 transition-colors"
              :class="{ 'bg-red-950/10': log.nivel === 'CRITICO' }">
            
            <!-- Timestamp -->
            <td class="py-2 px-3 text-gray-500 whitespace-nowrap">{{ log.timestamp }}</td>
            
            <!-- Origen (VAU o OS) -->
            <td class="py-2 px-3">
              <span class="px-2 py-0.5 rounded text-[10px] font-bold"
                    :class="log.origen === 'VAU' ? 'bg-blue-900/30 text-blue-400 border border-blue-800' : 'bg-cyan-900/30 text-cyan-400 border border-cyan-800'">
                {{ log.origen }}
              </span>
            </td>
            
            <!-- Nivel (INFO, WARNING, CRITICO) -->
            <td class="py-2 px-3">
              <span :class="{
                'text-emerald-400': log.nivel === 'INFO',
                'text-amber-400': log.nivel === 'WARNING',
                'text-red-500 font-bold animate-pulse': log.nivel === 'CRITICO'
              }">
                {{ log.nivel }}
              </span>
            </td>
            
            <!-- Mensaje -->
            <td class="py-2 px-3 text-gray-300" :class="{'text-red-400 font-bold': log.nivel === 'CRITICO'}">
              {{ log.mensaje }}
            </td>
          </tr>
          
          <!-- Placeholder si la tabla está vacía -->
          <tr v-if="logsFiltrados.length === 0">
            <td colspan="4" class="py-8 text-center text-gray-600 italic">
              No hay registros que coincidan con el filtro actual.
            </td>
          </tr>
        </tbody>
      </table>

    </div>
  </div>
</template>

<style scoped>
.custom-scrollbar::-webkit-scrollbar { width: 6px; }
.custom-scrollbar::-webkit-scrollbar-track { background: #000; }
.custom-scrollbar::-webkit-scrollbar-thumb { background: #374151; border-radius: 4px; }
.custom-scrollbar::-webkit-scrollbar-thumb:hover { background: #4B5563; }
</style>
