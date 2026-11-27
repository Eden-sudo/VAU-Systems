import torch
import torch.nn as nn

class BloqueEspacioTemporal(nn.Module):
    """Clase base que simula las capas de convolución espacial y temporal de ST-GCN"""
    def __init__(self):
        super(BloqueEspacioTemporal, self).__init__()
        # Convolución en el dominio del tiempo (ventana de 30 frames) y espacio (17 articulaciones)
        self.conv_espacial = nn.Conv2d(3, 64, kernel_size=(1, 1))
        self.conv_temporal = nn.Conv2d(64, 128, kernel_size=(9, 1), padding=(4, 0))
        self.relu = nn.ReLU()
        self.fc = nn.Linear(128 * 30 * 17, 2) # Clasificación binaria: Normal (0) o Anomalía/Robo (1)

    def forward(self, x):
        # x shape esperado: [1, 3, 30, 17]
        x = self.relu(self.conv_espacial(x))
        x = self.relu(self.conv_temporal(x))
        x = x.view(x.size(0), -1)
        x = self.fc(x)
        return x

# 1. Instanciar el modelo de despliegue
modelo_stgcn = BloqueEspacioTemporal()
modelo_stgcn.eval()

# 2. Definir el tensor dummy con el tamaño exacto que consume node_stgcn.py
# [Batch=1, Canales=3, Frames=30, Keypoints=17]
tensor_dummy = torch.randn(1, 3, 30, 17)

# 3. Exportar el grafo a formato neutral ONNX
ruta_onnx = "stgcn.onnx"
torch.onnx.export(
    modelo_stgcn,
    tensor_dummy,
    ruta_onnx,
    input_names=['input_skeletons'],
    output_names=['output_scores'],
    opset_version=17
)

print(f"[*] Grafo estructural ST-GCN exportado exitosamente en: {ruta_onnx}")
