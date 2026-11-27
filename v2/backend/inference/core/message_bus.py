import zmq
import json

class MessageBus:
    """
    Infraestructura de comunicaciones centralizada para VAU-Systems.
    Abstrae las conexiones Pub/Sub de ZeroMQ para asegurar la asincronía.
    """
    def __init__(self):
        self.context = zmq.Context.instance()

    def crear_publicador(self, endpoint: str) -> zmq.Socket:
        socket = self.context.socket(zmq.PUB)
        socket.setsockopt(zmq.SNDHWM, 1000)
        socket.bind(endpoint)
        return socket

    def crear_suscriptor(self, endpoint: str, topic: str) -> zmq.Socket:
        socket = self.context.socket(zmq.SUB)
        socket.setsockopt(zmq.RCVHWM, 1000)
        socket.connect(endpoint)
        socket.setsockopt_string(zmq.SUBSCRIBE, topic)
        return socket

    @staticmethod
    def enviar_payload(socket: zmq.Socket, topic: str, payload: dict):
        msg_bytes = json.dumps(payload).encode('utf-8')
        socket.send_multipart([topic.encode('utf-8'), msg_bytes])

    @staticmethod
    def recibir_payload(socket: zmq.Socket) -> tuple:
        topic_bytes, msg_bytes = socket.recv_multipart()
        topic = topic_bytes.decode('utf-8')
        payload = json.loads(msg_bytes.decode('utf-8'))
        return topic, payload
