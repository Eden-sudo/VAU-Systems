from ultralytics import YOLO

# Cargar el modelo
model = YOLO('yolov8n-pose.pt')

# Exportar a ONNX (Formato intermedio neutro)
model.export(format='onnx', imgsz=640)
