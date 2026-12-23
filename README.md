# AI OSAP Voice — síntesis coral

Prototipo para convertir una partitura MusicXML/MXL con letra en una o varias pistas de voz cantada, sincronizadas con el compás y el acompañamiento.

## Estado real

- [x] Lectura de partes, notas, silencios y letra desde MusicXML.
- [x] Selección de parte de la partitura y del idioma/texto alternativo.
- [x] Compás leído automáticamente de la partitura.
- [x] Tempo extraído cuando existe; posibilidad de fijar un tempo de ensayo.
- [x] Línea temporal en pulsos y segundos, con tiempos relativos al fragmento y posición original.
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

La partitura puede contener textos alternativos en varios idiomas. En esta canción el usuario elige **catalán o inglés**; cada idioma se asocia al número de letra correspondiente en `score_profiles.json`. La aplicación no debe pedir al usuario que conozca los números internos de letra de MusicXML. Si otro archivo no tiene un perfil lingüístico, se configurará su correspondencia una sola vez o se indicará el número de letra explícitamente.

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
python extract_score.py "12 canço de la verge.musicxml" --part 1 --language ca --bpm 90 --out build/voz1-ca.json
```

Extraer la segunda voz y solo ocho compases desde el primero:

```powershell
python extract_score.py "12 canço de la verge.musicxml" --part 2 --language en --bpm 90 --from-measure 1 --measures 8 --out build/voz2-en.json
```

También acepta un nombre exacto de parte con `--part "Voz 1"`. El alias `--voice` también se admite por compatibilidad. `--verse` sigue disponible como alias técnico de `--lyric-number`, pero la interfaz debe presentar idiomas (Català / English), no números.

Si la partitura no contiene indicación de tempo, hay que indicar `--bpm`. Si contiene varios tempos distintos, se puede indicar `--bpm` para fijar un tempo constante de ensayo. Sin esa sustitución, el extractor avisa y no simplifica silenciosamente los cambios. Por ahora también rechaza cambios de compás, porque el motor debe recibir una métrica inequívoca.

Cuando se extrae un fragmento, sus eventos empiezan en el pulso cero del fragmento (`start_beats` / `start_seconds`) y conservan además su posición original en la obra (`score_start_beats` / `score_start_seconds`). El bloque `clip` identifica los compases y el desplazamiento de origen. Así podremos renderizar el fragmento desde cero y, a la vez, colocarlo en su posición correcta al mezclarlo con el acompañamiento. Las peticiones que excedan el último compás o atraviesen numeraciones ausentes se rechazan en vez de devolver un fragmento incompleto.

## Pruebas de regresión

Con las dependencias instaladas, ejecutar:

```powershell
python -m unittest discover -s tests -v
```

Las pruebas cubren el origen temporal de un fragmento, la duración del último compás, los rangos de compases inexistentes, el rechazo de tempos no válidos y la ausencia del texto solicitado. También incluyen una prueba de integración con la partitura real: comprueba las cuatro partes, las dos voces, ambos idiomas y los ocho primeros compases. La ejecución efectiva de estas pruebas aún debe confirmarse en un entorno con las dependencias instaladas.

## Partitura de prueba incluida

`12 canço de la verge.musicxml` contiene cuatro partes: Voz 1, Voz 2 y dos pentagramas de teclado. Las voces contienen dos variantes de texto: catalán (número de letra 1) e inglés (número de letra 2). El compás detectado en el XML es 2/4. No hay una indicación de tempo explícita.

## Arquitectura prevista

1. **MusicXML/MXL → eventos musicales**: parte vocal, altura MIDI, pulsos, duración, silencios, ligaduras y compás; seleccionar el texto/idioma sin alterar la música.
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
