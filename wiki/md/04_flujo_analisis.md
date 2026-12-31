# Flujo de análisis

Todo lo coordina `analyze.analizar`. Recibe el archivo, el NORAD, la frecuencia sintonizada y, opcionalmente, nombre, hora, tono CW y decodificación digital.

## Etapas

**Primera parte: preparación y buscadores sobre el audio**

```mermaid
flowchart TD
  n_a(["analyze.analizar"])
  n_b["Hora de inicio (audio.hora_inicio)"]
  n_c(["Sin hora: se detiene con un mensaje"])
  n_d["Satélite y transmisores; elegir TLE (sat.elegir_tle)"]
  n_e["Crear carpeta; copiar audio, pass.json y, si es KOSTKA o un satélite de datos, el IQ"]
  n_f["Leer audio; niveles, órbita, vecinos y cortes de memoria"]
  n_g{"¿Solo datos?"}
  n_h["SSTV (siempre que no sea satélite de datos)"]
  n_i["CW fijo, solo si diste el tono o no hubo SSTV"]
  n_j["CW con deriva"]
  n_k["Sigue en la segunda parte"]
  n_a --> n_b
  n_b -->|"falla"| n_c
  n_b -->|"ok"| n_d
  n_d --> n_e
  n_e --> n_f
  n_f --> n_g
  n_g -->|"no"| n_h
  n_h --> n_i
  n_i --> n_j
  n_j --> n_k
  n_g -->|"sí"| n_k
```

**Segunda parte: satélites específicos, salidas y veredicto**

```mermaid
flowchart TD
  n_a(["Viene de la primera parte"])
  n_b{"¿Es KOSTKA?"}
  n_c["kostka_pase.analizar: CW, 9600 y señal débil"]
  n_d{"¿Satélite de datos?"}
  n_e{"¿Hay IQ de 48 kS/s?"}
  n_f["Decodificador del satélite"]
  n_g(["Aviso: hace falta la grabación IQ"])
  n_h["Melodías (no para KOSTKA ni solo datos)"]
  n_i["Ventana de sintonía y portadoras FM"]
  n_j["Decodificación digital, si se marcó la casilla"]
  n_k["Espectrograma, audio mejorado y ficha"]
  n_l["Veredicto"]
  n_m(["Reporte KOSTKA (si aplica), resultado.json, resumen.md, notas.md y registro CSV"])
  n_a --> n_b
  n_b -->|"sí"| n_c
  n_b -->|"no"| n_d
  n_c --> n_d
  n_d -->|"sí"| n_e
  n_d -->|"no"| n_h
  n_e -->|"sí"| n_f
  n_e -->|"no"| n_g
  n_f --> n_h
  n_g --> n_h
  n_h --> n_i
  n_i --> n_j
  n_j --> n_k
  n_k --> n_l
  n_l --> n_m
```

Los «satélites de datos» son AO-73, T.MicroSat y OptiSat. En la primera parte, «solo datos» es AO-73, T.MicroSat-1, OptiSat, o T.MicroSat-2 cuando hay IQ de 48 kS/s. Esa rama «sí» omite SSTV y CW con deriva. Hay una excepción que el dibujo no muestra: si indicaste la frecuencia del tono, el CW fijo se analiza también en esos satélites.

## Qué se omite según el satélite

| Etapa | General | KOSTKA | AO-73 / T.MicroSat-1 / OptiSat | T.MicroSat-2 con IQ |
|---|---|---|---|---|
| SSTV | Sí | Sí | No | No |
| CW fijo | Si diste el tono o no hubo SSTV | Igual | Solo si diste el tono | Solo si diste el tono |
| CW con deriva | Sí | Sí | No | No |
| Melodías | Sí | **No** (los escalones del Doppler por software las imitan) | No | Sí: primero en el audio demodulado del IQ; si no hay, en el audio cargado |
| Ventana FM y portadoras | Sí | Sí | Sí | Sí |
| Digital opcional | Si se marca | Si se marca | Si se marca | Si se marca |

T.MicroSat-2 **sin** IQ se analiza como «General», con un aviso de que las tramas necesitan la IQ.

`es_kostka`, `es_funcube`, `es_optisat` y `tmicrosat.modelo` reconocen el satélite por NORAD o por nombre.

## Elección del veredicto

El veredicto es el **primero** que se cumple en esta lista:

