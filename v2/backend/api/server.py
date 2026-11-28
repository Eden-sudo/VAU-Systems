import subprocess
import os
import sys
import json
import asyncio
import cv2
import zmq
import zmq.asyncio
import numpy as np
from multiprocessing import shared_memory, resource_tracker
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(BASE_DIR))
from config.vau_constants import PORT_FRAMES, PORT_ALERTS, PORT_REPORTS, SHM_NAME, MATRIX_SHAPE, MATRIX_DTYPE, HEIGHT, WIDTH

MATRIZ_GLOBAL = None
# Keep the SharedMemory object alive: if it is garbage-collected its mmap is closed and
# MATRIZ_GLOBAL points to unmapped memory (segfault when the client that opened it disconnects).
SHM_GLOBAL = None
ULTIMOS_INDICES = {0: 0, 1: 0, 2: 0, 3: 0}
FPS_PIPELINE = 0

zmq_context = zmq.asyncio.Context()
app = FastAPI(title="VAU Systems API - Servidor Autónomo")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        config_camaras = {
            "tipo": "config_camaras",
            "datos": [
                {"id": 0, "name": "CAM-01 (Inferencia Edge)", "url": "/video_feed/0"},
                {"id": 1, "name": "CAM-02 (Perímetro)", "url": "/video_feed/1"},
                {"id": 2, "name": "CAM-03 (Almacén)", "url": "/video_feed/2"},
                {"id": 3, "name": "CAM-04 (Térmica)", "url": "/video_feed/3"}
            ]
        }
        await websocket.send_json(config_camaras)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_json(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass

manager = ConnectionManager()

async def bus_frames_listener():
    global ULTIMOS_INDICES, FPS_PIPELINE
    sub_frames = zmq_context.socket(zmq.SUB)
    sub_frames.connect(f"tcp://127.0.0.1:{PORT_FRAMES}")
    sub_frames.setsockopt_string(zmq.SUBSCRIBE, "")  
    
    frames_contados = 0
    t_inicio = asyncio.get_event_loop().time()
    while True:
        try:
            parts = await sub_frames.recv_multipart()
            payload = json.loads(parts[-1].decode('utf-8'))
            if "ring_buffer_index" in payload and "camera_id" in payload:
                ULTIMOS_INDICES[payload["camera_id"]] = payload["ring_buffer_index"]
                frames_contados += 1
                t_actual = asyncio.get_event_loop().time()
                if t_actual - t_inicio >= 1.0:
                    FPS_PIPELINE = int(frames_contados / (t_actual - t_inicio))
                    frames_contados = 0
                    t_inicio = t_actual
        except Exception:
            await asyncio.sleep(0.01)

async def bus_alertas_listener():
    sub_alerts = zmq_context.socket(zmq.SUB)
    sub_alerts.connect(f"tcp://127.0.0.1:{PORT_ALERTS}")  
    sub_alerts.connect(f"tcp://127.0.0.1:{PORT_REPORTS}") 
    sub_alerts.setsockopt_string(zmq.SUBSCRIBE, "")
    
    while True:
        try:
            parts = await sub_alerts.recv_multipart()
            topic = parts[0].decode('utf-8')
            payload = json.loads(parts[1].decode('utf-8'))
            
            # Raw motion alerts arrive ~100/s with no level or description and buried the judge's
            # reports in the dashboard; only the judge's final reports are shown.
            if topic == "vau/final_report":
                riesgo = payload.get("nivel_amenaza", payload.get("risk_score", 0))
                estado_visual = "CRITICO" if riesgo >= 8 else "ALERTA" if riesgo >= 5 else "DESPEJADO"
                # Label the report with its camera (same numbering as the dashboard buttons, CAM-01..04);
                # the prefix shows up in both the log and the verdict panel without rebuilding the frontend.
                cam = payload.get("camera_id")
                etiqueta = f"[CAM-0{cam + 1}] " if isinstance(cam, int) else ""

                paquete_alerta = {
                    "tipo": "alerta",
                    "datos": {
                        "estado": estado_visual,
                        "riesgo": riesgo,
                        "camara": cam,
                        "descripcion": etiqueta + payload.get("descripcion_semantica", "Evento registrado.").strip()
                    }
                }
                await manager.broadcast_json(paquete_alerta)
        except Exception:
            await asyncio.sleep(0.1)

async def monitor_hardware_loop():
    global FPS_PIPELINE
    has_jtop = False
    try:
        from jtop import jtop
        has_jtop = True
    except ImportError:
        pass

    jetson_ctx = None
    if has_jtop:
        try:
            jetson_ctx = jtop()
            jetson_ctx.start()
        except Exception:
            jetson_ctx = None

    try:
        while True:
            ram_usada_gb, ram_total_gb = 0.0, 0.0
            try:
                with open('/proc/meminfo', 'r') as f:
                    lines = f.readlines()
                    mem_t = int([line.split()[1] for line in lines if line.startswith('MemTotal:')][0])
                    mem_a = int([line.split()[1] for line in lines if line.startswith('MemAvailable:')][0])
                    ram_total_gb = mem_t / (1024**2)
                    ram_usada_gb = (mem_t - mem_a) / (1024**2)
            except: pass

            gpu_util, cpu_util, temp_gpu = 0, 0, 0.0
            if jetson_ctx and jetson_ctx.ok():
                try:
                    temp_raw = jetson_ctx.temperature.get('GPU', 45.0)
                    temp_gpu = float(temp_raw.get('temp', 45.0)) if isinstance(temp_raw, dict) else float(temp_raw)
                    gpu_raw = jetson_ctx.gpu
                    gpu_util = int(gpu_raw.get('val', 0)) if isinstance(gpu_raw, dict) else int(gpu_raw)
                    cpu_util = int(jetson_ctx.cpu['total']['user']) if jetson_ctx.cpu and 'total' in jetson_ctx.cpu else 0
                except Exception:
                    pass
            elif not jetson_ctx:
                # PC con GPU NVIDIA: nvidia-smi en lugar de jtop
                try:
                    out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu",
                                          "--format=csv,noheader,nounits"], capture_output=True, text=True,
                                         timeout=2).stdout.split("\n")[0].split(",")
                    gpu_util, temp_gpu = int(out[0]), float(out[1])
                    with open('/proc/stat') as f:
                        v = [int(x) for x in f.readline().split()[1:]]
                    idle, total = v[3] + v[4], sum(v)
                    prev = getattr(monitor_hardware_loop, "_cpu_prev", None)
                    monitor_hardware_loop._cpu_prev = (idle, total)
                    if prev and total > prev[1]:
                        cpu_util = int(100 * (1 - (idle - prev[0]) / (total - prev[1])))
                except Exception:
                    pass

            paquete_stats = {
                "tipo": "hardware_stats",
                "datos": {
                    "gpu_util": gpu_util,
                    "cpu_util": cpu_util,
                    "temp_gpu": round(temp_gpu, 1), 
                    "ram_uso": f"{ram_usada_gb:.1f}GB / {ram_total_gb:.1f}GB",
                    "fps": FPS_PIPELINE
                }
            }
            await manager.broadcast_json(paquete_stats)
            await asyncio.sleep(1.0)
    finally:
        if jetson_ctx:
            jetson_ctx.close()

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(bus_frames_listener())
    asyncio.create_task(bus_alertas_listener())
    asyncio.create_task(monitor_hardware_loop())

