"""
grabacion_3camaras.py
=====================
Grabación simultánea con 3 cámaras USB para análisis biomecánico STS.
Arquitectura unificada basada en PyImageSearch (imutils.video):
- VideoStream & WebcamVideoStream
- Medición de FPS Hardware Real (imutils.video.FPS)
- Sincronización Temporal Constante (CFR Time-Sync Writer) para eliminar descalces de velocidad

Estructura de archivos generados:
    grabaciones/
        sujeto_001/
            cam0_lateral_der_YYYYMMDD_HHMMSS.avi
            cam1_frontal_YYYYMMDD_HHMMSS.avi
            cam2_lateral_izq_YYYYMMDD_HHMMSS.avi
            metadata_001.txt

Uso:
    python grabacion_3camaras.py
    python grabacion_3camaras.py --camaras 1,2,3 --fps 30 --resolucion 1280x720
    python grabacion_3camaras.py --camaras 1,2,3 --fps 20 --resolucion 640x480
"""

import cv2
import threading
import time
import os
import argparse
import datetime
import queue
from pathlib import Path


# ──────────────────────────────────────────────
#  1. CLASE FPS (Patrón PyImageSearch imutils.video.FPS)
# ──────────────────────────────────────────────

class FPS:
    """
    Calculador de FPS en tiempo real basado en imutils.video.FPS de PyImageSearch.
    Mide los frames reales entregados por el hardware de la cámara.
    """
    def __init__(self):
        self._start = None
        self._end = None
        self._numFrames = 0

    def start(self):
        self._start = datetime.datetime.now()
        self._end = None
        self._numFrames = 0
        return self

    def stop(self):
        self._end = datetime.datetime.now()

    def update(self):
        self._numFrames += 1

    def elapsed(self):
        end = self._end or datetime.datetime.now()
        if self._start is None:
            return 0.0
        return (end - self._start).total_seconds()

    def fps(self):
        el = self.elapsed()
        return self._numFrames / el if el > 0 else 0.0


# ──────────────────────────────────────────────
#  2. CLASE WEBCAM VIDEO STREAM (PyImageSearch + CFR Sync)
# ──────────────────────────────────────────────

