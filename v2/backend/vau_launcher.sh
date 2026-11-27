#!/bin/bash
# VAU-Systems V2: Lanzador Maestro con Microservicios

PROJECT_ROOT="${VAU_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
CORE_DIR="$PROJECT_ROOT/inference/core"
NODES_DIR="$PROJECT_ROOT/inference/nodes"
API_DIR="$PROJECT_ROOT/api"
LOGS_DIR="$PROJECT_ROOT/logs"

mkdir -p "$LOGS_DIR"
# Ring buffer left by a run that did not shut down cleanly
rm -f /dev/shm/vau_ring_buffer

cleanup() {
    trap - SIGINT SIGTERM
    echo -e "\n[LAUNCHER] Apagando ecosistema de forma segura..."
    pkill -15 -f "orchestrator.py" 2>/dev/null
    pkill -15 -f "node_slm_eval.py" 2>/dev/null
    pkill -15 -f "node_yolo_pose.py" 2>/dev/null
    pkill -15 -f "node_stgcn.py" 2>/dev/null
    pkill -15 -f "node_qdrant.py" 2>/dev/null
    pkill -15 -f "server.py" 2>/dev/null
    pkill -15 -f "cloudflared" 2>/dev/null
    fuser -k 5555/tcp 5557/tcp 5558/tcp 8000/tcp > /dev/null 2>&1
    sleep 2
    echo "[LAUNCHER] Memoria y puertos purgados. Adiós."
    exit 0
}
trap cleanup SIGINT SIGTERM

clear
[ -f "$PROJECT_ROOT/env_vau_v2/bin/activate" ] && source "$PROJECT_ROOT/env_vau_v2/bin/activate"
cd "$PROJECT_ROOT"

# --- FASE 1: AISLAMIENTO DE MEMORIA CMA ---
echo "[INIT] Paso 1: Encendiendo Orquestador (GStreamer + HAL) para asegurar Memoria CMA..."
> "$LOGS_DIR/orchestrator.log"
python3 -u "$CORE_DIR/orchestrator.py" > "$LOGS_DIR/orchestrator.log" 2>&1 &

echo -n "[INIT] Esperando que GStreamer asegure los bloques de video"
while ! grep -q "Energizando hardware" "$LOGS_DIR/orchestrator.log"; do
    if ! pgrep -f "orchestrator.py" > /dev/null; then
        echo -e "\n[!] Error crítico en Orquestador. Revisa logs."
        cleanup
    fi
    echo -n "."
    sleep 1
done
echo -e "\n[INIT] ¡Memoria de video CMA asegurada!"

# --- FASE 2: API SERVER ---
echo "[INIT] Paso 2: Encendiendo Servidor API FastAPI..."
python3 -u "$API_DIR/server.py" > "$LOGS_DIR/api_server.log" 2>&1 &
sleep 3

# --- FASE 3: IAs ---
echo "[INIT] Paso 3: Cargando Juez Semántico (Ollama API)..."
> "$LOGS_DIR/node_slm_eval.log"
python3 -u "$NODES_DIR/node_slm_eval.py" > "$LOGS_DIR/node_slm_eval.log" 2>&1 &

echo "[INIT] Paso 4: Despertando Motores TensorRT..."
python3 -u "$NODES_DIR/node_yolo_pose.py" > "$LOGS_DIR/node_yolo_pose.log" 2>&1 &
sleep 5
python3 -u "$NODES_DIR/node_stgcn.py" > "$LOGS_DIR/node_stgcn.log" 2>&1 &
python3 -u "$NODES_DIR/node_qdrant.py" > "$LOGS_DIR/node_qdrant.log" 2>&1 &
sleep 5

# --- FASE 4: RED ---
if [ -n "$VAU_NO_TUNNEL" ] || ! command -v cloudflared > /dev/null; then
    echo ""
    echo "=========================================================="
    echo -e " 🟢 SISTEMA CORE OPERATIVO (solo local)"
    echo -e " 🔗 http://127.0.0.1:8000"
    echo "=========================================================="
    echo ""
else
echo "[INIT] Paso 5: Abriendo canal seguro con Cloudflare..."
rm -f "$LOGS_DIR/tunnel.log"
cloudflared tunnel --protocol http2 --url http://127.0.0.1:8000 > "$LOGS_DIR/tunnel.log" 2>&1 &

echo -n "[INIT] Negociando enlace público con Cloudflare"
while ! grep -q "https://.*\.trycloudflare\.com" "$LOGS_DIR/tunnel.log"; do
    echo -n "."
    sleep 1
done
echo " ¡Túnel establecido!"

CLOUDFLARE_URL=$(grep -oE "https://[a-zA-Z0-9.-]+\.trycloudflare\.com" "$LOGS_DIR/tunnel.log" | head -n 1)

echo ""
echo "=========================================================="
echo -e " 🟢 SISTEMA CORE OPERATIVO Y DISPONIBLE"
echo -e " 🔗 ${CLOUDFLARE_URL}"
echo "=========================================================="
echo ""
fi

wait
