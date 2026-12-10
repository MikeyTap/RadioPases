<!-- grupo: Algoritmos -->
# T.MicroSat-1 y T.MicroSat-2

Módulo `tmicrosat.py`. Transmiten ráfagas GFSK a 9600 baudios, G3RUH y AX.25. Las tramas requieren la **grabación IQ a 48 kS/s**. Reutiliza el decodificador AX.25 de [KOSTKA](09_kostka.md) y la sincronización de [señal débil](10_kostka_senal_debil.md).

## La idea en dos niveles

| Nivel | Cómo sincroniza | Qué se comprueba |
|---|---|---|
| Normal | Banderas AX.25, como cualquier decodificador | CRC al final |
| Coherente | Con la cabecera **conocida** `TRON 1 → TRONGS` o `TRON 2 → TRONGS` (16 bytes) | El resto de bits sale solo de la señal; CRC al final |

A diferencia de la lectura débil de KOSTKA, aquí el CRC **se recibe y se comprueba**. No se invierten ni corrigen símbolos para forzarlo.

## Flujo completo

```flujo tmicrosat.analizar
a [0,0] dato: IQ, hora, TLE y frecuencia
b [0,1] paso: Calcular Doppler y atenuar interferencias fijas
c [0,2] paso: detector: ráfagas con puntaje ≥ 70
d [0,3] decision: ¿Hay ráfagas?
x [1,4] alto: Aviso: no se detectaron
e [0,5] paso: Desfase = mediana de las 10 ráfagas más fuertes
f [0,6] paso: Decodificador normal: 18 preparaciones de toda la grabación
g [0,7] paso: Demodulador coherente: ráfaga por ráfaga, la más fuerte primero
h [0,8] paso: Unir tramas iguales cercanas (menos de 1,2 s)
i [0,9] paso: Marcar como débiles las de pocas coincidencias
j [0,10] paso: Comparar bloques GPS con la órbita
k [0,11] fin: CSV, KISS y bloque «tmicrosat»
a -> b
b -> c
c -> d
d -> x : no
d -> e : sí
e -> f
f -> g
g -> h
h -> i
i -> j
j -> k
```

El detector es como el de KOSTKA, con un filtro más ancho y búsqueda de desfase de hasta ±4500 Hz. Se eligen como máximo {{c:tmicrosat.MAX_CANDIDATAS}} ráfagas en T.MicroSat-1 y {{c:tmicrosat.MAX_CANDIDATAS_2}} en T.MicroSat-2, siempre separadas más de 0,3 s, con puntaje mínimo de {{c:tmicrosat.UMBRAL}}.

**18 preparaciones del nivel normal:** 2 señales (original y limpia) × 3 desfases (medido, +120 y −130 Hz) × 3 filtros (ninguno, 6 kHz y 7,5 kHz). Cada una pasa por las 120 variantes por bloque del decodificador. Solo se conservan las tramas que empiezan por la cabecera esperada.

> **Supuesto sobre el IQ:** este módulo **da por hecho que el IQ viene con el Doppler ya corregido**. No consulta ese dato del `pass.json` (la lectura débil de KOSTKA sí lo hace). Con un IQ sin corregir, la señal «limpia» quedaría mal preparada; la original se sigue probando, pero ese caso no se ha ensayado.

## Demodulador coherente

```flujo Una ráfaga en el nivel coherente
a [0,0] dato: Trozo de señal alrededor de la ráfaga
b [0,1] paso: Buscar la cabecera en la señal limpia
c [0,2] decision: ¿Puntaje ≥ 35?
x [1,3] alto: Se pasa a otra ráfaga
d [0,4] paso: Elegir señal: limpia, original y sus versiones filtradas a 6 kHz
e [0,5] paso: Probar 5 fases × 3 ajustes de frecuencia × 4 ganancias de lazo
f [0,6] paso: _demodular: lazo de fase guiado por las decisiones
g [0,7] paso: _a_trama: descrambler, NRZI, quitar relleno hasta la bandera
h [0,8] decision: ¿CRC correcto?
i [1,9] paso: Contar una coincidencia para esa trama
j [0,10] decision: Tras cada señal, ¿alguna trama tiene 8 o más?
k [0,11] fin: Tramas de la ráfaga y sus coincidencias
a -> b
b -> c
c -> x : no
c -> d : sí
d -> e
e -> f
f -> g
g -> h
h -> i : sí
h -> j : no
i -> j
j -> d : no, siguiente señal {izq}
j -> k : sí
```