class WebcamVideoStream:
    """
    Stream de cámara USB en hilo separado con medidor de FPS hardware
    y grabador síncrono con relleno de cuadros para tasa constante (CFR).
    """

    def __init__(self, src=0, name="WebcamVideoStream", resolution=(1280, 720), framerate=30):
        self.src = src
        self.nombre_cam = name
        self.resolution = resolution
        self.framerate = framerate
        self.fps_meter = FPS()

        # Selección de backend según SO
        if os.name == 'nt':
            self.stream = cv2.VideoCapture(src, cv2.CAP_DSHOW)
        else:
            self.stream = cv2.VideoCapture(src)

        # Configuración MJPG
        self.stream.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self.stream.set(cv2.CAP_PROP_FRAME_WIDTH, resolution[0])
        self.stream.set(cv2.CAP_PROP_FRAME_HEIGHT, resolution[1])
        self.stream.set(cv2.CAP_PROP_FPS, framerate)

        (self.grabbed, self.frame) = self.stream.read()
        self.stopped = False
        self._lock = threading.Lock()

        # Grabación asíncrona síncrona en tiempo
        self.grabando = False
        self.queue_recording = queue.Queue()
        self.writer = None
        self.writer_thread = None
        self.start_rec_time = 0.0
        self.written_frames = 0
        self.last_written_frame = None

    def start(self):
        self.fps_meter.start()
        t = threading.Thread(target=self.update, name=self.nombre_cam, daemon=True)
        t.start()
        return self

    def update(self):
        fallos = 0
        while True:
            if self.stopped:
                return

            (grabbed, frame) = self.stream.read()

            if not grabbed or frame is None:
                fallos += 1
                if fallos >= self.framerate * 2:
                    self._recover_stream()
                    fallos = 0
                time.sleep(0.01)
                continue

            fallos = 0
            self.fps_meter.update()  # Mide el hardware real

            with self._lock:
                self.grabbed = grabbed
                self.frame = frame

            if self.grabando:
                # Guardar el frame con timestamp exacto de adquisición
                self.queue_recording.put((time.time(), frame.copy()))

    def _recover_stream(self):
        self.stream.release()
        time.sleep(1.0)

        if os.name == 'nt':
            self.stream = cv2.VideoCapture(self.src, cv2.CAP_DSHOW)
        else:
            self.stream = cv2.VideoCapture(self.src)

        if self.stream.isOpened():
            self.stream.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            self.stream.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
            self.stream.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
            self.stream.set(cv2.CAP_PROP_FPS, self.framerate)

    def read(self):
        with self._lock:
            return self.grabbed, self.frame

    def start_recording(self, output_path: Path, codec: int):
        self.queue_recording = queue.Queue()
        self.writer = cv2.VideoWriter(
            str(output_path), codec, self.framerate, self.resolution
        )
        self.start_rec_time = time.time()
        self.written_frames = 0
        self.last_written_frame = None
        self.grabando = True
        self.writer_thread = threading.Thread(target=self._write_loop, daemon=True)
        self.writer_thread.start()

    def stop_recording(self):
        self.grabando = False
        if self.writer_thread:
            self.queue_recording.put(None)
            self.writer_thread.join(timeout=2.5)
            self.writer_thread = None
        if self.writer:
            self.writer.release()
            self.writer = None

    def _write_loop(self):
        """
        Bucle de escritura con Sincronización Temporal Constante (CFR).
        Garantiza que la duración y la cantidad de frames del video final
        coincidan exactamente con el reloj de tiempo real.
        """
        while True:
            item = self.queue_recording.get()
            if item is None:
                # Al detener la grabación, completar cualquier fracción de segundo restante
                if self.writer and self.last_written_frame is not None:
                    duration = time.time() - self.start_rec_time
                    target_total_frames = int(round(duration * self.framerate))
                    while self.written_frames < target_total_frames:
                        self.writer.write(self.last_written_frame)
                        self.written_frames += 1
                self.queue_recording.task_done()
                break

            frame_ts, frame = item
            self.last_written_frame = frame

            # Calcular cuántos cuadros corresponden según el tiempo real transcurrido
            elapsed = frame_ts - self.start_rec_time
            target_frames = max(1, int(round(elapsed * self.framerate)))

            # Rellenar cuadros faltantes si la cámara tuvo caídas temporales de FPS
            while self.written_frames < target_frames:
                if self.writer:
                    self.writer.write(self.last_written_frame)
                self.written_frames += 1

            self.queue_recording.task_done()

    def stop(self):
        self.stopped = True
        self.stop_recording()
        time.sleep(0.1)
        self.stream.release()


# ──────────────────────────────────────────────
#  3. CLASE UNIFICADA VIDEO STREAM (PyImageSearch Pattern)
# ──────────────────────────────────────────────

class VideoStream:
    """
    Abstracción unificada basada en imutils.video.VideoStream de PyImageSearch.
    """
    def __init__(self, src=0, usePiCamera=False, resolution=(1280, 720), framerate=30, name=""):
        self.name = name or f"cam_{src}"
        if usePiCamera:
            raise NotImplementedError("Modo PiCamera no disponible en este entorno.")
        else:
            self.stream = WebcamVideoStream(
                src=src, name=self.name, resolution=resolution, framerate=framerate
            )

    def start(self):
        return self.stream.start()

    def update(self):
        self.stream.update()

    def read(self):
        return self.stream.read()

    def stop(self):
        self.stream.stop()

    def start_recording(self, output_path: Path, codec: int):
        self.stream.start_recording(output_path, codec)

    def stop_recording(self):
        self.stream.stop_recording()


# ──────────────────────────────────────────────
#  4. GRABADOR MULTI-CÁMARA DE ALTO RENDIMIENTO
# ──────────────────────────────────────────────

