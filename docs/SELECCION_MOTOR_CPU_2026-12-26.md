# Selección de motor y bancos de voz para OMR Voice

Fecha: 26-12-2026

## Decisión de arquitectura no negociable

OpenMusicRepository Voice es y seguirá siendo un servicio gratuito, separado de cualquier opción de pago.

- Voice no utilizará la máquina GPU contratada para el otro servicio.
- La inferencia de Voice se ejecutará en CPU.
- No se introducirán cuotas, créditos ni límites de pago para habilitar la generación vocal básica.
- No se incorporarán dependencias externas de pago ni servicios SaaS de síntesis.
- El coste y el rendimiento de CPU se medirán con partituras reales; no se ocultará una latencia elevada.
- Los modelos, pesos, vocoder y bancos de voz deben revisarse por separado. Que el código del motor sea abierto no concede automáticamente derechos sobre los pesos o la voz.

## Estado de CHiAKi

CHiAKi / DiffSinger queda descartado como voz de referencia para Voice. El usuario escuchó las pruebas generadas y comunicó que no se aprecia vocalización y que el timbre es desagradable.

Las pruebas previas solo demostraron que el flujo técnico podía exportar, fonemizar y producir WAV en CPU. No demostraron una voz cantada aceptable. Se conserva el código como experimento y referencia de integración, pero no se seguirá afinando el tratamiento de elisiones sobre CHiAKi ni se presentará su render como éxito musical.

## CPU y OpenUtau

La documentación oficial de OpenUtau indica que DiffSinger renderiza en CPU por defecto. El parámetro de aceleración de renderizado puede afectar al equilibrio entre calidad y velocidad: reducir el speedup puede mejorar la calidad y aumentar el tiempo. Esto confirma la posibilidad técnica de probar DiffSinger sin GPU, pero no garantiza que cualquier banco tenga calidad o velocidad suficientes.

Fuente: https://github.com/openutau/OpenUtau/wiki/DiffSinger-support

## Candidatos revisados

### 1. Kuroki Kasori nJokis

- DiffSinger para OpenUtau.
- Idiomas declarados: español, inglés, portugués, francés y japonés.
- Rango óptimo publicado: C3–C5.
- El modelo nJokis incluye unos 37 minutos de grabaciones españolas, según la descripción de su demostración.
- Está en beta; no se ha validado todavía su resultado auditivo en repertorio coral ni en CPU.

Condiciones de nJokis Labs (versión publicada el 28-01-2026):
- Recursos gratuitos para fines experimentales, educativos y de creación personal/no comercial.
- Exige atribución a nJokis Labs y, cuando se indique, a la persona colaboradora que cedió la voz.
- Prohíbe revender, redistribuir con fines comerciales o integrar en servicios comerciales sin consentimiento expreso por escrito.

Decisión: candidato prioritario para una prueba local no comercial, pero no incorporarlo ni redistribuirlo en Voice hasta aclarar por escrito con nJokis Labs que autorizan el uso en un servicio web gratuito y las condiciones exactas de descarga/almacenamiento de los pesos.

Un hallazgo lingüístico favorable: el inventario fonético público de nJokis incluye símbolos para varios sonidos relevantes del catalán central, entre ellos `L` (/ʎ/), `nJ` (/ɲ/), `sh` (/ʃ/), `zh` (/ʒ/), `ch` (/t͡ʃ/) y `ax` (/ə/). También incluye `lh` como sonido lateral adicional. Esto hace que merezca una prueba de cobertura catalana, pero **no demuestra** que el modelo acústico haya sido entrenado para cantar catalán ni que el fonemizador instalado acepte todos esos símbolos en esa lengua. La correspondencia debe validarse con el banco real y con ejemplos de catalán central; no se introducirán sustituciones fonéticas por intuición.

Fuente del inventario: https://github.com/nJokisLabs/nJokis-Diffsinger/blob/main/nJokis_fonemas.md

Fuentes:
- https://njokis-labs.carrd.co/
- https://kasoriprojectsynth.wixsite.com/kasoriproject/diffsingernjokis

### 2. Lissa (nJokis Labs)

- DiffSinger.
- Idiomas declarados: español, inglés, portugués, francés y japonés.
- Rango óptimo publicado: E3–C6.
- Varios colores/modos vocales declarados.

Se aplican los mismos términos generales de nJokis Labs. La variedad de modos podría ser útil para explorar timbres de cuerda, pero no se debe interpretar como una clasificación real de soprano/contralto/tenor/bajo.

Decisión: segundo candidato para prueba local y comparación con Kuroki. La integración pública queda pendiente de la misma autorización escrita.

Fuente: https://njokis-labs.carrd.co/

### 3. Kaiz V2

