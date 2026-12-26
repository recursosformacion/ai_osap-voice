# Estado de trabajo — síntesis coral, MusicXML/MXL y pronunciación

Fecha de corte: 24-12-2026.
Este documento es el punto de reanudación tras la pausa de dos días. Mantenerlo como referencia antes de retomar cambios.

## Repositorios y límites

- Síntesis vocal: `recursosformacion/ai_osap-voice`, rama `main`.
- OMR: `recursosformacion/AI_osap_omr`, rama `main`. Solo lectura desde este trabajo: otra IA lo está modificando.
- No modificar el OMR, no crear ramas, no hacer merges ni despliegues.
- La voz se prueba en CPU con OpenUtau-Chiaki / DiffSinger.
- No usar eSpeak como sintetizador de canto. Cualquier G2P requiere evaluación lingüística y revisión separada de licencias de código, datos, pesos y voicebank.

## Estado de ai_osap-voice

Último commit funcional en `main` al cierre de esta revisión:
`39de8a5b657b952cc7b2f4ff5603889a6257c388` — `Test word boundary note mapping safety`.
El checkpoint inicial se guardó en `a60d6c9318554dc2cf69662f7b0b5826f027a31f`; después se incorporaron los cambios de límites de palabra y protección del exportador.

CI asociado:
- Extractor tests: run `51580180107`, concluido correctamente; 64 pruebas.
- DiffSinger intelligibility comparison: run `51580180119`, concluido correctamente.
- Artefacto de audio: `diffsinger-chiaki-phoneme-alignment-test`, artifact `17766095569`.

Implementación ya presente:
- `musicxml_lyrics.py` lee MusicXML y MXL. Para MXL sigue `META-INF/container.xml` y abre el rootfile indicado; no presupone que el primer XML del ZIP sea la partitura.
- Conserva los hijos originales de cada `<lyric>`: `<syllabic>`, `<text>`, `<elision>` y `<extend>`, así como sus atributos y orden.
- Cada fragmento textual queda en `lyric_fragments`, con su propio `syllabic` y `separator_before`.
- `prepare_lyrics.py` separa las unidades léxicas de los componentes musicales de una elisión. Una sola nota/evento puede contener varios componentes léxicos elididos; no crea ataques o notas ficticias.
- Los grupos completos `begin/middle/end` se usan para dar contexto de palabra al fonemizador. Un `single` aislado no se considera palabra confirmada.
- `apply_phoneme_hints.py` fonemiza la palabra completa y distribuye fonemas entre las notas/sílabas originales usando núcleos vocálicos y una heurística de ataque. Si el número de núcleos no coincide, omite la redistribución.
- Se conserva una nota por sílaba escrita; las notas de prolongación melismática usan `+`. Las ligaduras de duración no generan nuevos ataques.
- Las redistribuciones son experimentales y requieren revisión auditiva; la validación automática solo verifica la asignación fonética esperada y que el render WAV sea válido.

Prueba existente:
- Catalán, Voz 1, letra 1, compases 27–28: palabra «Recer». El WAV original y el enriquecido resultaron idénticos; no hay mejora demostrada en catalán.
- Inglés, Voz 1, letra 2, compases 19–21: palabra «Leading». El WAV enriquecido cambia respecto al original, pero aún no hay valoración humana que confirme mayor inteligibilidad.
- Los WAV y proyectos están en el artefacto de Actions indicado arriba. No afirmar que la voz ya pronuncia claramente ni que el catalán esté resuelto.

## Novedades OMR revisadas el 24-12-2026 (solo lectura)

Últimos commits visibles en `AI_osap_omr/main`:
- `fddb2e4`: fallback OCR con ampliación 2.5x para recuperar sílabas cortas omitidas (ejemplo documentado: c.6), y ajuste de reguladores.
- `6107d82`: evita que la expresión regular SVG de elisión atraviese el límite de `</text>`.
- `84480ca`: dibuja el arco vectorial de elisión y ajusta la presentación de reguladores.
- `aaf9b18`: detecta arcos de elisión impresos (ejemplo `ta_o`), restringe la detección de guiones a la banda vertical exacta del verso y mejora la reconstrucción óptica.
- `0eab61e`: expone auditoría de letras en el mapa de confianza, evita amontonamiento de sílabas y mejora detección de barras.
- `a113cb6`: entrada directa JPG/PNG, auditoría de incertidumbre de letra y pruebas E2E de elisión.
- `eef6bed`: conserva ligaduras de expresión al clonar compases.

