# Datos de ejemplo

Archivos CSV generados por `biomecanica_STS_finalcreo.py` a partir de los videos:

- `sujeto1_izq.mp4` → `sujeto1_izq.csv`
- `sujeto1_der.mp4` → `sujeto1_der.csv`

Cada CSV contiene, por frame:
- `frame`: número de frame
- `lado`: `izq` o `der`
- `hombro_cadera_ref_cm`: distancia de referencia ingresada
- Ángulos: tobillo, rodilla, cadera, brazo, cuello vertical, cabeza-cuello
- Coordenadas de landmarks (x, y) normalizadas y en píxeles

Los videos originales no se incluyen por su tamaño.
