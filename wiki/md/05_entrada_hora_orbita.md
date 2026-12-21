# Entrada, hora y órbita

## ZIP de SATCOM Tracker

`entrada.abrir_zip` reconoce las partes con nombre `…_N_datos|audio|baseband.zip`, reúne todas las de la misma captura que estén en la carpeta de entrada y las extrae en una sola.

**Qué se extrae y qué archivo se analiza**

```mermaid
flowchart TD
  n_a(["Archivo .zip"])
  n_b["Reunir las partes con el mismo prefijo"]
  n_c["Extraer solo .wav y _pass.json, con nombres planos y saneados"]
  n_d(["Más de 2 GB declarados o ZIP dañado: error"])
  n_e{"¿Hay WAV que no sea IQ?"}
  n_f(["Se analiza audio_raw; si no, audio_clean; si no, otro WAV"])
  n_g{"¿Solo hay IQ?"}
  n_h(["Se analiza el IQ (analyze deriva un audio si es de 48 kS/s en KOSTKA, AO-73 o T.MicroSat)"])
  n_i(["Ningún WAV: pedir las otras partes"])
  n_a --> n_b
  n_b --> n_c
  n_c -->|"falla"| n_d
  n_c -->|"ok"| n_e
  n_e -->|"sí"| n_f
  n_e -->|"no"| n_g
  n_g -->|"sí"| n_h
  n_g -->|"no"| n_i
```

Protecciones de la extracción: se descartan las rutas internas del ZIP (solo queda el nombre), se reemplazan caracteres no permitidos, se quitan puntos iniciales y se limita el tamaño total declarado de cada parte a `2 * 1024 ** 3` bytes.

`entrada.iq_de` localiza el IQ: el propio archivo si su nombre termina en `IQ`, o el WAV del mismo prefijo que termine en `IQ`.

Un WAV estéreo también se trata como I/Q aunque su nombre no termine en `IQ` (`entrada.es_iq_estereo`): debe ser de 16 bits, de 96 kS/s o más (o de 48 kS/s en adelante si el nombre dice `ksps` o `baseband`), con dos canales de potencia parecida y casi independientes. El audio estéreo con los dos canales iguales o uno en silencio no cumple. Antes de analizarlo, `entrada.iq_a_48k` hace una copia a 48 kS/s en la carpeta de la captura; el original no se toca.

> **Importante en grabaciones SDR:** el `audio_raw` depende del modo y del filtro que usaste. En una grabación de prueba de AO-73 la señal quedó fuera del audio USB y solo estaba en el IQ (**comprobado**). Para AO-73 y T.MicroSat-1 la app decodifica siempre desde el IQ.

## Hora de inicio

`audio.hora_inicio` usa la primera fuente disponible:

**Prioridad de las fuentes de hora**

```mermaid
flowchart TD
  n_a{"1. ¿Hora escrita en el formulario?"}
  n_b(["Se usa (local, o UTC si se indica)"])
  n_c{"2. ¿pass.json con start_utc?"}
  n_d(["Hora UTC del grabador"])
  n_e{"3. ¿Fecha y hora en el nombre?"}
  n_f(["UTC si lleva Z, UTC o +00:00; si no, local"])
  n_g{"4. ¿Metadato creation_time?"}
  n_h(["Esa hora menos la duración"])
  n_i(["Desconocida: el análisis se detiene"])
  n_a -->|"sí"| n_b
  n_a -->|"no"| n_c
  n_c -->|"sí"| n_d
  n_c -->|"no"| n_e
  n_e -->|"sí"| n_f
  n_e -->|"no"| n_g
  n_g -->|"sí"| n_h
  n_g -->|"no"| n_i
```

### Fracción de segundo del `pass.json` (v7.3)

`start_utc` viene en segundos enteros. `audio.inicio_de_pase` la afina así:

| Orden | Campo | Se usa solo si |
|---|---|---|
| 1 | `first_sample_utc` (en la raíz o en `summary`; previsto para una versión futura del grabador) | difiere 10 s o menos de `start_utc` |
| 2 | `summary.start_ms` (milisegundos desde 1970) | difiere 1 s o menos de `start_utc` |
| 3 | `start_utc` | no hay un dato más fino que concuerde |