class GrabadorSTS:
    NOMBRES_VISTA = ["lateral_der", "frontal", "lateral_izq"]

    def __init__(
        self,
        indices_cam: list = (1, 2, 3),
        resolucion: tuple = (1280, 720),
        fps: int = 30,
        directorio: str = "grabaciones",
        id_sujeto: int = 1,
    ):
        self.resolucion = resolucion
        self.fps_target = fps
        self.directorio = Path(directorio)
        self.id_sujeto = id_sujeto
        self.grabando = False

        print("\n[INFO] Inicializando arquitectura VideoStream con Sincronización Temporal (CFR)...")
        self.streams = []

        for i, src in enumerate(indices_cam):
            if i > 0:
                time.sleep(0.8)  # Arranque escalonado USB

            nombre = self.NOMBRES_VISTA[i] if i < len(self.NOMBRES_VISTA) else f"cam{i}"
            vs = VideoStream(
                src=src,
                usePiCamera=False,
                resolution=resolucion,
                framerate=fps,
                name=nombre
            )
            vs.start()
            self.streams.append(vs)
            print(f"  ✓ VideoStream [{src}] → {nombre} activo")

        time.sleep(1.0)
        print("[INFO] Todas las cámaras están listas.\n")

    def _ruta_sujeto(self) -> Path:
        ruta = self.directorio / f"sujeto_{self.id_sujeto:03d}"
        ruta.mkdir(parents=True, exist_ok=True)
        return ruta

    def _timestamp(self) -> str:
        return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    def _iniciar_grabacion(self):
        ts = self._timestamp()
        ruta = self._ruta_sujeto()
        codec = cv2.VideoWriter_fourcc(*"MJPG")

        print(f"\n[REC] Grabando sujeto {self.id_sujeto:03d} con sincronización temporal...")
        for i, vs in enumerate(self.streams):
            nombre_archivo = ruta / f"cam{i}_{vs.name}_{ts}.avi"
            vs.start_recording(nombre_archivo, codec)
            print(f"  -> [REC] VideoStream {vs.name} → {nombre_archivo.name}")

        self._guardar_metadata(ruta, ts)
        self.grabando = True

    def _detener_grabacion(self):
        print(f"\n[STOP] Deteniendo grabación. Vaciando y sincronizando colas de escritura...")
        for vs in self.streams:
            vs.stop_recording()
        self.grabando = False
        print(f"[STOP] Grabación completada para el sujeto {self.id_sujeto:03d}.")

    def _guardar_metadata(self, ruta: Path, ts: str):
        archivo = ruta / f"metadata_{self.id_sujeto:03d}.txt"
        with open(archivo, "w", encoding="utf-8") as f:
            f.write(f"Sujeto:       {self.id_sujeto:03d}\n")
            f.write(f"Timestamp:    {ts}\n")
            f.write(f"Resolución:   {self.resolucion[0]}x{self.resolucion[1]}\n")
            f.write(f"FPS Objetivo: {self.fps_target}\n")
            f.write(f"Cámaras:      {len(self.streams)}\n")
            for i, vs in enumerate(self.streams):
                fps_hw = vs.stream.fps_meter.fps()
                f.write(f"  cam{i}: src={vs.stream.src} vista={vs.name} fps_hardware_real={fps_hw:.2f}\n")
            f.write("\n--- Checklist protocolo grabación ---\n")
            f.write("[ ] Contraste pantalón ↔ calzado verificado\n")
            f.write("[ ] Fondo liso sin personas extra\n")
            f.write("[ ] Iluminación uniforme, sin contraluz\n")
            f.write("[ ] Cámara lateral a 90° y altura de cadera\n")
            f.write("[ ] Cuerpo completo en encuadre\n")

    def _dibujar_overlay(self, frame, nombre: str, fps_val: float):
        h, w = frame.shape[:2]
        color_borde = (0, 0, 220) if self.grabando else (0, 180, 0)
        cv2.rectangle(frame, (0, 0), (w - 1, h - 1), color_borde, 3)

        estado = "[REC]" if self.grabando else "[PREVIEW]"
        ts_str = datetime.datetime.now().strftime("%H:%M:%S")
        texto1 = f"{nombre.upper()} | {fps_val:.1f} FPS HW | {ts_str}"
        texto2 = f"Suj: {self.id_sujeto:03d} | {estado}"

        cv2.putText(frame, texto1, (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
        cv2.putText(frame, texto2, (10, h - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (0, 0, 220) if self.grabando else (0, 220, 0), 2)
        return frame

    def ejecutar(self):
        print("=" * 65)
        print("  GRABADOR STS — Sincronización Temporal Constante (CFR)")
        print("=" * 65)
        print("  ESPACIO → iniciar/detener grabación")
        print("  N       → siguiente sujeto")
        print("  Q / ESC → salir")
        print("=" * 60)

        ancho_preview = 640
        alto_preview = 360

        while True:
            frames_show = []

            for i, vs in enumerate(self.streams):
                ret, frame = vs.read()

                if not ret or frame is None:
                    panel = self._frame_negro(ancho_preview, alto_preview, f"SIN SEÑAL - {vs.name}")
                else:
                    panel = cv2.resize(frame, (ancho_preview, alto_preview))

                fps_actual = vs.stream.fps_meter.fps()
                panel = self._dibujar_overlay(panel, vs.name, fps_actual)
                frames_show.append(panel)

            mosaico = cv2.hconcat(frames_show)
            cv2.imshow("Grabador STS — [ESPACIO] rec [N] sujeto [Q] salir", mosaico)

            key = cv2.waitKey(1) & 0xFF
            if key == ord(" "):
                if not self.grabando:
                    self._iniciar_grabacion()
                else:
                    self._detener_grabacion()
            elif key in (ord("n"), ord("N")):
                if self.grabando:
                    self._detener_grabacion()
                self.id_sujeto += 1
                print(f"[INFO] Nuevo sujeto → {self.id_sujeto:03d}")
            elif key in (ord("q"), ord("Q"), 27):
                if self.grabando:
                    self._detener_grabacion()
                break

        self._cerrar()

    @staticmethod
    def _frame_negro(w: int, h: int, texto: str):
        frame = cv2.UMat(h, w, cv2.CV_8UC3).get()
        frame[:] = 0
        cv2.putText(frame, texto, (20, h // 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 200), 2)
        return frame

    def _cerrar(self):
        print("\n[INFO] Deteniendo VideoStreams...")
        for vs in self.streams:
            vs.stream.fps_meter.stop()
            vs.stop()
        cv2.destroyAllWindows()
        print("[INFO] Finalizado.")


def main():
    ap = argparse.ArgumentParser(description="Grabación STS con 3 cámaras (CFR Time-Sync)")
    ap.add_argument("--camaras", default="1,2,3",
                    help="Índices de cámara separados por coma (default: 1,2,3)")
    ap.add_argument("--resolucion", default="1280x720",
                    help="Resolución WxH (default: 1280x720)")
    ap.add_argument("--fps", type=int, default=30,
                    help="FPS objetivo (default: 30)")
    ap.add_argument("--directorio", default="grabaciones",
                    help="Carpeta de salida (default: grabaciones/)")
    ap.add_argument("--sujeto", type=int, default=1,
                    help="ID del primer sujeto (default: 1)")
    args = ap.parse_args()

    indices = [int(x.strip()) for x in args.camaras.split(",")]
    w, h = (int(v) for v in args.resolucion.lower().split("x"))

    grabador = GrabadorSTS(
        indices_cam=indices,
        resolucion=(w, h),
        fps=args.fps,
        directorio=args.directorio,
        id_sujeto=args.sujeto,
    )
    grabador.ejecutar()


if __name__ == "__main__":
    main()