- DiffSinger, actualización publicada el 10-09-2026.
- Idiomas declarados: japonés, inglés, tailandés, francés, ruso, coreano, español, chino, indonesio y filipino.
- El idioma principal es japonés.
- El proyecto indica que usa el vocoder pc_tgm_hifigan.
- Las muestras enlazadas en la página consultada no incluyen una demostración española.

Decisión: candidato secundario. Antes de descargarlo para una prueba pública hay que leer y archivar el README/TOS incluido en el paquete y verificar la licencia del modelo, los datos, el fonemizador y el vocoder. No se presupone que el soporte de idioma implique entrenamiento español suficiente.

Fuentes:
- https://www.printmov.com/kaiz
- https://github.com/mrtigermeat/tgm_hifigan

### 4. Ai-2 (Ai-two)

- DiffSinger con español como idioma nativo y otros idiomas adicionales.
- Publica varios modos vocales.
- Sus condiciones de uso prohíben el uso del personaje y sus voces para fines religiosos, políticos y otros usos especificados.

Decisión: no utilizarlo para el repertorio general de Voice. La restricción religiosa lo hace inadecuado para un catálogo coral que puede incluir música litúrgica.

Fuente: https://ko-fi.com/s/5dbc77fe24

### 5. SoulX-Singer

- Código y pesos declarados Apache-2.0.
- Síntesis de canto condicionada por MIDI o melodía, con objetivo de alta calidad y generalización entre voces.
- Los idiomas de entrenamiento declarados son mandarín, inglés y cantonés; no declara español ni catalán.
- Su flujo de inferencia y sus requisitos de memoria/CPU no están acreditados para el hardware de Voice.

Decisión: no es candidato inmediato para español/catalán ni para integración CPU. Mantenerlo como referencia tecnológica, no como solución seleccionada.

Fuente: https://github.com/Soul-AILab/SoulX-Singer

## Vocoder: punto legal y técnico independiente

Los vocoders comunitarios NSF-HiFiGAN / PC-NSF-HiFiGAN de OpenVPI se publican bajo CC BY-NC-SA 4.0. La página permite integración y redistribución bajo sus condiciones, exige atribución y aviso, y especifica que los pesos son un componente no comercial. La producción de obras comerciales con el vocoder no queda restringida, pero eso no convierte los pesos en una licencia permisiva.

Voice es gratuito, pero antes de incorporar estos pesos hay que decidir y documentar si el despliegue web no comercial encaja en la licencia y cómo se cumplirán atribución y ShareAlike. No descargar ni redistribuir los pesos automáticamente.

CHiAKi anuncia un vocoder propio Apache-2.0 entrenado desde cero. Puede estudiarse como componente separado, pero no se debe asumir que es intercambiable con cualquier modelo acústico: hay que comprobar compatibilidad de mel, F0, sample rate, hop size y calidad con el banco elegido.

Fuentes:
- https://openvpi.github.io/vocoders/
- https://chiaki.ch/en/character/chiaki

## Matriz de decisión actual

| Candidato | Español | CPU inferencia | Licencia/condiciones | Decisión |
|---|---|---|---|---|
| CHiAKi | Fonemizador y soporte multilingüe | Sí, probado técnicamente | Vocoder Apache-2.0; voz con condiciones propias | Descartado por evaluación auditiva del usuario |
| Kuroki nJokis | Declarado y con datos españoles | Compatible con OpenUtau CPU; falta medir | Términos no comerciales; pedir autorización para servicio web | Primera prueba local |
| Lissa | Declarado | Compatible con OpenUtau CPU; falta medir | Mismos términos nJokis | Segunda prueba local |
| Kaiz V2 | Declarado, idioma principal japonés | Falta medir | README/TOS y vocoder pendientes de revisión | Reserva |
| Ai-2 | Español nativo | Falta medir | Prohíbe usos religiosos | Excluido para el catálogo general |
| SoulX-Singer | No declara español | CPU no validada | Apache-2.0 declarado | No adecuado ahora |

## Siguiente trabajo

1. Solicitar a nJokis Labs autorización expresa para probar e integrar Kuroki y Lissa en un servicio web gratuito, alojando los pesos en nuestro servidor y ejecutando la inferencia solo en CPU. Preguntar también por atribución, redistribución, límites de uso y actualizaciones.
2. En paralelo, revisar los TOS incluidos en Kaiz V2 y la licencia exacta de pc_tgm_hifigan.
3. Solo después de aclarar permisos, preparar una prueba reproducible en CPU con el mismo fragmento de español para Kuroki y Lissa.
4. Evaluar primero vocales sostenidas, secuencias CV, una frase sencilla y una melodía corta; después probar una línea coral real.
5. Pedir escucha humana con compases, parte, letra y criterio técnico concretos. No aceptar como éxito que el proceso termine o que exista un WAV.
6. Si ninguna voz supera la evaluación y sus condiciones de uso, no integrar ninguna: ampliar la búsqueda o valorar entrenamiento propio únicamente cuando exista un corpus con derechos claros y una estrategia viable de CPU.

