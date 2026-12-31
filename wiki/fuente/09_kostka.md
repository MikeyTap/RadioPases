<!-- grupo: Algoritmos -->
# KOSTKA: CW y AX.25 9600

KOSTKA (OK0KST, NORAD {{c:kostka.NORAD}}) transmite una baliza en morse y telemetría AX.25 a {{c:kostka.BAUD}} baudios con codificación G3RUH.

## Análisis completo del pase

```flujo kostka_pase.analizar
a [0,0] dato: Audio, IQ (opcional), TLE
b [0,1] paso: CW: decodificar_cw_completo
c [0,2] decision: ¿Hay IQ?
d [1,3] paso: Sin IQ: probar con el audio y avisar
e [0,3] paso: Medir el ancho que conserva el IQ; avisar si es menor de ±7 kHz
f [0,4] paso: decodificar_g3ruh y clasificar_tramas
j [0,5] paso: Buscar imágenes SSDV en el IQ
g [0,6] decision: ¿Sin balizas, con IQ y ancho suficiente?
h [1,7] paso: Lectura de señal débil
i [0,8] fin: CW, tramas, lecturas débiles y avisos
a -> b
b -> c
c -> d : no
c -> e : sí
e -> f
d -> f
f -> j
j -> g
g -> h : sí
g -> i : no
h -> i
```

## Imágenes SSDV

KOSTKA también envía imágenes a 9600 baudios, en formato SSDV (320 × 240). `kostka_imagen` las busca en el I/Q, sin necesitar el audio.

| Parte del paquete (196 bytes) | Contenido |
|---|---|
| 0-1 | `55 66` |
| 2-5 | Indicativo OK0KST en base 40 |
| 6 | Número de imagen |
| 7-8 | Número de paquete |
| 9-11 | Ancho y alto en bloques de 16, e indicador de calidad |
| 12-14 | Primer bloque que empieza en el paquete |
| 15-159 | Datos JPEG |
| 160-163 | CRC32 |
| 164-195 | Reed-Solomon |

La descripción sale de una sola recepción; no se ha contrastado con documentación del equipo.

- Primero se buscan las cabeceras en todo el pase. Se sale un paquete cada 0,19 s.
- Cada paquete se demodula a fondo y se corrige con Reed-Solomon. **Solo se acepta si pasa el CRC32.**
- Lo que no llega queda gris: no se rellena ni se retoca.
- La búsqueda y la corrección se reparten entre varios núcleos. En una grabación real de 8 minutos, el análisis completo bajó de unos 24 a 10,5 minutos en un equipo de 12 hilos, con los mismos 21 paquetes y 2 balizas.
- Los paquetes de dos pases se comparan sin los bytes de Reed-Solomon (el CRC32 no los cubre y pueden variar). Con dos pases reales: 18 + 21 paquetes, 4 repetidos idénticos, 35 distintos (150 de 300 bloques).

## La baliza CW

El mensaje esperado es `DE OK0KST = U<min> R<n> T<c> P<c> AR`.

| Letra | Campo |
|---|---|
| U | Tiempo total encendido, en minutos |
| R | Reinicios del radio |
| T | Temperatura del microcontrolador, °C |
| P | Temperatura del amplificador, °C |

### Lectura por votación

La señal se desvanece y una sola configuración puede equivocarse. Por eso cada tramo se lee con **16 combinaciones**: 4 anchos de filtro (35, 45, 60 y 80 Hz) × 4 alturas de umbral.

```flujo Lectura de la baliza por mayoría
a [0,0] dato: Audio
b [0,1] paso: _tonos: tramos con un tono estrecho manipulado entre 250 y 3000 Hz
c [0,2] paso: Para cada tramo, 16 lecturas con distinto filtro y umbral
d [0,3] paso: Umbral local con histéresis; unir huecos menores de 20 ms
e [0,4] decision: ¿La lectura es regular y variada?
f [1,5] alto: Esa lectura no vota
g [0,6] paso: Intentar recuperar puntos desvanecidos (se rotulan como inferencia)
h [0,7] paso: Interpretar el formato y votar cada campo
i [0,8] decision: ¿2 votos o más y el doble que el segundo?
j [1,9] alto: Campo no informado
k [0,10] fin: Campo aceptado, con votos y detalle
a -> b
b -> c
c -> d
d -> e
e -> f : no
e -> g : sí
g -> h
h -> i
i -> j : no
i -> k : sí
```

Para cada campo se guarda en cuántas lecturas apareció **sin recuperar puntos** (`literales`). Si es cero, el informe lo marca como dudoso. Si la letra U no se leyó limpia y se dedujo por el formato, queda marcado en `u_inferida`.

Si no sale nada con tono estable, `decodificar_cw_completo` usa [`cwglide`](07_cw.md) para fijar el tono a 700 Hz y reintenta. En ese camino añade 8 s de ruido artificial antes y después **solo para estimar el umbral**.

> Esta lectura usa el formato conocido de la baliza. Es una lectura **asistida por el formato**, no una copia a ciegas.

## Decodificador AX.25 G3RUH propio