Son 4 × 5 × 3 × 4 = **240 intentos** por ráfaga como máximo. Cuando tres ráfagas con tramas coinciden en la **polaridad**, se fija esa polaridad para las restantes, porque no cambia dentro de una grabación.

## Cautela con el CRC

Un CRC de 16 bits puede acertar por azar, y se prueban muchas variantes. La app usa tres barreras:

1. La trama debe cerrar con bandera y tener un número entero de bytes.
2. El nivel normal exige la cabecera exacta; el coherente la usa para sincronizar.
3. Una trama obtenida **solo** por el nivel coherente y en **menos de 5** variantes se marca `debil`.

Como la cabecera la aporta el programa en el nivel coherente, ver `TRON n → TRONGS` en esas tramas **no es evidencia**: la evidencia es que el CRC de la trama completa cuadre con el resto de los bits.

## Bloques GPS

`_registros` une los fragmentos numerados de las balizas. Cuando aparece un bloque `#BESTXYZA` completo, `gps` lee la semana y los segundos GPS, la posición y la velocidad. Convierte la hora GPS a UTC restando 18 s y compara con la posición calculada con el TLE.

| Se guarda | No se guarda en el resultado |
|---|---|
| Hora del bloque, diferencia en km y rapidez | La posición |

Si la diferencia es de **50 km o más**, el bloque se descarta sin mostrarlo. Con un TLE muy antiguo, el GPS puede simplemente no aparecer. La [elección del TLE](05_entrada_hora_orbita.md) reduce ese riesgo. La interpretación de los campos es propia de la app; no la ha confirmado el operador.

> Los archivos CSV y KISS contienen **los bytes completos** de las tramas, incluido el GPS del satélite en el momento de la recepción. Compártelos solo con el operador. El CSV incluye además tu hora local.

## T.MicroSat-2 (v7.4)

| Qué cambia | T.MicroSat-1 | T.MicroSat-2 |
|---|---|---|
| NORAD reconocidos | 66766 y 98515 | 68433 |
| Cabecera | `TRON 1 → TRONGS` | `TRON 2 → TRONGS` |
| Ráfagas candidatas como máximo | 60 | 100: manda trenes largos de paquetes |
| Melodías | No se buscan | Se buscan en el audio demodulado del IQ |
| Archivos | `TMicroSat1_tramas` | `TMicroSat2_tramas` |

`tmicrosat.modelo` decide cuál es por NORAD o por nombre. Otros nombres parecidos con otro número no se reconocen.

**Melodía desde el IQ:** el audio FM que graba el SDR puede quedar descentrado respecto al satélite. `audio_del_iq` centra el IQ en el desfase medido con las ráfagas (si no hubo, el que anota el `pass.json`, y si tampoco, cero), filtra ±3,6 kHz, demodula la FM atenuando los instantes casi sin señal y filtra a 1400 Hz. **No sintetiza notas.** Luego se aplica [`detectar_iq`](08_melodias_fm_digital.md).

## OptiSat (v7.5)

OptiSat usa un módulo propio, `optisat.py`, que reutiliza el demodulador coherente. Necesita el IQ de 48 kS/s.

| Dato | Valor |
|---|---|
| NORAD reconocido | 68418 (o el nombre) |
| Modulación | GMSK 4800 baudios, G3RUH, AX.25 |
| Cabecera | `ABCDEF → ESGS01` |
| Frecuencia | 400,356 MHz según SatNOGS DB |
| Archivos | `OptiSat_tramas.csv` y `.kss` |

**Cómo funciona**

1. Mueve el IQ desde la frecuencia que sintonizó el grabador (`receiver.nominal_hz`) hasta la de SatNOGS.
2. Reduce las muestras a la mitad. Así, 4800 baudios se tratan como 9600 y sirven los mismos algoritmos.
3. Busca hasta 45 ráfagas y, en cada una, la cabecera. Solo sigue con las que llegan a 45 puntos.
4. Prueba tres formas de pulso (BT 0,3, 0,5 y 1,0), seis filtros y 13 fases de reloj. Elige las 14 combinaciones que dejan la señal más limpia y demodula con varios ajustes.
5. Acepta una trama **solo** si pasa el CRC **y** trae los bytes `11 01 33` en las posiciones 17 a 19. No corrige bits.

