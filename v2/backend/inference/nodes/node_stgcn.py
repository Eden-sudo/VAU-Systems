import sys
import os
import json
import numpy as np
import pycuda.autoinit
import zmq
from collections import deque

class NodoSTGCN:
    def __init__(self, zmq_in_port="5556", zmq_out_port="5557", window_size=30):
        print("[ST-GCN] Inicializando analizador de dinámicas corporales...")
        
        # Configuración del Bus ZeroMQ
        self.context_zmq = zmq.Context()
        self.sub_socket = self.context_zmq.socket(zmq.SUB)
        self.sub_socket.connect(f"tcp://localhost:{zmq_in_port}")
        self.sub_socket.setsockopt_string(zmq.SUBSCRIBE, "vau/skeletons")
        
        self.pub_socket = self.context_zmq.socket(zmq.PUB)
        self.pub_socket.bind(f"tcp://*:{zmq_out_port}")
        
        self.window_size = window_size
        
        # Memoria temporal indexada: { (camera_id, person_id): deque(maxlen=window_size) }
        self.historial_posturas = {}
        print(f"[ST-GCN] Memoria temporal configurada para ventanas de {window_size} frames.")

    def evaluar_anomalia_cinetica(self, secuencia_keypoints):
        """
        Analiza la aceleración y deformación angular del esqueleto.
        En producción, aquí se inyecta la inferencia del .engine de tu ST-GCN.
        """
        # Convertir la secuencia de deques a un tensor numpy de forma (30, 17, 2)
        datos = np.array([[ [kp["x"], kp["y"]] for kp in frame] for frame in secuencia_keypoints])
        
        # Simulación matemática de firma cinética: calculamos la varianza de la velocidad
        # de los keypoints centrales (hombros/cadera) para detectar aceleraciones bruscas
        velocidades = np.diff(datos, axis=0)
        aceleraciones = np.diff(velocidades, axis=0)
        metrica_energia = np.mean(np.abs(aceleraciones))
        
        # Umbral heurístico de prueba para disparar la alerta implícita
        umbral_violencia = 0.85
        score_anomalia = min(1.0, float(metrica_energia * 10)) # Normalizado a [0, 1]
        
        return score_anomalia > umbral_violencia, score_anomalia

    def procesar_loop(self):
        print("[ST-GCN] Escuchando coordenadas de articulaciones...")
        try:
            while True:
                topic, msg_bytes = self.sub_socket.recv_multipart()
                payload = json.loads(msg_bytes.decode('utf-8'))
                
                camera_id = payload["camera_id"]
                timestamp = payload["timestamp"]
                idx_memoria = payload["ring_buffer_index"]
                detections = payload["detections"]
                
                for persona in detections:
                    # Usamos un ID único compuesto por cámara y tracking de persona
                    # Si el nvtracker no está activo temporalmente, se usa un ID genérico
                    person_id = persona.get("person_id", 0)
                    clave_rastreo = (camera_id, person_id)
                    
                    if clave_rastreo not in self.historial_posturas:
                        self.historial_posturas[clave_rastreo] = deque(maxlen=self.window_size)
                    
                    # Añadir los 17 puntos clave actuales a la ventana deslizante
                    self.historial_posturas[clave_rastreo].append(persona["keypoints"])
                    
                    # Ejecutar análisis si la ventana temporal está completa
                    if len(self.historial_posturas[clave_rastreo]) == self.window_size:
                        alerta_disparada, score = self.evaluar_anomalia_cinetica(self.historial_posturas[clave_rastreo])
                        
                        if alerta_disparada:
                            payload_alerta = {
                                "camera_id": camera_id,
                                "timestamp": timestamp,
                                "ring_buffer_index": idx_memoria,
                                "trigger_node": "stgcn",
                                "anomaly_type": "Kinetic_Violence",
                                "confidence_score": score
                            }
                            print(f"[ST-GCN] Alerta detectada en Cámara {camera_id} (Score: {score:.2f})")
                            self.pub_socket.send_multipart([
                                b"vau/alerts",
                                json.dumps(payload_alerta).encode('utf-8')
                            ])
                            
        except KeyboardInterrupt:
            print("\n[ST-GCN] Apagando nodo analítico...")
        finally:
            self.sub_socket.close()
            self.pub_socket.close()
            self.context_zmq.term()

if __name__ == "__main__":
    nodo = NodoSTGCN()
    nodo.procesar_loop()