| Orden | Condición | Veredicto |
|---|---|---|
| 1 | El satélite nunca superó el horizonte | SIN SEÑAL POSIBLE |
| 2 | AO-73 con tramas | AO-73: TELEMETRÍA DECODIFICADA (n) |
| 3 | T.MicroSat-1, T.MicroSat-2 u OptiSat con tramas | Nombre del satélite: TRAMAS AX.25 CON CRC (n). Si además hay melodía, añade «+ MELODÍA (n notas)» |
| 4 | T.MicroSat u OptiSat sin tramas, con su cabecera en 3 o más ráfagas y sin melodía | PAQUETES RECONOCIDOS, NINGUNO PASÓ EL CRC |
| 5 | AO-73, T.MicroSat-1 u OptiSat con avisos y sin resultado del módulo | SIN DECODIFICAR |
| 6 | KOSTKA con tramas, lectura débil o CW | Veredicto propio de KOSTKA |
| 7 | Imagen SSTV | SSTV RECIBIDA (mejor imagen) |
| 8 | Melodía | MELODÍA DE BALIZA RECIBIDA |
| 9 | CW con deriva | BALIZA CW RECIBIDA (lectura tentativa) |
| 10 | Alguna trama digital «fuerte» | POSIBLE TRAMA DIGITAL: revisar |
| 11 | CW analizado con el tono indicado | CW analizado (lectura tentativa) |
| 12 | Tonos intermitentes candidatos | INDICIOS |
| 13 | Portadora FM presente | SEÑAL FM PRESENTE |
| 14 | Nada | SIN RESULTADOS |

**Veredictos de los módulos posteriores.** Entre las reglas 3 y 4 el código ya comprobaba, en este orden, Geoscan («TRAMAS GEOSCAN CON CRC»), SO-127, FO-126, CAS-2T y USP; la tabla de arriba no los listaba. En v8.5 se suman, justo después de USP (también antes de la regla 4): **UNNE-1B / HADES-L con telemetría** («TELEMETRÍA DECODIFICADA (n paquetes con CRC)», con «+ VOZ CODEC2» si la hay), la **ruta de IQ genérica** («NOMBRE: TRAMAS CON CRC (n)», solo si los controles de ruido aceptados son cero) y, a continuación, **solo voz** de HADES. Los módulos nuevos de esta versión son `iq_generico.py`, `perfiles.py`, `hades.py` y `geoscan_tm.py`.

La regla 5 solo se aplica cuando el decodificador de AO-73, T.MicroSat-1 u OptiSat no llegó a ejecutarse (sin IQ) o terminó con un error. Si se ejecutó y obtuvo cero tramas, se pasa a las reglas siguientes aunque haya avisos.

## Motor general (cualquier satélite)

`universal.py` se ejecuta después de los decodificadores propios y antes del veredicto. Completa lo que falte; no sustituye nada. Meteor queda fuera.

| Paso | Qué intenta | Cuándo |
|---|---|---|
| 1 | El perfil del satélite en gr_satellites, directamente sobre la I/Q (vale para BPSK) | Nadie sacó tramas y gr_satellites conoce el NORAD |
| 1b | Barrido FSK/GFSK de 1200 a 9600 baudios | Satélite sin perfil ni decodificador propio, sin tramas y sin SSTV. Puede tardar hasta 45 min |
| 2 | Imagen SSDV dentro de las tramas (paquetes de 256 o 196 bytes, cualquier indicativo) y fragmentos «IMG» | Siempre que haya tramas |
| 3 | Baliza Morse leída desde la I/Q (lectura tentativa, sin comprobación) | Sin tramas ni SSTV |
| 4 | Voces de repetidor FM | Sin ningún otro resultado |

El barrido no se hace en los satélites que ya tienen decodificador propio en la app (KOSTKA, AO-73, T.MicroSat, OptiSat y los demás): antes alargaba cada pase sin aportar nada.

Cuando el paso 1 saca tramas, `universal.ubicar` vuelve a pasar trozos cortos de la grabación por el mismo decodificador para saber en qué segundo sonó cada una. Así el video del mensaje y el de los datos usan la ráfaga correcta y no salen mudos. Si al terminar hay datos, `analyze.py` genera también su paquete de Instagram.

Solo se admiten tramas de formatos con CRC o Reed-Solomon. gr_satellites no siempre saca las mismas tramas de una misma grabación, así que el paso 1 la repite entre 6 y 12 veces con pequeños desfases y junta las tramas distintas; en señales al límite el total aún puede variar en una.

La SSTV se busca en cualquier satélite (salvo Meteor), con ayuda de la I/Q si existe.

**Límites.** La imagen SSDV leída directamente de la señal, sin tramas, solo está para KOSTKA. La telemetría traducida sigue siendo propia de cada satélite: en los demás los bytes se muestran en crudo.

**Piezas comunes.** `comun.py` (CRC de AX.25), `audio.leer_iq` (lectura de la I/Q), `digital.tramas_hexdump` (salida de gr_satellites), `plantilla.fila` y `plantilla.foto` (láminas), `ssdv.py` (imágenes SSDV).

## Progreso

Los porcentajes de la barra son marcas fijas por etapa, no una estimación de tiempo: 12–47 % SSTV, 59–64 % KOSTKA, 60–83 % AO-73 o T.MicroSat, 85 % figuras, 100 % final.

## Reanálisis

La carpeta se nombra con fecha, hora local (al minuto) y nombre del satélite. Analizar otra vez la misma captura **reemplaza** sus resultados y su fila en el registro; `notas.md` se conserva si ya existe. Dos grabaciones del mismo satélite que empiecen en el mismo minuto comparten carpeta.