La doble condición existe porque se prueban muchas variantes y un CRC de 16 bits puede acertar por azar.

> La cabecera se aprendió de **una sola grabación**, votando bit a bit entre ráfagas. `ABCDEF` parece un indicativo genérico: el satélite se atribuye por frecuencia y Doppler, y el operador no lo ha confirmado. No se conoce el significado de los datos. Comparte los CSV y KISS solo con el operador: llevan además tu hora local.

**Telemetría de OptiSat (v7.6, `optisat_tm.py`).** Dentro de cada trama AX.25 la app separa la estructura, sin dar significado físico:

1. La información empieza por `contador · 11 01 33 · contador2 · 05 01`. Los dos contadores suben de 1 en 1 entre tramas. **No son tensión ni corriente.** El decodificador de la comunidad (el de OptiSat en SatNOGS, publicado por un aficionado) los lee como «voltaje de batería» y «corriente», y su rango de 4,35 a 4,60 V es solo un contador de 8 bits (0x1100 a 0x11FF).
2. Después viene una secuencia de registros `id · 00 · marca · largo` más sus datos. Un registro largo se reparte entre tramas, y cada trama repite el encabezado con lo que **resta** del registro. Al juntar los trozos el total coincide exacto con el largo declarado; eso comprueba la estructura.
3. En el pase del 1-12-2026: 28 tramas en 2 ráfagas, 33 registros (28 completos) de 20 tipos (`0x01`, `0x06` … `0x64`). Faltaron 6 tramas (contador salteado), y con ellas trozos de registros.
4. Se guarda `OptiSat_registros.csv` (UTC, id, tamaño, ¿completo?, hex) y se muestra una tabla en la pantalla.

**Lo que no se sabe:** qué significa cada registro. No hay documento público; el operador debe dar las definiciones (la comunidad cree que el transceptor es de EnduroSat, sin confirmar). Hay registros con números de 32 bits y otros con aspecto de números de 64 bits, y algunos valores cambian entre las dos ráfagas, pero la app no los interpreta. Los CSV son privados.

**Melodía de OptiSat (v7.6).** Con la IQ, la app demodula FM centrada en el satélite (usa el desfase hallado al leer las tramas) y busca la melodía como en T.MicroSat-2. Antes no la buscaba. En el pase del 1-12-2026 salieron 10 notas (Si Do Re Do Si La Sol La Si La, de 53,5 a 61,8 s), que son el comienzo de «Oda a la alegría» en sol mayor con las notas repetidas unidas en una sola más larga. Sobre 12 grabaciones IQ de otros pases y satélites no salió ninguna melodía. Sobre la de SO-127 (FSK de 800 baudios) el detector sí forma grupos falsos de 4 a 7 notas; por eso la app no lo ejecuta con ese satélite.

**Aviso de paquetes sin CRC (v7.5).** OptiSat y T.MicroSat cuentan en cuántas ráfagas reconocieron la cabecera. Si no sale ninguna trama, el resultado avisa de que los paquetes llegaron con errores y de que conviene conservar el IQ.

## Resultados de prueba

**Comprobado** con una grabación real: 27 tramas (9 por el nivel normal y 18 solo por el coherente) tanto en la prueba directa como desde los ZIP. Frente a 28 tramas de referencia obtenidas antes a mano, falta una débil y no hay ninguna nueva. El control invertido en el tiempo revisó 55 ráfagas y dio 0 tramas. Tarda del orden de 20 a 30 minutos en el equipo de prueba. Es una sola grabación.

**T.MicroSat-2 (v7.4), comprobado** con una grabación real, de punta a punta con `analyze.analizar`: 26 tramas (10 por el nivel normal y 16 solo por el coherente) y una melodía de 6 notas recuperada del IQ. gr_satellites, un programa independiente, sacó por su cuenta 3 de esas tramas, idénticas. Con las 48 ráfagas más fuertes de la grabación invertida en el tiempo no salió ninguna trama. El bloque GPS difiere menos de 1 km de la órbita. Es una sola grabación y no se leyeron todas las ráfagas detectadas.

**OptiSat (v7.5), comprobado** con una grabación real, de punta a punta con `analyze.analizar`: 1 trama de 79 bytes, igual byte por byte a la obtenida fuera de la app, y cabecera reconocida en 37 de 45 ráfagas. La misma función sobre la grabación de otro satélite dio 0 cabeceras y 0 tramas.
