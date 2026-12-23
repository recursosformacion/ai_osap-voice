# Prototipo SVS Coral (MusicXML → Voz cantada natural en CPU)

## Objetivo
Construir un prototipo autocontenido en Python (en este directorio `D:\Proyectos\AI_OSAP\osap-voice`) capaz de leer un archivo MusicXML (`.musicxml` / `.mxl`) con letra coral (en catalán, español, latín o inglés) y sintetizar una pista de voz cantada **natural y comprensible** (`WAV` / `MP3`) que suene digna para ensayo coral.

## Restricciones técnicas obligatorias
1. **NO usar motores robóticos de formantes** (descartados eSpeak NG, Sinsy-NG, ecantorix, MBROLA).
2. **Debe correr en CPU sin GPU dedicada** (o con < 1 GB VRAM), priorizando modelos neuronales ligeros en ONNX Runtime — en concreto **DiffSinger (formato OpenUtau ONNX)** con vocoder **NSF-HiFiGAN en ONNX**, o una alternativa neuronal open-source equivalente que corra razonablemente rápido en CPU.
3. **Licencia compatible con uso en proyecto web** (MIT / Apache-2.0 / BSD / CC-BY). Documenta la licencia exacta del modelo y del banco de voz elegido.
4. **Idiomas prioritarios**: español, catalán y latín (si el banco de voz es español/italiano/multilingüe, añade un fonemizador limpio catalán/español/latín → fonemas del banco de voz, respetando sinalefas marcadas con `‿`).

## Entregables
1. `README.md` con arquitectura, licencia del banco de voz, tiempos de síntesis en CPU y comandos de uso.
2. `requirements.txt` (`music21`, `onnxruntime`, `numpy`, `soundfile`, etc.).
3. Script CLI `sing_mxl.py`:
   ```powershell
   python sing_mxl.py <entrada.musicxml> --part 1 --lang ca --out salida.wav
   ```
   - Extrae notas, duraciones, tempo (BPM), ligaduras y estrofa 1 de la parte indicada con `music21`.
   - Convierte sílabas + alturas MIDI + duraciones a la entrada de DiffSinger ONNX (duración/pitch/acústico + vocoder).
   - Alinea los silencios con precisión para poder mezclarlo con un acompañamiento de órgano/piano al mismo BPM sin descuadrar.
4. Script `setup_voicebank.py` para descargar un banco de voz libre DiffSinger ONNX (voz femenina/soprano o coro) y prueba real sobre:
   `D:\Proyectos\AI_OSAP\osap-omr\output\canco_full\canco_a_la_verge_casals_assembled.musicxml`
   (si hace falta, empieza por un test corto de 8 compases en catalán/español y luego prueba el MusicXML real).
5. Al terminar, informar de:
   - Qué banco de voz y vocoder se han usado (y su licencia).
   - Tiempo real en CPU para 15 segundos de música.
   - Ruta del `.wav` generado para poder escucharlo.
