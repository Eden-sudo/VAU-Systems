import os
import sys
import json
import time
import numpy as np
import zmq
import cv2
import base64
import requests
from multiprocessing import shared_memory, resource_tracker

DIRECTORIO_NODES = os.path.dirname(os.path.abspath(__file__))
DIRECTORIO_INFERENCE = os.path.dirname(DIRECTORIO_NODES)
RAIZ_PROYECTO = os.path.dirname(DIRECTORIO_INFERENCE)
sys.path.append(RAIZ_PROYECTO)

from config.vau_constants import SHM_NAME, MATRIX_SHAPE, MATRIX_DTYPE, HEIGHT, WIDTH, CHANNELS, PORT_ALERTS, PORT_REPORTS

class NodoSlmEval:
    def __init__(self, zmq_in_port=PORT_ALERTS, zmq_out_port=PORT_REPORTS):
        print("[SLM-EVAL] Iniciando cliente API de Ollama (Moondream2)...")
        
        self.context_zmq = zmq.Context()
        self.sub_socket = self.context_zmq.socket(zmq.SUB)
        self.sub_socket.connect(f"tcp://localhost:{zmq_in_port}")
        self.sub_socket.setsockopt_string(zmq.SUBSCRIBE, "vau/alerts")
        
        self.pub_socket = self.context_zmq.socket(zmq.PUB)
        self.pub_socket.bind(f"tcp://*:{zmq_out_port}")
        self.estado = "IDLE"
        
        self.ultimo_analisis = {0: 0, 1: 0, 2: 0, 3: 0}
        self.cooldown_segundos = 5.0
        
        print("[SLM-EVAL] Anclando al Bus de Memoria POSIX de forma permanente...")
        self.shm_ia = None
        while self.shm_ia is None:
            try:
                self.shm_ia = shared_memory.SharedMemory(name=SHM_NAME)
                # Parche definitivo: Desvincular del tracker del proceso local
                try: resource_tracker.unregister(self.shm_ia._name, "shared_memory")
                except: pass
                self.matriz_global = np.ndarray(MATRIX_SHAPE, dtype=MATRIX_DTYPE, buffer=self.shm_ia.buf)
                print("[SLM-EVAL] ¡Anclaje a memoria exitoso!")
            except FileNotFoundError:
                time.sleep(1)
        
        try:
            requests.get("http://localhost:11434/")
            print("[SLM-EVAL] Conexión con Ollama establecida con éxito. Estado: IDLE.")
        except Exception:
            print("[!] Error crítico: No se pudo conectar a Ollama en el puerto 11434.")
            sys.exit(1)

    def parsear_veredicto(self, respuesta_texto):
        import re
        numeros = re.findall(r'\b(10|[1-9])\b', respuesta_texto)
        if numeros: return int(numeros[0])
        return 5

    def ejecutar_analisis_multimodal(self, frame_numpy, tipo_alerta, camera_id):
        frame_pequeno = cv2.resize(frame_numpy, (378, 378))
        frame_rgb = cv2.cvtColor(frame_pequeno, cv2.COLOR_BGR2RGB)
        ret, buffer = cv2.imencode('.jpg', frame_rgb, [cv2.IMWRITE_JPEG_QUALITY, 60])
        if not ret: return "Error al codificar imagen.", 5
            
        img_b64 = base64.b64encode(buffer).decode('utf-8')
        # Moondream2 solo entiende inglés: con el prompt en español devolvía texto vacío o basura.
        motivo = {"Kinetic_Violence": "possible physical violence",
                  "Structural_Anomaly": "an unusual change in the scene"}.get(tipo_alerta, "suspicious activity")
        prompt_sistema = (f"Security camera {camera_id + 1} raised an alert for {motivo}. "
                          "Briefly describe what the people in the image are doing.")
        
        payload = {
            "model": "moondream", 
            "prompt": prompt_sistema, 
            "images": [img_b64], 
            "stream": False,
            "keep_alive": "5m",
            "options": {
                "num_ctx": 1024,   
                "num_predict": 60, 
                "temperature": 0.0 
            }
        }
        
        try:
            res = requests.post("http://localhost:11434/api/generate", json=payload, timeout=15)
            res.raise_for_status()
            respuesta = res.json().get("response", "Sin respuesta.")
        except Exception as e:
            respuesta = f"Fallo de inferencia en Ollama: {e}"
            
        nivel_threat = self.parsear_veredicto(respuesta)
        return respuesta, nivel_threat

    def procesar_loop(self):
        print("[SLM-EVAL] El Juez está escuchando el bus de alertas...")
        try:
            while True:
                topic, msg_bytes = self.sub_socket.recv_multipart()
                payload_alerta = json.loads(msg_bytes.decode('utf-8'))
                idx_memoria = payload_alerta["ring_buffer_index"]
                camera_id = payload_alerta["camera_id"]
                tipo_alerta = payload_alerta.get("anomaly_type", "Comportamiento Sospechoso")
                
                ahora = time.time()
                if ahora - self.ultimo_analisis.get(camera_id, 0) < self.cooldown_segundos:
                    continue 
                
                self.estado = "BUSY"
                self.ultimo_analisis[camera_id] = ahora
                
                frame_real = self.matriz_global[camera_id][idx_memoria]
                frame_incidente = np.copy(frame_real)
                
                inicio_inferencia = time.time()
                descripcion, nivel_amenaza = self.ejecutar_analisis_multimodal(frame_incidente, tipo_alerta, camera_id)
                latencia = (time.time() - inicio_inferencia) * 1000
                
                reporte_final = {
                    "uuid_incidente": f"VAU-{camera_id}-{int(time.time())}",
                    "camera_id": camera_id, 
                    "timestamp": time.time(),
                    "origen_alerta": payload_alerta.get("trigger_node", "YOLO-STGCN"),
                    "latencia_slm_ms": latencia,
                    "descripcion_semantica": descripcion,
                    "nivel_amenaza": nivel_amenaza,
                    "buffer_index_evidencia": idx_memoria
                }
                self.pub_socket.send_multipart([b"vau/final_report", json.dumps(reporte_final).encode('utf-8')])
                self.estado = "IDLE"
                
        except KeyboardInterrupt:
            pass
        except Exception as e:
            print(f"\n[!] Colapso crítico del Juez: {e}")
        finally:
            self.sub_socket.close()
            self.pub_socket.close()
            self.context_zmq.term()
            if self.shm_ia: self.shm_ia.close()

if __name__ == "__main__":
    nodo = NodoSlmEval()
    nodo.procesar_loop()