Sin `start_utc`, solo se acepta `first_sample_utc`. Un valor ilegible o que no concuerde se ignora, porque el `pass.json` es un archivo externo. Al **reanalizar**, si la hora venía del `pass.json` se vuelve a leer de él; si no, se usa la guardada con sus decimales (`server._inicio_de_reanalisis`).

La hora del equipo que grabó puede tener un error de uno o varios segundos, aunque lleve decimales.

Internamente todo se calcula en **UTC**. La hora local se obtiene sumando `utc_offset_h` del perfil. La precisión depende del reloj del equipo que grabó y del momento en que marca el inicio.

## Locator

`config.grid_a_latlon` acepta 4, 6 u 8 caracteres con el formato de Maidenhead (dos letras A–R, dos cifras y, si se quiere, dos letras A–X y dos cifras más) y devuelve el centro de la cuadrícula (con 8 usa la precisión de 6). Los cálculos usan el grid del perfil; todo lo que se publica pasa por `config.grid_publico`, que lo recorta a **4 caracteres**.

Mientras el perfil siga con el locator de fábrica `JJ00`, la app **no analiza** y pide configurar la estación: sin la ubicación real, casi todo saldría «bajo el horizonte». También rechaza grabaciones de menos de 3 segundos.

El `pass.json` es un archivo externo: si uno de sus bloques no tiene el tipo esperado, se ignora ese bloque.

## Datos de SatNOGS

`sat._leer` guarda en caché tres listas (satélites, transmisores y TLE). Si un archivo no existe o tiene más de 3 días intenta descargarlo; sin conexión sigue con la copia anterior.

## Elección del TLE (v7.1)

Un TLE describe la órbita en una fecha concreta, llamada *época*. Cuanto más lejos está esa fecha de la grabación, mayor puede ser el error. `sat.elegir_tle` compara dos candidatos:

**Selección de los elementos orbitales**

```mermaid
flowchart TD
  n_a[/"TLE de las referencias de la app"/]
  n_b[/"TLE dentro del pass.json"/]
  n_c{"¿Formato, suma de control, NORAD y cálculo correctos?"}
  n_d(["Se ignora"])
  n_e["Elegir la época más cercana a la hora de la grabación"]
  n_f{"¿Hay algún candidato?"}
  n_g(["Error: actualizar datos de SatNOGS"])
  n_h(["TLE elegido; se anota fuente, época y edad en el registro y en res.tle"])
  n_a --> n_e
  n_b --> n_c
  n_c -->|"no"| n_d
  n_c -->|"sí"| n_e
  n_e --> n_f
  n_f -->|"no"| n_g
  n_f -->|"sí"| n_h
```

`sat.tle_valido` exige líneas ASCII de 69 caracteres, prefijo `1 ` y `2 `, el NORAD esperado en ambas, la suma de control y que `ephem` calcule una altura entre 100 y 60 000 km. Si la distancia a la grabación supera 3 días, el registro lo avisa.

El informe PDF muestra la época usada. La ficha del satélite y los próximos pases siguen usando las referencias de la app.

La antigüedad del TLE importa: en una prueba, un TLE reciente dio un error de órbita mucho menor que uno de varios días.

## Geometría del pase

| Función | Resultado |
|---|---|
| `sat.tabla_orbita` | Cada 30 s: elevación, azimut, distancia, Doppler y desfase respecto a tu sintonía; además AOS, culminación y LOS |
| `sat.en_instante` | Elevación, distancia y azimut en un momento |
| `sat.vecinos` | Otros satélites que transmiten a ±30 kHz de tu sintonía y estuvieron sobre el horizonte |
| `sat.proximos_pases` | Pases futuros por encima de la elevación mínima |

El Doppler se calcula como:

```
f_doppler = - velocidad_radial / c × f_satélite
desfase   = f_satélite + f_doppler - f_sintonizada
```

Un valor positivo significa que la señal se recibe por encima de la frecuencia nominal. `f_satélite` es la frecuencia del transmisor de SatNOGS más cercana a tu sintonía.

## Niveles y cortes de memoria

`audio.niveles` informa duración, pico, RMS y muestras recortadas. `audio.cortes_memoria` busca silencios de 250 a 600 ms: son los que produce un radio al cambiar de memoria para seguir el Doppler.
