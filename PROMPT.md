# Síntesis coral (MusicXML/MXL → voces cantadas en CPU)

## Objetivo
Construir un programa que lea MusicXML (`.musicxml` / `.mxl`) con letra coral y genere audio cantado comprensible y musical para ensayo. El objetivo normal es una partitura SATB: sintetizar simultáneamente las partes disponibles, conservar una pista por parte y ofrecer una mezcla sincronizada. La primera lengua que se implementará y evaluará es el catalán; las lenguas objetivo son catalán, castellano, inglés, francés, alemán e italiano.

La calidad de pronunciación y canto es prioritaria. No se declarará compatible una lengua ni se considerará aceptable una voz solo porque el fonemizador no dé errores o el motor produzca un WAV: cada combinación de lengua, fonemizador, modelo acústico, vocoder y banco debe superar revisión lingüística, escucha humana y pruebas musicales.

## Restricciones técnicas obligatorias
1. **CPU únicamente** para inferencia; no depender de GPU dedicada ni de servicios de síntesis de pago.
2. **No usar síntesis robótica de formantes** como voz cantada final. Un componente G2P separado no se tratará como sintetizador.
3. Elegir la mejor arquitectura neuronal que se pueda ejecutar razonablemente en CPU. DiffSinger/OpenUtau es una opción, no un requisito si la evaluación demuestra que otra alternativa ofrece mejor resultado.
4. Los bancos pueden ser específicos por lengua. Verificar por separado las licencias y permisos del motor, pesos acústicos, vocoder, datos y banco de voz antes de descargar, redistribuir o desplegar. No automatizar descargas ni presentar activos experimentales como aprobados.
5. Mantener la correspondencia de texto, fonemas, alturas, duraciones, silencios y ligaduras con la partitura. Una elisión MusicXML es un solo evento/ataque musical; no inventar notas para acomodar la pronunciación.

## Entregables
1. `README.md` con arquitectura, comandos de uso, cobertura lingüística realmente validada, licencias y tiempos medidos en CPU.
2. CLI para abrir `.musicxml`/`.mxl`, elegir lengua y estrofa, y generar las partes vocales disponibles como pistas separadas y mezcla. Para SATB, procesar cuatro partes vocales en la misma ejecución.
3. Flujo de síntesis que permita seleccionar/configurar timbre por parte sin alterar la música. Debe alinear las pistas y los silencios al mismo tempo y posición de partitura.
4. Pruebas de regresión para extracción, pronunciación/alineación y sincronización; evaluación auditiva con ejemplos reproducibles en cada lengua habilitada.
5. Al validar una voz, informar del modelo/banco y vocoder concretos, sus licencias, límites conocidos, duración del render CPU para 15 segundos de música y ruta del WAV resultante.

Ejemplo de uso previsto:
   ```powershell
   python sing_mxl.py <entrada.musicxml> --part 1 --lang ca --out salida.wav
   ```

El ejemplo de CLI es ilustrativo: la interfaz final debe seleccionar/procesar todas las partes solicitadas, no limitarse a una única voz.

## Orden de implementación
1. Validar catalán con un voicebank autorizado y una prueba auditiva controlada.
2. Completar generación simultánea y mezcla sincronizada de SATB.
3. Incorporar castellano, inglés, francés, alemán e italiano únicamente al validar para cada lengua la pronunciación y la calidad del canto.

No descargar un banco automáticamente para cumplir un hito si sus permisos no están claros. Si no hay un banco autorizado y con calidad suficiente, informar del bloqueo y continuar con extracción, alineación y pruebas sin atribuir calidad de canto al audio experimental.
