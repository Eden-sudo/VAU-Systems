import sys
import os
import json
import time
import numpy as np
import zmq
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

class NodoQdrant:
    def __init__(self, zmq_in_port="5555", zmq_out_port="5557"):
        print("[QDRANT-EDGE] Inicializando buscador de anomalías estructurales...")
        
        # Conexión al bus de frames
        self.context_zmq = zmq.Context()
        self.sub_socket = self.context_zmq.socket(zmq.SUB)
        self.sub_socket.connect(f"tcp://localhost:{zmq_in_port}")
        self.sub_socket.setsockopt_string(zmq.SUBSCRIBE, "vau/frames")
        
        self.pub_socket = self.context_zmq.socket(zmq.PUB)
        self.pub_socket.bind(f"tcp://*:{zmq_out_port}")
        
        # Inicialización de Qdrant en modo local persistente en almacenamiento
        self.client = QdrantClient(path="models/qdrant_local")
        self.collection_name = "vau_structural_baseline"
        self.setup_db()

    def setup_db(self):
        """Asegura la existencia de la colección de la línea base estructural"""
        if not self.client.collection_exists(self.collection_name):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=128, distance=Distance.COSINE),
            )
            print("[QDRANT-EDGE] Nueva colección estructural creada en disco.")

    def generar_embedding_ligero(self, frame):
        """
        Genera un descriptor matemático de la geometría de la escena.
        Diseñado para ejecutar funciones matemáticas simples en la Jetson sin pesar.
        """
        # Reducción drástica para análisis geométrico base
        gris = np.mean(frame, axis=2)
        bloques = np.array_split(gris, 8, axis=0)
        embedding = []
        for b in bloques:
            sub_bloques = np.array_split(b, 16, axis=1)
            for sb in sub_bloques:
                embedding.append(np.mean(sb))
        
        vec = np.array(embedding, dtype=np.float32)
        norma = np.linalg.norm(vec)
        return (vec / norma).tolist() if norma > 0 else vec.tolist()

    def procesar_loop(self, gestor_hal=None):
        print("[QDRANT-EDGE] Escuchando alteraciones en la normalidad espacial...")
        try:
            while True:
                topic, msg_bytes = self.sub_socket.recv_multipart()
                meta_frame = json.loads(msg_bytes.decode('utf-8'))
                
                idx_memoria = meta_frame["ring_buffer_index"]
                camera_id = meta_frame["camera_id"]
                
                try:
                    shm_ia = shared_memory.SharedMemory(name="vau_ring_buffer")
                    matriz_global = np.ndarray((30, 1080, 1920, 3), dtype=np.uint8, buffer=shm_ia.buf)

                    # ¡LEEMOS EL FRAME REAL DESDE EL ORQUESTADOR EN ZERO-COPY!
                    frame_incidente = matriz_global[idx_memoria]

                    # Ejecutamos la IA sobre el frame
                    # descripcion, nivel = self.ejecutar_analisis_multimodal(frame_incidente, tipo_alerta)

                    shm_ia.close() # Cerramos el acceso hasta la próxima
                except Exception as e:
                    # Si la memoria falla, analizamos cuadro negro por seguridad
                    frame_incidente = np.zeros((1080, 1920, 3), dtype=np.uint8)
                
                # Extraer vector descriptor de la imagen actual
                vector_actual = self.generar_embedding_ligero(frame)
                
                # Buscar correspondencias en la base de datos local
                resultados = self.client.search(
                    collection_name=self.collection_name,
                    query_vector=vector_actual,
                    limit=1
                )
                
                if resultados:
                    similitud = resultados[0].score
                    # Si el entorno cambió demasiado respecto a la línea base (baja similitud)
                    if similitud < 0.70:
                        payload_alerta = {
                            "camera_id": camera_id,
                            "timestamp": time.time(),
                            "ring_buffer_index": idx_memoria,
                            "trigger_node": "qdrant",
                            "anomaly_type": "Structural_Alteration",
                            "confidence_score": float(1.0 - similitud)
                        }
                        print(f"[QDRANT-EDGE] Desviación estructural en Cámara {camera_id}: {similitud:.2f}")
                        self.pub_socket.send_multipart([
                            b"vau/alerts",
                            json.dumps(payload_alerta).encode('utf-8')
                        ])
                else:
                    # Almacenamiento inicial automático si la base de datos está vacía (Fase de calibración)
                    self.client.upsert(
                        collection_name=self.collection_name,
                        points=[{"id": int(time.time() * 1000), "vector": vector_actual, "payload": {"camera": camera_id}}]
                    )
                    
        except KeyboardInterrupt:
            print("\n[Qdrant-Edge] Desconectando almacenamiento indexado...")
        finally:
            self.sub_socket.close()
            self.pub_socket.close()
            self.context_zmq.term()
