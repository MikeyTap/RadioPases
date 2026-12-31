# KOSTKA: CW y AX.25 9600

KOSTKA (OK0KST, NORAD 69935) transmite una baliza en morse y telemetría AX.25 a 9600 baudios con codificación G3RUH.

## Análisis completo del pase

**kostka_pase.analizar**

```mermaid
flowchart TD
  n_a[/"Audio, IQ (opcional), TLE"/]
  n_b["CW: decodificar_cw_completo"]
  n_c{"¿Hay IQ?"}
  n_d["Sin IQ: probar con el audio y avisar"]
  n_e["Medir el ancho que conserva el IQ; avisar si es menor de ±7 kHz"]
  n_f["decodificar_g3ruh y clasificar_tramas"]
  n_j["Buscar imágenes SSDV en el IQ"]
  n_g{"¿Sin balizas, con IQ y ancho suficiente?"}
  n_h["Lectura de señal débil"]
  n_i(["CW, tramas, lecturas débiles y avisos"])
  n_a --> n_b
  n_b --> n_c
  n_c -->|"no"| n_d
  n_c -->|"sí"| n_e
  n_e --> n_f
  n_d --> n_f
  n_f --> n_j
  n_j --> n_g
  n_g -->|"sí"| n_h
  n_g -->|"no"| n_i
  n_h --> n_i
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

**Lectura de la baliza por mayoría**

```mermaid
flowchart TD
  n_a[/"Audio"/]
  n_b["_tonos: tramos con un tono estrecho manipulado entre 250 y 3000 Hz"]
  n_c["Para cada tramo, 16 lecturas con distinto filtro y umbral"]
  n_d["Umbral local con histéresis; unir huecos menores de 20 ms"]
  n_e{"¿La lectura es regular y variada?"}
  n_f(["Esa lectura no vota"])
  n_g["Intentar recuperar puntos desvanecidos (se rotulan como inferencia)"]
  n_h["Interpretar el formato y votar cada campo"]
  n_i{"¿2 votos o más y el doble que el segundo?"}
  n_j(["Campo no informado"])
  n_k(["Campo aceptado, con votos y detalle"])
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d --> n_e
  n_e -->|"no"| n_f
  n_e -->|"sí"| n_g
  n_g --> n_h
  n_h --> n_i
  n_i -->|"no"| n_j
  n_i -->|"sí"| n_k
```

Para cada campo se guarda en cuántas lecturas apareció **sin recuperar puntos** (`literales`). Si es cero, el informe lo marca como dudoso. Si la letra U no se leyó limpia y se dedujo por el formato, queda marcado en `u_inferida`.

Si no sale nada con tono estable, `decodificar_cw_completo` usa [`cwglide`](07_cw.md) para fijar el tono a 700 Hz y reintenta. En ese camino añade 8 s de ruido artificial antes y después **solo para estimar el umbral**.

> Esta lectura usa el formato conocido de la baliza. Es una lectura **asistida por el formato**, no una copia a ciegas.

## Decodificador AX.25 G3RUH propio

### Cadena de señal

**De la señal a una trama verificada**

```mermaid
flowchart TD
  n_a[/"IQ complejo (o audio de discriminador)"/]
  n_b["Bloques de 20 s con 1,5 s de solape"]
  n_c["Filtro de canal: 7,5 y 10 kHz"]
  n_d["Discriminador FM: ángulo entre muestras consecutivas"]
  n_e["Quitar la componente continua (media móvil de 12 ms)"]
  n_f["Filtro paso bajo: 4,8 y 6 kHz"]
  n_g["Muestrear símbolos: 10 fases × 3 relojes (0 y ±60 ppm)"]
  n_h["Deshacer el scrambler G3RUH y la codificación NRZI"]
  n_i["Buscar banderas 0x7E y quitar los bits de relleno"]
  n_j{"¿Longitud válida y CRC correcto?"}
  n_k(["Se descarta"])
  n_l(["Trama única (repetidas en menos de 1 s se cuentan juntas)"])
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d --> n_e
  n_e --> n_f
  n_f --> n_g
  n_g --> n_h
  n_h --> n_i
  n_i --> n_j
  n_j -->|"no"| n_k
  n_j -->|"sí"| n_l
```

Con IQ se prueban 2 canales × 2 filtros × 30 muestreos = **120 variantes por bloque**. Con audio no hay filtro de canal: 60 variantes.

### Descodificación de bits

```
descrambler G3RUH:  d[n] = r[n]  XOR  r[n−12]  XOR  r[n−17]
NRZI:               sin cambio de nivel → 1      cambio → 0
relleno HDLC:       tras cinco unos se elimina el cero insertado
```

### Estructura de la trama

**Trama AX.25 UI**

| Campo | Tamaño | Contenido |
|---|---|---|
| **Bandera** | 1 byte | 0x7E, delimita la trama |
| **Destino** | 7 bytes | 6 caracteres desplazados 1 bit y el SSID |
| **Origen** | 7 bytes | Igual que destino |
| **Vía** | 0 o más de 7 bytes | Repetidores; hasta 10 direcciones en total |
| **Control** | 1 byte | 0x03 en tramas UI |
| **PID** | 1 byte | 0xF0: sin protocolo de capa 3 |
| **Información** | variable | Texto; en KOSTKA, campos CSV |
| **FCS** | 2 bytes | CRC-16/X.25, byte bajo primero |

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
