# Biomecánica STS — Interfaz Unificada

Aplicación de escritorio (Python + Tkinter) para el **análisis biomecánico de Sentado-a-Parado (STS)** usando MediaPipe y OpenCV. Procesa videos de los lados derecho e izquierdo, calcula ángulos articulares, estima fases del movimiento y genera reportes en PDF.

## Características

- **Pestaña PROCESAR:** ingresá video derecho e izquierdo con su distancia hombro-cadera en cm y procesá ambos en secuencia.
- **Pestaña VISUALIZAR:** los resultados ya están cargados. Elegí lado (der/izq) y tipo de video (trackeado / skeleton). Todo automático.
- Detección automática de fase según el lado (`_izq` / `_der` en el nombre del archivo).
- Estimación de escala a partir de la distancia hombro-cadera.
- Generación de videos trackeados y skeleton (fondo negro).
- Exportación de CSV con ángulos y datos por frame.
- Generación de reporte PDF con resultados.

## Estructura del repositorio

```text
biomecanica-STS-finalcreo/
├── README.md
├── LICENSE
├── requirements.txt
├── .gitignore
├── biomecanica_STS_finalcreo.py      # Interfaz principal (Tkinter)
├── detectar_fases_STS_nuevo.py       # Detección de fases del movimiento STS
├── grabacion_3camaras.py             # Grabación simultánea con 3 cámaras
├── data/
│   ├── sujeto1_der.csv               # Datos de ejemplo (lado derecho)
│   ├── sujeto1_izq.csv               # Datos de ejemplo (lado izquierdo)
│   └── README.md                     # Descripción de los datos
├── docs/
│   └── images/                       # Capturas de pantalla (agregá las tuyas)
└── videos/
    └── README.md                     # Videos de ejemplo (no incluidos por peso)
```

## Requisitos

```bash
pip install -r requirements.txt
```

Dependencias principales:
- `opencv-python`
- `mediapipe`
- `pandas`
- `numpy`
- `scipy`
- `pillow`
- `reportlab`
- `tkinter` (incluido con Python estándar)

## Cómo usarlo

1. Cloná o descargá este repositorio.
2. Creá un entorno virtual e instalá dependencias:

   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # Linux / macOS
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. Ejecutá la aplicación:

   ```bash
   python biomecanica_STS_finalcreo.py
   ```

4. En la pestaña **PROCESAR**, seleccioná un video derecho y uno izquierdo (nombres deben contener `_der` y `_izq`), ingresá la distancia hombro-cadera en cm para cada uno, y procesá.
5. En la pestaña **VISUALIZAR**, seleccioná lado y tipo de video para ver los resultados.

## Archivos de ejemplo

En `data/` se incluyen dos archivos CSV generados a partir de `sujeto1_izq.mp4` y `sujeto1_der.mp4` como referencia de formato de salida.

Los videos originales no se incluyen por su tamaño. Se pueden encontrar en la carpeta original de Google Drive (`sujeto1_izq.mp4`, `sujeto1_der.mp4`, etc.).

## Créditos

Desarrollado por Dana Carolina Guber — Biomecánica STS, Universidad Nacional del Sur.

## Licencia

[MIT](LICENSE)