El README OMR declara que:
- El pipeline admite PDF y entrada de imágenes JPG/PNG/WebP/TIFF.
- La extracción de letras conserva elisiones y alinea sílabas sobre notas cantables.
- La auditoría de letras se expone por parte/compás/verso y diferencia alineación espacial y fallback.
- Se han añadido pruebas sintéticas E2E para PDF vectorial y JPG escaneado, con elisiones.

### Contrato MusicXML que importa a la voz

El postprocesado OMR convierte marcas internas de sinalefa `_` o `‿` en varios fragmentos `<text>` dentro de un mismo `<lyric>`, separados por `<elision> </elision>`. Cada fragmento conserva su propio `<syllabic>`. Puede conservar también `<extend>` y `<end-line>`.

Esto significa que:
- Un espacio normal dentro del contenido de un único `<text>` es un límite léxico entre palabras, pero no es una elisión. El lector de voz ahora divide ese nodo en fragmentos separados y conserva el texto original en `lyric_markup`.
- Un elemento MusicXML `<elision>` es una marca estructural explícita de elisión; no equivale a un espacio normal.
- Los fragmentos a ambos lados de `<elision>` pueden ser componentes léxicos de palabras distintas y compartir un mismo evento/ataque musical por sinalefa. Esa excepción estructural no se debe confundir con el espacio normal, que cierra una palabra.
- El guion de continuación de palabra se expresa mediante `<syllabic>begin/middle/end</syllabic>` en fragmentos/eventos sucesivos. La interpretación final debe contrastar también el texto original y el orden de los nodos.
- No aplanar los nodos ni convertir elisión en guion. No inferir que cada componente de una elisión necesita un ataque independiente: el OMR puede representarlos como una sola sílaba musical en una nota, y la voz debe conservar esa realidad musical.

### Compatibilidad actual y límite pendiente

La lectura original de MusicXML/MXL en `musicxml_lyrics.py` conserva fragmentos y elisiones; ahora divide los textos con espacios en tokens léxicos separados y marca los tokens posteriores como `syllabic_inferred` con valor `single`. Las pruebas cubren tres componentes elididos, límites silábicos individuales, espacios literales y lectura MXL desde el rootfile.

`prepare_lyrics.py` ya mantiene los componentes léxicos separados al construir `words`, incluso si comparten el mismo `event_index`.

El exportador `export_openutau.py` se protege deliberadamente:
- Si dos palabras confirmadas comparten el mismo evento por una elisión, no intenta tratarlas como una palabra completa repartida entre notas.
- Si dos fragmentos separados por espacio han quedado asignados al mismo evento/nota, el exportador lo rechaza: son palabras distintas y la partitura debe asignar al menos un evento musical a cada una.
- Una elisión con varios componentes no se pronuncia automáticamente como si fuera una palabra concatenada; por defecto se rechaza para evitar audio engañoso.
- Existe un modo experimental explícito para concatenar componentes, pero no es una solución validada y no debe convertirse en valor por defecto.

Por tanto, el puente OMR→lector de voz ya entiende la estructura de elisión a nivel de datos, pero la generación fonética/canto de elisiones compartidas sigue siendo un punto abierto. Mantener el rechazo seguro hasta diseñar y probar una representación fonética que respete el único ataque musical.

## ¿Hay un MXL nuevo disponible?

La revisión de GitHub confirma cambios recientes en el código y en las pruebas del OMR, pero no se ha localizado un fichero MXL generado y versionado como salida de esa ejecución. Los resultados de `benchmarks/corpus` y `benchmarks/results` no contienen partituras generadas en el repositorio; las carpetas de corpus/resultados están excluidas o sin artefactos publicados.

Así que no se debe afirmar que hemos inspeccionado el MXL nuevo de producción. Sí hemos revisado el contrato que el código OMR actual genera y sus pruebas sintéticas. Al reanudar, conseguir el MXL/MusicXML real recién generado y su `audit_report.json` (o respuesta `summary.lyrics_audit`) para comprobar:
1. texto y espacios originales;
2. `<syllabic>` y su continuidad;
3. `<elision>` y los componentes léxicos;
4. `<extend>` / melismas;
5. correspondencia exacta de cada sílaba musical con evento, nota y compás;
6. incidencias de auditoría por parte/compás/verso.

## Reglas de trabajo acordadas con el usuario

