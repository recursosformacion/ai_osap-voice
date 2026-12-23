# AI OSAP Voice — síntesis coral

Prototipo para convertir una partitura MusicXML/MXL con letra en una o varias pistas de voz cantada, sincronizadas con el compás y el acompañamiento.

## Estado real

- [x] Lectura de partes, notas, silencios y letra desde MusicXML.
- [x] Selección de parte de la partitura y estrofa.
- [x] Compás leído automáticamente de la partitura.
- [x] Tempo extraído cuando existe; posibilidad de fijar un tempo de ensayo.
- [x] Línea temporal en pulsos y segundos.
- [ ] Fonemización fiable de catalán, español y latín.
- [ ] Motor neuronal de canto y vocoder con licencia apta para redistribución/uso web.
- [ ] Render WAV, mezcla con acompañamiento y prueba de rendimiento CPU.

**Todavía no genera audio.** El extractor de partitura es la primera etapa; no se debe confundir con un sintetizador terminado.

## Decisiones de producto

El usuario podrá elegir:
1. **Banco de voz / timbre de cantante** (por ejemplo, soprano, tenor, bajo o una voz instalada). Esta elección pertenece al sintetizador y aún no está conectada.
2. **Tempo de ensayo (BPM)**, si quiere modificar el tempo indicado por la partitura.

Además, cuando una partitura tenga varias líneas vocales, la aplicación permitirá elegir qué **parte de la partitura** se procesa (por ejemplo, Voz 1 o Voz 2). Esto no es lo mismo que elegir el banco de voz que cantará esa parte.

El usuario **no selecciona el compás**. Se lee de MusicXML y se conserva automáticamente. Así evitamos que un dato musical de la propia partitura pueda introducirse mal o desincronizar el resultado.

La partitura puede contener más de una estrofa. La selección de estrofa es un dato de letra, no un ajuste de compás.

## Requisitos

Python 3.11 o superior recomendado. Instalar:

```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Uso del extractor

Listar las partes:

```powershell
python extract_score.py "12 canço de la verge.musicxml" --list-parts
```

Extraer la primera voz, primera estrofa, a 90 BPM:

```powershell
python extract_score.py "12 canço de la verge.musicxml" --part 1 --verse 1 --bpm 90 --out build/voz1.json
```

Extraer la segunda voz y solo ocho compases desde el primero:

```powershell
python extract_score.py "12 canço de la verge.musicxml" --part 2 --verse 1 --bpm 90 --from-measure 1 --measures 8 --out build/voz2.json
```

También acepta un nombre exacto de parte con `--part "Voz 1"`. El alias `--voice` también se admite por compatibilidad para seleccionar una parte de la partitura.

Si la partitura no contiene indicación de tempo, hay que indicar `--bpm`. Si contiene varios tempos distintos, esta primera versión exige un BPM constante de ensayo. El compás se obtiene de la partitura en ambos casos.

## Partitura de prueba incluida

`12 canço de la verge.musicxml` contiene cuatro partes: Voz 1, Voz 2 y dos pentagramas de teclado. Las voces contienen dos números de letra (dos estrofas/textos). El compás detectado en el XML es 2/4. No hay una indicación de tempo explícita.

## Arquitectura prevista

1. **MusicXML/MXL → eventos musicales**: voz, altura MIDI, pulsos, duración, silencios, ligaduras, compás, estrofa.
2. **Texto → fonemas**: catalán, español y latín; respetar guiones silábicos y la sinalefa marcada con `‿`. La conversión debe poder revisarse antes de cantar.
3. **Motor SVS neuronal**: modelo acústico de canto compatible con ONNX Runtime CPU.
4. **Vocoder**: convertir la representación acústica en audio.
5. **Postproceso**: alinear silencios, normalizar y exportar WAV; mezclar cada voz con el acompañamiento sin alterar la posición temporal.

La interfaz del motor debe desacoplarse del lector MusicXML. Así podremos cambiar de modelo o banco de voz sin reescribir la extracción musical.

## Licencias: condición obligatoria

No se incluirá ni descargará automáticamente ningún modelo si no están verificadas las licencias del código, los pesos del modelo acústico, el vocoder y el banco de voz por separado.

**Restricción detectada:** los pesos preentrenados publicados por OpenVPI Vocoders (NSF-HiFiGAN y PC-NSF-HiFiGAN) llevan CC BY-NC-SA 4.0. La propia página de licencia permite integrarlos en aplicaciones si se informa al usuario antes de la compra/suscripción, se enlaza la descarga y se atribuye el modelo; también indica que producir obras comerciales con el vocoder no queda restringido. Aun así, los pesos siguen siendo un componente NC y no cumplen el criterio inicial de usar únicamente activos permisivos MIT/Apache/BSD/CC-BY. Por prudencia no los fijamos como dependencia definitiva. Hay que verificar también por separado la licencia de cada modelo acústico y banco de voz.

No se afirmará que un modelo es libre para uso web por el mero hecho de que su código sea open source. La licencia de los pesos y la autorización del banco de voz deben constar expresamente.

## Fuentes técnicas

- [OpenUtau — soporte DiffSinger](https://github.com/openutau/OpenUtau/wiki/DiffSinger-support): confirma el flujo DiffSinger y render CPU.
- [OpenVPI Vocoders — releases](https://github.com/openvpi/vocoders/releases): especificaciones de vocoders y licencia declarada de los modelos preentrenados.
- [OpenUtau — desarrollo de voicebanks](https://openutau.com/Voicebank-development/): estructura y requisitos de los bancos de voz.

## Próximo hito

Antes de conectar un modelo, cerrar una combinación **modelo acústico + vocoder + voz** cuya licencia permita el uso previsto. En paralelo, validar la extracción de las ocho primeras medidas y el texto de cada estrofa. No se inventarán tiempos de CPU ni se dará por generado un WAV hasta ejecutar una síntesis real.