@app.get("/video_feed/{camera_id}")
async def video_feed(camera_id: int):
    async def generate():
        global ULTIMOS_INDICES, MATRIZ_GLOBAL, SHM_GLOBAL
        local_bgr_buffer = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
        
        while True:
            try:
                if MATRIZ_GLOBAL is None:
                    try:
                        SHM_GLOBAL = shared_memory.SharedMemory(name=SHM_NAME)
                        try: resource_tracker.unregister(SHM_GLOBAL._name, "shared_memory")
                        except: pass
                        MATRIZ_GLOBAL = np.ndarray(MATRIX_SHAPE, dtype=MATRIX_DTYPE, buffer=SHM_GLOBAL.buf)
                    except FileNotFoundError:
                        await asyncio.sleep(0.5)
                        continue
                
                try:
                    idx_actual = ULTIMOS_INDICES.get(camera_id, 0)
                    frame_crudo = MATRIZ_GLOBAL[camera_id][idx_actual]
                    cv2.cvtColor(frame_crudo, cv2.COLOR_RGB2BGR, dst=local_bgr_buffer)
                    ret, buffer_jpeg = cv2.imencode('.jpg', local_bgr_buffer, [cv2.IMWRITE_JPEG_QUALITY, 60])
                    
                    if ret:
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n\r\n' + buffer_jpeg.tobytes() + b'\r\n')
                except Exception:
                    await asyncio.sleep(0.01)
                    continue

                await asyncio.sleep(0.04) 
            except asyncio.CancelledError:
                break 
            except Exception:
                break 

    headers = {"Cache-Control": "no-cache", "Connection": "keep-alive"}
    return StreamingResponse(generate(), media_type="multipart/x-mixed-replace; boundary=frame", headers=headers)

@app.websocket("/ws/telemetria")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True: await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

STATIC_DIR = os.path.join(BASE_DIR, "static")
if os.path.exists(STATIC_DIR):
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