### Cadena de señal

```flujo De la señal a una trama verificada
a [0,0] dato: IQ complejo (o audio de discriminador)
b [0,1] paso: Bloques de 20 s con 1,5 s de solape
c [0,2] paso: Filtro de canal: 7,5 y 10 kHz
d [0,3] paso: Discriminador FM: ángulo entre muestras consecutivas
e [0,4] paso: Quitar la componente continua (media móvil de 12 ms)
f [0,5] paso: Filtro paso bajo: 4,8 y 6 kHz
g [0,6] paso: Muestrear símbolos: 10 fases × 3 relojes (0 y ±60 ppm)
h [0,7] paso: Deshacer el scrambler G3RUH y la codificación NRZI
i [0,8] paso: Buscar banderas 0x7E y quitar los bits de relleno
j [0,9] decision: ¿Longitud válida y CRC correcto?
k [1,10] alto: Se descarta
l [0,11] fin: Trama única (repetidas en menos de 1 s se cuentan juntas)
a -> b
b -> c
c -> d
d -> e
e -> f
f -> g
g -> h
h -> i
i -> j
j -> k : no
j -> l : sí
```

Con IQ se prueban 2 canales × 2 filtros × 30 muestreos = **120 variantes por bloque**. Con audio no hay filtro de canal: 60 variantes.

### Descodificación de bits

```
descrambler G3RUH:  d[n] = r[n]  XOR  r[n−12]  XOR  r[n−17]
NRZI:               sin cambio de nivel → 1      cambio → 0
relleno HDLC:       tras cinco unos se elimina el cero insertado
```

### Estructura de la trama

```campos Trama AX.25 UI
Bandera | 1 byte | 0x7E, delimita la trama
Destino | 7 bytes | 6 caracteres desplazados 1 bit y el SSID
Origen | 7 bytes | Igual que destino
Vía | 0 o más de 7 bytes | Repetidores; hasta 10 direcciones en total
Control | 1 byte | 0x03 en tramas UI
PID | 1 byte | 0xF0: sin protocolo de capa 3
Información | variable | Texto; en KOSTKA, campos CSV
FCS | 2 bytes | CRC-16/X.25, byte bajo primero
```

El CRC usa el polinomio reflejado 0x8408, valor inicial 0xFFFF e inversión final.

### Segunda barrera: las direcciones

Con tantas variantes, un CRC de 16 bits puede acertar por casualidad. `clasificar_tramas` exige además direcciones legibles. Las que no las tienen se cuentan como *descartadas*. Una trama solo se atribuye a KOSTKA si `OK0KST` aparece en sus direcciones:

| Tipo | Condición |
|---|---|
| baliza | OK0KST es origen o destino |
| digipeater | OK0KST está en la ruta «vía» |
| otras | AX.25 legible sin OK0KST |

## Telemetría CSV

`parsear_telemetria` reconoce las balizas por su prefijo (`OBC`, `EPS`, `SOL`, `MRG` o `U`, `ATR`, `IMU`) y, sin prefijo, por el número de campos de los formatos antiguos. Las definiciones siguen la documentación pública del proyecto y `kostka.ksy` de satnogs-decoders, según indica el módulo. El RSSI se convierte como `valor / 2 − 134`. Si el número de campos no coincide, se avisa y se conserva el valor crudo.

## Telemetría completa traducida (`kostka_tm.py`)

Toma lo que ya leyó la app (tramas con CRC o balizas de señal débil) y lo presenta campo por campo: nombre en español e inglés, unidad, qué mide y estado.

| Estado | Significado |
|---|---|
| ok | Valor creíble |
| dudoso | El decodificador no lo leyó igual en suficientes intentos, o el campo no tiene definición publicada |
| inválido | Imposible físicamente o con texto dañado por el ruido; se muestra en el informe, pero no debe usarse |

Se usa en:

- El informe HTML, PDF y Markdown de la captura.
- El reporte para el equipo: `full_telemetry_EN.md` dentro del ZIP y `telemetria_completa_ES.md`.
- La publicación de Instagram: texto, video con una escena por subsistema y carrusel de imágenes en `03_instagram/carrusel`.

El material de Instagram solo muestra valores creíbles, sin indicativos de terceros ni datos en hexadecimal.

**Límites:** las lecturas de señal débil no tienen CRC verificado de forma independiente, y el significado de los campos sigue la documentación pública; el equipo de KOSTKA debe confirmarlo.

## Reporte para el equipo

`kostka_pase.crear_reporte` crea una carpeta con un borrador en inglés, un LEEME en español, CSV, KISS (si hay tramas) y un ZIP. El asunto y el texto cambian según lo que realmente se obtuvo:

| Situación | Qué dice el borrador |
|---|---|
| Hay tramas con CRC | Reporte AX.25; puede pedir la QSL de paquetes |
| Solo lecturas débiles | Declara que **no** hay CRC verificado y pide confirmación |
| Solo CW | Reporte de CW; no pide la QSL de paquetes |

> El borrador de este reporte incluye la **elevación** de cada baliza. Revísalo antes de enviarlo.
