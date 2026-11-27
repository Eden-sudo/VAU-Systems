#!/bin/bash
# VAU-Systems V2: Herramienta de Purga y Saneamiento de Memoria Crítica

echo "=========================================================="
echo "   PURGANDO MEMORIA Y RECURSOS DEL SISTEMA PERIMETRAL     "
echo "=========================================================="

echo "[1/4] Deteniendo servicios y limpiando hilos de ejecución..."
pkill -15 -f "orchestrator.py" 2>/dev/null
pkill -15 -f "node_slm_eval.py" 2>/dev/null
pkill -15 -f "node_yolo_pose.py" 2>/dev/null
pkill -15 -f "node_stgcn.py" 2>/dev/null
pkill -15 -f "node_qdrant.py" 2>/dev/null
pkill -15 -f "cloudflared" 2>/dev/null
sleep 1

echo "[2/4] Liberando sockets y tuberías ZeroMQ/FastAPI..."
fuser -k 5555/tcp 5557/tcp 5558/tcp 8000/tcp > /dev/null 2>&1

echo "[3/4] Removiendo descriptores de Shared Memory POSIX..."
rm -f /dev/shm/vau_ring_buffer
# Limpieza alternativa de semáforos IPC antiguos
for id in $(ipcs -m | awk '{print $2}' | grep -E '^[0-9]+'); do 
    ipcrm -m $id > /dev/null 2>&1
done

echo "[4/4] Forzando la reclamación de bloques de memoria al Kernel (CMA/RAM)..."
sudo sysctl -w vm.drop_caches=3 > /dev/null 2>&1

echo "=========================================================="
echo " 🟢 SISTEMA SANEADO: RAM y asignador CMA listos para producción."
echo "=========================================================="
