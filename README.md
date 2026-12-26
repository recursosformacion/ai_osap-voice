# AI OSAP Voice — síntesis coral

Prototipo para convertir una partitura MusicXML/MXL con letra en pistas de voz cantada sincronizadas. El objetivo es procesar las partes SATB juntas, conservar una pista independiente por parte y producir una mezcla de ensayo. La primera lengua a validar es el catalán; el objetivo lingüístico completo incluye también castellano, inglés, francés, alemán e italiano.

## Estado real

- [x] Lectura de MusicXML y MXL, selección de parte y variante de letra.
- [x] Extracción de notas, silencios, alturas, duraciones, compás y tempo de ensayo.
- [x] Conservación de límites silábicos, límites de palabra, elisiones y melismas.
- [x] Preparación y trazabilidad de palabras/sílabas para la síntesis.
- [x] Exportación experimental a OpenUtau-Chiaki / DiffSinger.
- [x] Render WAV de prueba en CPU mediante GitHub Actions.
- [x] Fonemización de prueba para catalán e inglés con los fonemizadores disponibles en CHiAKi.
- [ ] Síntesis SATB simultánea, con pistas separadas y mezcla sincronizada.
- [ ] Banco autorizado y calidad de canto validada para catalán.
- [ ] Validación lingüística y auditiva de castellano, inglés, francés, alemán e italiano.
- [ ] G2P fiable y validado para todos los idiomas y contextos.
- [ ] Tratamiento fonético validado de las elisiones en una única nota.
- [ ] Evaluación auditiva sistemática de inteligibilidad, prosodia y naturalidad.
- [ ] Mezcla final de varias voces con acompañamiento.
- [ ] Evaluación de otros timbres/modelos y licencias para distribución.

**Estado:** el extractor acepta MusicXML/MXL y el puente exporta partituras experimentales para OpenUtau. Hay renders técnicos en CPU, pero no hay todavía un sintetizador coral aprobado para producción ni una función SATB completa. El único archivo musical incluido tiene dos partes vocales y dos de teclado; no constituye una prueba SATB. Las elisiones siguen bloqueadas por defecto; la opción de fusión es experimental y no se debe confundir con pronunciación validada.

**Resultado de la evaluación auditiva de CHiAKi (26-12-2026):** el usuario informa de que en las pruebas no se aprecia vocalización y el timbre resulta desagradable. CHiAKi queda descartado como voz de referencia/producción. Los renders anteriores solo acreditan funcionamiento técnico de exportación, fonemización y generación de WAV; no acreditan calidad musical.

**Política de producto e infraestructura:** Voice será gratuito y se ejecutará exclusivamente en CPU. No utilizará la máquina GPU contratada para la opción de pago ni dependerá de servicios externos de síntesis de pago. La selección de voz requiere revisar por separado las licencias del motor, los pesos, el vocoder, los datos y el banco de voz. La evaluación actual está documentada en [docs/SELECCION_MOTOR_CPU_2026-12-26.md](docs/SELECCION_MOTOR_CPU_2026-12-26.md).\n\n**Prueba técnica Kuroki nJokis (26-12-2026):** descarga e integridad del banco verificadas; complementos nJokis cargados; fonemización española de vocales y sílabas sin errores; render de 14,50 s completado en CPU a 44,1 kHz. La escucha humana del timbre sigue pendiente. El modelo no declara catalán y el vocoder utilizado tiene licencia CC BY-NC-SA 4.0; por tanto, no es una selección de producción ni autorización de despliegue. Véase el informe de evaluación enlazado arriba.

La compatibilidad de una lengua se habilitará solo cuando su pronunciación y su resultado cantado se hayan evaluado; no basta con que un fonemizador acepte el texto. El orden de trabajo y las condiciones de aceptación están en [PROMPT.md](PROMPT.md).

## Decisiones de producto