- La unidad musical es la nota; cada sílaba/fracción escrita debe conservar su nota original como mínimo, y los melismas prolongan esa sílaba sobre notas adicionales.
- Reconstruir una palabra completa sirve para obtener contexto de pronunciación, pero después hay que distribuir los fonemas entre las notas originales. Nunca mover la letra ni cambiar ritmo, altura o duración para acomodar el fonemizador.
- No unir automáticamente tokens `single` sin confirmación.
- Los espacios, guiones, marcas `syllabic` y `elision` se deben leer de forma estructural, no mediante una limpieza previa del texto.
- Cuando se solicite escuchar una prueba, indicar siempre voz/parte, número de letra/idioma, compases exactos, qué fragmento y qué aspecto técnico comparar. No pedir al usuario que adivine el texto: la nitidez vocal no permite usar el reconocimiento de palabras como único criterio.
- CPU-only; sin despliegues; sin ramas ni merges; no modificar el repositorio OMR.

## Punto exacto de reanudación

1. Obtener el MXL/MusicXML real más reciente producido por OMR y su auditoría correspondiente.
2. Ejecutar el lector actual contra ese archivo y producir un informe por nota: compás, evento, texto completo, fragmentos, `syllabic`, separador, elisión, extend, altura y duración.
3. Comparar esos datos con la notación impresa, sin normalizar previamente espacios o guiones.
4. Añadir al repositorio de voz fixtures derivados de casos reales anonimizados o sintéticos fieles: palabra con guiones entre notas, espacio de frontera, elisión entre dos palabras en un ataque, melisma y ligadura.
5. Diseñar tratamiento de elisión en el sintetizador antes de habilitar render completo de frases con elisiones. Hasta entonces, conservar el rechazo seguro y dejar documentado qué fragmento se excluye.
6. Repetir render y pruebas CPU; al pedir escucha, entregar compases concretos y criterio técnico, no una prueba de adivinar letras.

## Criterio de estabilidad

Se considera estable la extracción y trazabilidad de notas/sílabas, no la inteligibilidad final del canto. No declarar resuelto el proyecto hasta que:
- el MXL real se haya contrastado;
- la alineación nota/sílaba/elisión esté validada;
- el tratamiento fonético de elisiones sea seguro;
- existan pruebas auditivas comparables en catalán e inglés y, después, frases más largas;
- se haya comprobado la calidad de pronunciación sin alterar la música.


## Actualización 2026-12-26: independencia del origen y elisiones

La síntesis acepta MusicXML/MXL externos sin exigir PDF ni imagen original.
OSAP-OMR es un productor opcional; la auditoría de reconocimiento es información
adicional, no un requisito. No podemos garantizar fidelidad a un original ausente.

Se ha corregido el exportador para que la agrupación de palabras completas no
pueda saltarse la protección de eventos con varios componentes. Las palabras que
tocan esos eventos quedan fuera de la agrupación automática. Por defecto se
rechazan las elisiones; la concatenación experimental requiere autorización
explícita y sigue sin validar fonéticamente.

Se han añadido pruebas unitarias y de integración sobre el MusicXML real
`12 canço de la verge.musicxml`. Pendiente: verificar CI y diseñar la realización
fonética de las elisiones sin inventar ataques ni alterar la duración musical.
El archivo disponible es MusicXML sin comprimir; no se presupone acceso al original.


## Actualización 2026-12-26: comentarios sobre elisiones y calidad vocal

Se revisó el workflow real de render. El comando CPU utiliza actualmente
`--steps 20 --steps-variance 40 --steps-pitch 10`, `--runner cpu` y
`--load-pitch untuned`. Es una configuración orientada a mantener viable el
tiempo de ejecución en CPU; todavía no hay una comparación controlada que
demuestre cuánto mejora el audio al aumentar los pasos.

No debe describirse `--load-pitch untuned` como prueba de que DiffSinger
renderiza una curva plana. La salida de fonemización inspeccionada declara
`acoustic_flat_pitch: false`; además, DiffSinger dispone de predicción de pitch
y de expresiones/curvas de pitch. Falta comprobar específicamente qué hace la
opción CLI `--load-pitch` en la versión fijada, antes de cambiarla.

El render de CI usa un único banco CHiAKi v1.8.3, así que actualmente no hay
selección de timbre por cuerda. El fonemizador catalán sí está instalado y
funciona sin errores en las pruebas; eso no demuestra por sí solo la calidad
acústica ni la cobertura lingüística del modelo. Deben evaluarse por separado
fonemizador, modelo acústico, predictor de pitch y vocoder.