## Criterio de aceptación

Una voz solo podrá ser candidata de producción cuando se hayan verificado conjuntamente:
- calidad de vocalización y timbre mediante escucha;
- inteligibilidad y continuidad de vocales/consonantes en notas largas y cambios de nota;
- afinación y duración coherentes con MusicXML;
- resultado en español y, por separado, adaptación al catalán;
- rendimiento medido en CPU;
- licencia del motor, modelo acústico, vocoder, datos y voicebank;
- autorización suficiente para el uso concreto en el servicio web gratuito de Voice.

## Resultado de la primera prueba real de Kuroki (26-12-2026)

Se ha descargado el archivo oficial `Kuroki Kasori DS nJ-0.2.1 β` desde el enlace del autor. El RAR5 ocupa 490,626,926 bytes y 7-Zip valida sus 66 archivos íntegramente. No se conserva ni se publica el banco en el repositorio ni en los artefactos de CI.

### Compatibilidad confirmada

- OpenUtau-Chiaki CLI v1.4.0 carga los dos complementos `DiffSingerNJokisPhonemizer.dll` y `DiffSingerNJokisBasePhonemizer.dll`.
- El inventario del modelo declara exclusivamente los idiomas `en`, `es`, `fr`, `ja` y `pt`. **No declara catalán.**
- El fonemizador nJokis devuelve idioma `es` y procesa sin errores las vocales `a/e/i/o/u` y las sílabas `ma/me/mi/mo/mu/la/le/li/lo/lu`.
- El modelo acústico es `nJokis_AC_102.onnx`, sample rate 44.1 kHz, hop size 512, con pitch/duration/variance auxiliares.
- Para el primer render se instaló el vocoder que el banco declara: `nsf_hifigan_44.1k_hop512_128bin_2024.02`. El CLI tuvo que recibirlo en la carpeta `dsvocoder` del singer para resolverlo en el entorno aislado.
- Render completado en **CPU**, con 20 pasos acústicos, 40 de variación, 10 de pitch, seed 1 y pitch untuned. WAV mono PCM 16-bit, 44.1 kHz, 14.50 segundos, 1,278,732 bytes.
- El análisis automático inicial solo comparó la F0 mediana de cada una de las cinco notas sostenidas (aprox. 261, 293, 330, 349 y 393 Hz) con las alturas MIDI solicitadas. **No midió la estabilidad temporal dentro de cada nota**: una mediana correcta puede ocultar oscilaciones, deriva o vibrato excesivo. En la escucha del usuario, la pronunciación resulta razonable para fonemas sencillos, pero el tono no es suficientemente estable y podría producir desafinación al cantar una melodía. Por tanto, Kuroki sigue siendo un candidato experimental, no una voz aprobada.

### Artefacto de prueba

Workflow: `Kuroki nJokis voicebank preflight (CPU)`, ejecución `51941977345`, artefacto `17909632703`. Contiene solo el WAV de diagnóstico, el proyecto USTX y el informe de fonemización; no contiene el banco ni el vocoder.

Fragmentos de escucha:
- 0:00–0:06 del WAV sin silencio inicial: vocales sostenidas A, E, I, O, U, una nota por vocal.
- 0:06–0:09: MA, ME, MI, MO, MU.
- 0:09–0:12: LA, LE, LI, LO, LU.

La evaluación auditiva humana sigue pendiente. No se declara todavía que el timbre sea agradable ni que la voz sea adecuada para coro.

### Restricciones para producción

El vocoder NSF-HiFiGAN 2024.02 también está publicado bajo CC BY-NC-SA 4.0. Tanto ese vocoder como las condiciones de nJokis impiden tratar esta prueba como autorización de despliegue. El banco queda validado técnicamente para una prueba no comercial en CPU, pero **no se incorporará a Voice** hasta obtener autorización escrita suficiente y resolver la licencia del vocoder. La versión gratuita de Voice no convierte automáticamente cualquier uso web en uso personal o no comercial.

### Próximo paso de evaluación

Escuchar el WAV de diagnóstico y valorar, por separado:
1. si las cinco vocales se distinguen acústicamente y mantienen un timbre estable;
2. si las consonantes M y L se articulan sin golpes, cortes ni ruido;
3. si la voz suena cantada y no hablada o sintetizada de forma metálica;
4. si el timbre puede funcionar en una línea coral.

Solo si la voz supera esa escucha se prepara una frase española breve y, después, una prueba catalana basada en el inventario real de fonemas. Como el modelo no declara `ca`, la adaptación catalana se considera experimental y no se inferirá calidad catalana a partir del fonemizador.
