# Cómo ampliar la app y glosario

## Añadir un decodificador para otro satélite

Los decodificadores de AO-73 y T.MicroSat-1 son el modelo a seguir.

**Pasos para integrar un decodificador**

```mermaid
flowchart TD
  n_a["1. Crear radiopases/misatelite.py"]
  n_b["2. Reconocer el satélite por NORAD y nombre"]
  n_c["3. analizar(): recibe IQ, hora, TLE y carpeta; devuelve un diccionario"]
  n_d["4. Llamarlo en analyze.analizar y definir su veredicto"]
  n_e["5. Añadir su bloque en informe.hallazgos, con el indicador de verificado"]
  n_f["6. Añadir su panel en web/app.js, escapando los textos"]
  n_g["7. Adjuntos en correo y, si lo hay, contacto en contactos"]
  n_h["8. Probar con grabación real y con controles de ruido"]
  n_i["9. Actualizar el wiki y verificarlo"]
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d --> n_e
  n_e --> n_f
  n_f --> n_g
  n_g --> n_h
  n_h --> n_i
```

El diccionario que devuelve debería incluir al menos `n_tramas`, `avisos` y `archivos` (rutas completas; `analyze` las convierte en relativas a `datos/`).

Reglas que conviene mantener:

1. **No presentar como verificado** algo que no lo esté. Si el programa aporta parte de los bytes o calcula el CRC, dilo.
2. **Probar con controles**: ruido, o la grabación invertida en el tiempo.
3. **Tratar como no confiable** todo lo que venga de archivos o de internet.
4. **Privacidad**: usar `config.grid_publico` en lo que salga hacia fuera y no incluir elevación ni distancia sin permiso.

## Regenerar este wiki

| Parte | Dónde se edita |
|---|---|
| Texto de las páginas | `wiki/fuente/*.md` |
| Descripciones de funciones | `wiki/herramientas/descripciones.py` |
| Diagramas | Bloques `flujo`, `secuencia` y `campos` dentro de las páginas |
| Aspecto | `generar_wiki.py` (`CSS`) |

```powershell
C:\ProgramData\radioconda\python.exe -B wiki\herramientas\generar_wiki.py
```

Salidas: `wiki/html/` (para leer en el navegador, sin internet) y `wiki/md/` (Markdown con diagramas Mermaid). **No edites esas dos carpetas**: se borran al regenerar. Para generar se necesita el paquete de Python `markdown`.

El wiki es documentación: la app funciona sin la carpeta `wiki/`.

## Glosario

| Término | Significado |
|---|---|
| AOS / TCA / LOS | Salida del satélite, punto más cercano o más alto, y puesta |
| AX.25 | Protocolo de paquetes de radioaficionado |
| Baliza | Transmisión periódica del satélite |
| BPSK | Modulación que invierte la fase para representar bits |
| CRC / FCS | Código al final de una trama que detecta errores |
| CW | Telegrafía: morse encendiendo y apagando un tono |
| dBFS | Nivel respecto al máximo digital |
| Doppler | Cambio aparente de frecuencia por el movimiento del satélite |
| Downlink | Frecuencia en que transmite el satélite |
| FEC | Corrección de errores con datos redundantes |
| FFT | Cálculo del espectro de una señal |
| G3RUH | Forma de transmitir 9600 baudios con scrambler |
| GMSK / GFSK | Modulaciones de frecuencia suavizadas |
| HDLC | Formato de trama que usa AX.25: banderas y bits de relleno |
| IQ / banda base | Grabación que conserva la señal de radio antes de demodular |
| KISS | Formato de archivo o enlace para tramas de paquetes |
| NORAD | Número de catálogo de un objeto en órbita |
| NRZI | Codificación donde el cambio o no cambio representa el bit |
| QSL | Confirmación de una recepción o contacto |
| Reed-Solomon | Código que corrige errores y rechaza lo que no puede corregir |
| SatNOGS | Base de datos y red abierta de estaciones de satélite |
| Scrambler | Mezcla reversible de bits para equilibrar la señal |
| SSTV | Televisión de barrido lento: imágenes por audio |
| TLE | Dos líneas de texto que describen una órbita |
| Viterbi | Algoritmo que halla la secuencia más probable |