Se añadió una prueba de integración para recorrer las cuatro combinaciones de
voz/estrofa catalana y verificar que las nueve elisiones conocidas se conservan
como eventos musicales únicos durante la exportación experimental. No se
declara aún validada su pronunciación. La prueba de CI terminó correctamente; el resultado detallado y sus límites se documentan en la actualización siguiente.


## Actualización 2026-12-26: prueba real de las nueve elisiones

La prueba completa de CI ha terminado correctamente en el commit
`6121e17f34cda0bf907a563dbbad3b2e21b359b3`:

- Workflow «DiffSinger intelligibility comparison», run `51933866012`,
  resultado `success`.
- El paso «Phonemize and render all nine real Catalan elisions» ha pasado.
- Se han procesado las nueve elisiones reales de la partitura, en ocho clips
  (dos elisiones comparten el compás 1 de Voz 1).
- Para cada elisión, el informe comprueba una sola nota con el texto unido,
  una secuencia de al menos dos fonemas, ausencia de errores del fonemizador
  y WAV generado.
- Los ocho WAV de elisiones se han generado en CPU a 44,1 kHz, mono, con una
  duración aproximada de 2,76–2,77 s cada uno.
- También han pasado los 69 tests unitarios y la evaluación G2P catalana.

Artefacto reproducible de Actions:
`diffsinger-chiaki-phoneme-alignment-test`, artifact `17906796396`.
Incluye los ocho WAV, los proyectos USTX, los JSON de fonemización y
`build/elisions/diagnostic.json`, con las duraciones predichas por fonema.

### Resultado fonético observado

Las secuencias que el fonemizador catalán ha producido son:

| Compás / voz / letra | Texto unido | Fonemas CHiAKi |
|---|---|---|
| c.1, Voz 1, letra 1 | `treal` | `ca/t ca/r ca/e ca/a ca/l` |
| c.1, Voz 1, letra 1 | `tao` | `ca/t ca/a ca/o` |
| c.5, Voz 1, letra 1 | `trees` | `ca/t ca/r ca/e ca/e ca/s` |
| c.11, Voz 1, letra 1 | `queens` | `ca/k ca/e ca/e ca/n ca/s` |
| c.11, Voz 2, letra 1 | `queens` | `ca/k ca/e ca/e ca/n ca/s` |
| c.17, Voz 1, letra 3 | `queens` | `ca/k ca/e ca/e ca/n ca/s` |
| c.34, Voz 1, letra 3 | `traom` | `ca/t ca/r ca/a ca/o ca/m` |
| c.17, Voz 2, letra 3 | `queens` | `ca/k ca/e ca/e ca/n ca/s` |
| c.34, Voz 2, letra 3 | `traom` | `ca/t ca/r ca/a ca/o ca/m` |

La duración de las vocales no sigue un reparto fijo 30/70. En los casos
`treal`, `trees` y `queens`, la primera vocal recibe aproximadamente
66–74 % del tiempo vocálico y la segunda 26–34 %. En `tao` el reparto es
56/44; en `traom`, 51/49 y 57/43 según la voz. Por tanto, no se debe
imponer todavía una regla global 30/70: primero hay que validar la
pronunciación y el acento de cada caso.

### Qué demuestra y qué no demuestra

**Demostrado técnicamente:** el exportador puede unir los componentes de cada
elisión en una sola nota musical; el fonemizador catalán CHiAKi produce una
secuencia concreta sin errores; DiffSinger renderiza los ocho clips WAV.
No se han creado ataques musicales adicionales para separar los componentes.

**Todavía no demostrado:** que cada secuencia sea fonéticamente correcta en
catalán cantado, que la duración de las vocales sea la musicalmente adecuada
o que la voz resulte inteligible. La salida `queens`, por ejemplo, contiene
dos fonemas `ca/e`; su adecuación a la sinalefa concreta debe revisarse
lingüística y auditivamente, no darse por válida solo porque el motor no
devuelva errores.

La política de producción debe seguir siendo conservadora: la elisión
experimental no se convierte aún en el comportamiento por defecto. El paso
siguiente es escuchar y comparar los fragmentos concretos, comprobar la
transición entre vocales y consonantes y decidir si hacen falta transcripciones
fonéticas explícitas por caso.