El usuario podrá elegir:
1. Lengua y variante/estrofa disponibles y validadas para la partitura.
2. **Banco de voz / timbre de cantante** para las partes vocales, por ejemplo soprano, alto, tenor o bajo. Esta selección pertenece al sintetizador y aún no está conectada.
3. **Tempo de ensayo (BPM)**, si quiere modificar el tempo indicado por la partitura.

La primera meta de síntesis es procesar simultáneamente las partes vocales SATB solicitadas, conservar cada una como pista y mezclarlas sin perder la alineación con la partitura. Elegir una **parte de la partitura** (por ejemplo, para una prueba aislada) no es lo mismo que elegir el banco de voz que la interpretará.

El usuario **no selecciona el compás**. Se lee de MusicXML y se conserva automáticamente. Así evitamos que un dato musical de la propia partitura pueda introducirse mal o desincronizar el resultado.

La partitura puede contener varios textos alternativos. En la canción de ejemplo hay cuatro variantes: catalán (números MusicXML 1 y 3) e inglés (2 y 4). La interfaz debe ofrecer idioma y variante/estrofa, no obligar al usuario a conocer los números internos de MusicXML. El perfil registra los números disponibles; si no se selecciona una variante, el idioma utiliza la primera como predeterminada. El soporte actual del ejemplo no implica que el motor ya esté validado para cantar esos idiomas.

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
python extract_score.py "12 canço de la verge.musicxml" --part 2 --language en --bpm 90 --from-measure 11 --measures 8 --out build/voz2-en.json
```

Para extraer la segunda variante catalana, por ejemplo, se indica el idioma y el número de letra:

```powershell
python extract_score.py "12 canço de la verge.musicxml" --part 1 --language ca --lyric-number 3 --bpm 90 --out build/voz1-ca-estrofa2.json
```

La segunda variante inglesa corresponde al número 4. También acepta un nombre exacto de parte con `--part "Voz 1"`. El alias `--voice` se admite por compatibilidad. `--verse` sigue disponible como alias técnico de `--lyric-number`; la interfaz debe presentar idioma y estrofa, no números internos.

Si la partitura no contiene indicación de tempo, hay que indicar `--bpm`. Si contiene varios tempos distintos, se puede indicar `--bpm` para fijar un tempo constante de ensayo. Sin esa sustitución, el extractor avisa y no simplifica silenciosamente los cambios. Por ahora también rechaza cambios de compás, porque el motor debe recibir una métrica inequívoca.

Cuando se extrae un fragmento, sus eventos empiezan en el pulso cero del fragmento (`start_beats` / `start_seconds`) y conservan además su posición original en la obra (`score_start_beats` / `score_start_seconds`). El bloque `clip` identifica los compases y el desplazamiento de origen. Así podremos renderizar el fragmento desde cero y, a la vez, colocarlo en su posición correcta al mezclarlo con el acompañamiento. Las peticiones que excedan el último compás o atraviesen numeraciones ausentes se rechazan en vez de devolver un fragmento incompleto.

## Pruebas de regresión

Con las dependencias instaladas, ejecutar:

```powershell
python -m unittest discover -s tests -v
```

Las pruebas cubren el extractor, la integración con la partitura real y el nuevo módulo de letra: agrupación de sílabas, sinalefa, ligaduras, melismas, excepciones IPA y validación de idioma. GitHub Actions ejecuta estas pruebas en Python 3.11 con las dependencias del proyecto; la comprobación de cada cambio queda registrada en el flujo de CI.

## Partitura de prueba incluida

`12 canço de la verge.musicxml` contiene cuatro partes: Voz 1, Voz 2 y dos pentagramas de teclado. Cada voz contiene cuatro números de letra: catalán (1 y 3) e inglés (2 y 4). La letra de Voz 1 empieza desde el comienzo de la obra; la de Voz 2 entra en el compás 11. Por eso, para probar ocho compases de Voz 2 hay que seleccionar los compases 11–18, no 1–8. El compás detectado en el XML es 2/4. No hay una indicación de tempo explícita.

## Preparación de letra y sílabas

El módulo `prepare_lyrics.py` transforma el JSON del extractor en palabras y sílabas asociadas a sus eventos musicales:

```powershell
python prepare_lyrics.py build/voz1-ca.json --out build/voz1-ca-lyrics.json
```

Respeta los marcadores MusicXML `begin`, `middle`, `end` y `single`; conserva la sinalefa `‿` como componentes separados sin decidir por su cuenta cómo debe pronunciarse; y agrupa las notas sin texto como prolongaciones de la sílaba anterior. Distingue las continuaciones por ligadura de las prolongaciones melismáticas y conserva todos los segmentos de altura y duración para el futuro motor. Además, registra el origen de cada límite de palabra: `musicxml_syllabic` cuando la partitura declara una secuencia `begin/middle/end`, y `musicxml_single_unverified` cuando una letra aparece como `single`. Este último caso **no demuestra que sea una palabra completa**: puede ser una sílaba aislada o un fragmento. El corpus conserva ese dato y mantiene la revisión léxica humana obligatoria para todos los registros.

Las pronunciaciones manuales excepcionales se pueden registrar en `pronunciation_overrides.json`, por idioma y texto, en IPA:

```json
{
  "ca": {
    "llum": {"phonemes": "ʎum"}
  },
  "en": {}
}
```

La ausencia de una entrada no genera una transcripción fonética inventada: queda marcada como pendiente. **Este módulo todavía no hace G2P automático ni genera audio.** La selección del conversor grafema-fonema se hará por separado, evaluando calidad lingüística y licencia. No se utilizará eSpeak como sintetizador de voz; cualquier herramienta fonética se valorará exclusivamente como componente de transcripción, no como motor de canto.

### Integración de elisiones y auditoría OMR

El extractor conserva ahora los hijos originales de cada `<lyric>` del MusicXML, en su orden:
`<syllabic>`, `<text>`, `<elision>` y `<extend>`. Los fragmentos se exponen en
`events[].lyric_fragments`, con su propio valor `syllabic` y el separador anterior.
La forma legible `events[].text` utiliza `‿` exclusivamente cuando el XML contiene
`<elision>`; un espacio normal dentro de un texto no se convierte en sinalefa.

La lectura complementaria del XML original también funciona con MXL: se localiza el
documento indicado por `META-INF/container.xml`, sin asumir que el primer XML del ZIP
sea la partitura. Los fragmentos se asocian a los eventos musicales por parte, compás,
posición, duración y altura. La estructura musical y los tiempos siguen procediendo de
music21. Una elisión se conserva como varios componentes de una única nota/evento, no
como ataques musicales nuevos.

El informe de confianza del OMR es externo al MusicXML. Se puede entregar al extractor
con `--lyrics-audit`, usando el JSON descargado de `audit_report.json` o el objeto de
respuesta que contiene `summary.lyrics_audit`:

```powershell
python extract_score.py "partitura.musicxml" --part 1 --language ca --bpm 90 --lyrics-audit build/audit_report.json --out build/voz1-ca.json
python prepare_lyrics.py build/voz1-ca.json --out build/voz1-ca-lyrics.json
```

La auditoría se conserva en el resultado y se asocia a los eventos de la parte, compás y
verso correspondientes. En la preparación de letra, una incidencia de incertidumbre
alta o `fallback_non_synalepha_merge` marca como `doubtful` las sílabas del compás
afectado; otras incidencias quedan como `review`. La ausencia de auditoría se indica
como `unavailable`, nunca como una confirmación de que la letra sea correcta. Un
contador global de incertidumbre alta genera una advertencia, pero no contamina todos
los compases: la marca local requiere el detalle de la medida.

El informe no altera el texto ni autoriza a corregirlo automáticamente. MusicXML,
auditoría OMR y preparación fonética siguen siendo capas independientes. La elisión
musical se conserva como componentes de una sola sílaba cantada. Cada componente
mantiene su propio `syllabic`: si la elisión enlaza el final de una palabra con el comienzo
de otra, el corpus mantiene las dos unidades léxicas separadas aunque compartan el mismo
evento/ataque musical. Las notas melismáticas heredan además las incidencias del compás
donde continúa la sílaba. La revisión de la pronunciación y de su reparto fonético sigue
pendiente.

## Arquitectura prevista

1. **MusicXML/MXL → eventos musicales**: parte vocal, altura MIDI, pulsos, duración, silencios, ligaduras y compás; seleccionar el texto/idioma sin alterar la música.
2. **Texto → sílabas y fonemas**: sílabas y melismas preparados desde MusicXML; G2P por idioma pendiente, con IPA revisable y excepciones manuales.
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

Seleccionar y probar un conversor grafema-fonema (G2P) que cubra catalán e inglés con salidas IPA y límites silábicos útiles para canto. Debe ser solo un componente lingüístico, nunca un sintetizador. Después se evaluará su ampliación a español, latín, francés, italiano y alemán. En paralelo, ejecutar las pruebas automáticas y validar los resultados con las ocho primeras medidas de la partitura real.

### Evaluación inicial de G2P

No se ha fijado todavía una dependencia de producción. La primera revisión encuentra estas opciones:

- **Epitran**: biblioteca MIT que incluye `cat-Latn`, pero sus propios mantenedores clasifican el catalán entre las ortografías ambiguas con soporte limitado. Es candidato para pruebas y correcciones mediante diccionario, no una solución aceptada sin validación.
- **piper-plus-g2p**: biblioteca MIT, con inglés mediante diccionario CMU y conversión a IPA. No incluye catalán y el paquete Python se encuentra en fase alpha; se debe comprobar su comportamiento con el texto cantado y las palabras fuera de diccionario.
- **ipa-dict**: diccionarios IPA útiles para inglés británico y estadounidense, con licencia principal MIT, pero no incluye catalán y algunos conjuntos de datos conservan licencias de terceros distintas.
- **catalan2ipa**: contempla catalán central, valenciano y balear, pero es una biblioteca JavaScript de palabra aislada, con licencia LGPL y procedencia Wiktionary CC BY-SA. No se incorporará sin revisar su encaje y atribuciones.

Por tanto, el criterio no será elegir el paquete con más idiomas. Hay que medir la pronunciación de las palabras reales de la partitura, fijar la variedad dialectal del catalán y el acento del inglés, comprobar la asignación de fonemas a las sílabas musicales y revisar cada licencia de código y datos. Un G2P que transcriba bien prosa puede seguir siendo inadecuado para canto.

## Corpus de evaluación G2P

El paso siguiente es preparar ejemplos reales para comparar motores G2P sin aceptar pronunciaciones automáticamente. Primero se generan los JSON de letra para cada combinación de parte/idioma y después se reúnen en un corpus revisable:

```powershell
python extract_score.py "12 canço de la verge.musicxml" --part 1 --language ca --bpm 90 --from-measure 1 --measures 8 --out build/voz1-ca.json
python prepare_lyrics.py build/voz1-ca.json --out build/voz1-ca-lyrics.json
python corpus_g2p.py build/voz1-ca-lyrics.json --out build/g2p-review.json
```

Se repite la extracción para Voz 1/Voz 2 y catalán/inglés (Voz 2 empieza en el compás 11). El corpus conserva cada aparición de una palabra, su parte, compás, eventos y división silábica, incluida la sinalefa. No deduplica contextos musicales: una misma palabra puede requerir una decisión distinta según el texto, el acento o la frase. Los campos IPA del candidato, proveedor, revisión humana y alineación fonema-sílaba empiezan vacíos o pendientes. No se inventan transcripciones ni se presupone que una salida de palabra completa pueda repartirse automáticamente entre las sílabas musicales.

### Generación automática del corpus de ejemplo

Para la partitura incluida, se pueden generar las ocho combinaciones (dos voces × cuatro números de letra) con:

```powershell
python generate_g2p_corpus.py
```

El generador recorre la partitura completa, no solo un fragmento de ocho compases. Procesa los números MusicXML 1 y 3 como textos catalanes, y 2 y 4 como textos ingleses, para ambas voces. Conserva el número de letra en cada registro para que el contexto léxico y las agrupaciones de revisión nunca mezclen estrofas o versiones. Esta correspondencia está definida expresamente para la partitura de ejemplo; no se deduce automáticamente para otras obras.

El resultado se escribe en `build/g2p/`: ocho extracciones, ocho preparaciones de letra, `g2p-review.json` y `lexical-review-queue.json`. La cola aporta contexto anterior y posterior solo dentro de la misma voz, idioma y número de letra. En las elisiones, cada unidad léxica conserva únicamente su componente textual (por ejemplo, `tre` en una palabra y `al` en la siguiente), aunque ambas compartan una única sílaba y nota musical. Así, la evaluación G2P no pronuncia dos veces la sílaba completa ni atribuye a una palabra el fragmento léxico de la otra. Se conserva además el texto completo de la sílaba musical para reconstruir su alineación. No propone palabras ni corrige la letra: todos los límites y grafías siguen pendientes de revisión contra la edición fuente. Se puede cambiar el directorio con `--out`. No se genera audio ni se aprueba automáticamente ningún resultado G2P.

## Primera evaluación G2P: catalán con Epitran

Prueba experimental, no dependencia de producción. Tras generar el corpus:

```powershell
python -m pip install epitran
python generate_g2p_corpus.py
python evaluate_g2p_ca.py build/g2p/g2p-review.json --out build/g2p/epitran-ca.json
```

El informe independiente contiene las ocurrencias catalanas, el IPA candidato, el proveedor y versión, y los errores si los hubiera. No modifica el corpus ni aprueba pronunciaciones. La transcripción de una palabra aislada no resuelve el contexto, el dialecto ni la alineación con las sílabas musicales. La revisión sigue pendiente.

GitHub Actions ejecuta esta prueba con la partitura real y publica el informe como artefacto `epitran-catalan-review`. La prueba verifica que hay candidatos, no su calidad lingüística. La versión instalada en CI se registra en el informe; aún no se fija como dependencia de producción.


### Cola de revisión léxica contextual

Para facilitar la revisión sin inventar uniones de sílabas, se puede generar una cola neutral con el texto de cada registro, su localización musical y los registros anterior y posterior de la misma parte/idioma:

```powershell
python lexical_review_report.py build/g2p/g2p-review.json --out build/g2p/lexical-review-queue.json
```

La cola marca los límites `single` no confirmados, los grupos MusicXML interrumpidos y las sílabas con componentes de elisión. No propone palabras, no une registros y no separa automáticamente una elisión: deja `reviewed_lexical_text` vacío hasta que se contraste con la edición fuente. Así se puede revisar la letra con contexto antes de crear `lexical-groups.json` y evaluar palabras completas.

### Evaluación sobre palabras revisadas

La evaluación anterior de Epitran sobre los registros originales sigue disponible, pero cada registro se considera un token de partitura y exige revisión léxica. Para no transcribir sílabas sueltas como si fueran palabras, se puede proporcionar un archivo JSON con agrupaciones explícitas. Cada grupo indica la palabra confirmada y los IDs consecutivos de los registros que la forman:

```json
[
  {
    "text": "Verge",
    "record_ids": ["g2p-00001", "g2p-00002"]
  }
]
```

Primero se construyen y revisan las agrupaciones con `review_lexical_units.py`; después se evalúan las palabras completas:

```powershell
python review_lexical_units.py build/g2p/g2p-review.json build/g2p/lexical-groups.json --out build/g2p/lexical-units.json
python evaluate_g2p_ca.py build/g2p/g2p-review.json --groups build/g2p/lexical-groups.json --out build/g2p/epitran-ca-lexical.json
```

La evaluación nueva conserva los registros de sílabas, sus referencias musicales y las pronunciaciones manuales disponibles. La salida de Epitran sigue siendo solo una candidata: tanto la revisión lingüística como la alineación IPA-sílaba permanecen pendientes. No se agrupan automáticamente tokens ni se aprueba ninguna pronunciación.


## Primera prueba de canto con OpenUtau-Chiaki / DiffSinger

Se incorpora un puente experimental desde MusicXML hasta un sintetizador neuronal de canto real. Se utiliza el CLI de OpenUtau-Chiaki, que incluye CHiAKi, sus fonemizadores y el render DiffSinger para CPU.

La voz CHiAKi tiene inglés entre sus idiomas entrenados; catalán se construye a partir de fonemas existentes y presenta un acento más marcado. Por tanto, que la fonemización catalana termine sin errores no acredita una pronunciación catalana natural. La voz exige atribución al publicar (por ejemplo, \`Vocal: CHiAKi (DiffSinger)\`). Su licencia permite obras comerciales y contempla integración en aplicaciones; si el producto que la incorpora es de pago, hay que contactar con la autora. El vocoder incluido tiene licencia Apache-2.0. Verifica siempre los términos vigentes antes de distribuir un producto.

### Corrección importante: enviar palabras completas al fonemizador

La primera prueba colocaba cada sílaba MusicXML como si fuera una palabra independiente. Por ejemplo, una palabra inglesa dividida entre varias notas llegaba al fonemizador como dos entradas separadas. Aunque los fonemas fueran técnicamente válidos, se perdía el contexto léxico y la unión natural de la palabra.

El exportador identifica grupos \`begin/middle/end\` confirmados, pero no trata un token \`single\` como una palabra completa por defecto. Para conservar una nota por sílaba y, a la vez, dar contexto léxico al fonemizador, \`apply_phoneme_hints.py\` obtiene primero los fonemas de la palabra completa y los redistribuye entre las notas silábicas mediante núcleos vocálicos y una heurística de ataque. Si el número de núcleos no coincide con las sílabas de la partitura, no fuerza la división y deja el token original. Las palabras incompletas y las elisiones ambiguas tampoco se reconstruyen automáticamente. Los resultados de la redistribución son diagnósticos y requieren revisión auditiva.

### Comparación de inteligibilidad

El flujo de GitHub Actions prepara Voz 1 con fragmentos sin elisiones y grupos MusicXML explícitos: catalán en los compases 27–28 (Recer) e inglés en los compases 19–21 (Leading). Compara la entrada silábica normal a 90 BPM con la entrada silábica enriquecida con fonemas de palabra a 90 y 70 BPM. Las alturas, el ritmo escrito y los parámetros de inferencia se mantienen; solo cambia la información fonética y el tempo de la comparación lenta.

Se publican como artefacto los WAV, los proyectos \`.ustx\`, los mapas de fonemas y los informes. La comprobación automática detecta errores de fonemización y valida los WAV; no puede medir por sí sola si una persona entiende la letra. La valoración auditiva sigue siendo necesaria, especialmente para catalán.

El modo \`--syllable-level\` sigue disponible como referencia. El modo enriquecido mantiene la sílaba escrita en cada nota y añade una pista fonética explícita para el fonemizador.

El exportador conserva métrica, tempo, alturas, duraciones, silencios, continuaciones melismáticas y ligaduras. No inventa palabras para grupos incompletos ni fuerza una pronunciación dudosa en las elisiones. La prioridad de esta fase es conseguir una voz inteligible antes de ampliar a Voz 2, frases largas, elisiones y mezcla con acompañamiento.
