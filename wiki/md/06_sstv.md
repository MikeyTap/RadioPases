# SSTV Robot 36

Módulo `sstv.py`. Detecta y decodifica imágenes Robot 36 (las que suele transmitir la ISS) a partir del audio FM.

## Cómo es una línea

La imagen tiene 240 líneas de 150 ms. El brillo va en la frecuencia del audio: 1500 Hz es negro y 2300 Hz es blanco.

**Una línea Robot 36 (150 ms)**

| Campo | Tamaño | Contenido |
|---|---|---|
| **Sincronismo** | 9 ms | Tono de 1200 Hz que marca el inicio |
| **Porche** | 3 ms | 1500 Hz |
| **Luminancia Y** | 88 ms | Brillo de 320 puntos |
| **Separador** | 4,5 ms | 1500 Hz en líneas pares; 2300 Hz en impares |
| **Porche 2** | 1,5 ms | 1900 Hz |
| **Croma** | 44 ms | R−Y en líneas pares, B−Y en impares (160 puntos) |

## Frecuencia instantánea

1. Filtro paso banda de 1000 a 2600 Hz (Butterworth de orden 6, aplicado en los dos sentidos).
2. Señal analítica con la transformada de Hilbert.
3. La frecuencia es la derivada de la fase, `Δfase × 48000 / 2π`.
4. Se promedia en 24 muestras **ponderando por la potencia**: así los instantes con poca señal pesan menos.

## Detección: «plegar» la señal

El sincronismo se repite cada 150 ms. Se marca dónde la frecuencia baja de 1350 Hz y se superponen todos los periodos de la ventana. Si hay SSTV, las marcas caen siempre en la misma fase y aparece un pico; el ruido se reparte.

**Detección de tramos con SSTV**

```mermaid
flowchart TD
  n_a[/"Audio a 48 kHz"/]
  n_b["Ventanas de 12 s cada 4 s"]
  n_c["Frecuencia instantánea; indicador «menor de 1350 Hz» suavizado 9 ms"]
  n_d["Plegar en 600 celdas con 7 periodos alrededor de 150 ms (±0,45 ms)"]
  n_e["z = (pico − media) / desviación; quedarse con el mejor periodo"]
  n_f{"¿z ≥ 4,2?"}
  n_g["Abrir un tramo o extender el anterior si se tocan"]
  n_h(["Lista de tramos (inicio, fin, z máximo)"])
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d --> n_e
  n_e --> n_f
  n_f -->|"sí"| n_g
  n_f -->|"no"| n_h
  n_g --> n_h
```

Según la documentación del propio módulo, el ruido da z menor de 3,8 y una señal SSTV entre 4,4 y 4,9. El umbral queda entre ambos.

## Decodificación de una imagen

**De un tramo a una imagen**

```mermaid
flowchart TD
  n_a[/"Tramo detectado, con 1,5 s de margen"/]
  n_b["Afinar el periodo (81 valores, ±0,4 ms) y la posición del sincronismo"]
  n_c["Calidad de cada línea: fracción del sincronismo bajo 1350 Hz"]
  n_d{"¿20 líneas o más y al menos 12 buenas?"}
  n_e(["No hay imagen"])
  n_f["La última línea buena fija el final; se cuentan 240 líneas hacia atrás"]
  n_g["Muestrear Y (320 puntos) y croma (160) promediando cada intervalo"]
  n_h["Decidir cuáles líneas son pares con la frecuencia del separador"]
  n_i["Convertir Y, R−Y y B−Y a color RGB"]
  n_j(["Imagen, calidad por línea e instantes de inicio y fin"])
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d -->|"no"| n_e
  n_d -->|"sí"| n_f
  n_f --> n_g
  n_g --> n_h
  n_h --> n_i
  n_i --> n_j
```

«Líneas buenas» para anclar la imagen son las que superan 0,4 tras suavizar la calidad en 5 líneas.

Conversión de color aplicada:

```
R = Y + 1,402·(R−Y)
G = Y − 0,344·(B−Y) − 0,714·(R−Y)
B = Y + 1,772·(B−Y)
```

Como cada línea solo trae una de las dos cromas, la otra se toma de la línea vecina.

## Calidad y clasificación

| Medida | Criterio |
|---|---|
| Línea clara (`lineas_ok`) | calidad > 0,6 |
| Línea parcial | calidad entre 0,3 y 0,6 |
| La imagen se guarda | al menos 12 líneas claras (lo exige `analyze`) |
| casi completa | 85 % o más de líneas claras |
| parcial | 50 % o más |
| débil | menos de 50 % |

## Imágenes que se guardan

| Archivo | Procesado |
|---|---|
| `original_640` | Sin retoques. Es la que se prepara para ARISS |
| `color` y `gris` | La misma señal ampliada a 960×720 |
| `reparada_640` | Interpola las líneas con calidad menor de 0,6 si el hueco entre líneas buenas no pasa de 14 |
| `mejorada_640` | Con 50 % o más: filtros de mediana y suavizado de croma. Con menos: blanco y negro filtrado, porque el color sería ruido |

> Las versiones *reparada* y *mejorada* rellenan o suavizan la imagen. Para un reporte usa la original.

## Dónde empieza la imagen

El lector busca la cabecera VIS (1900 Hz, una pausa a 1200 Hz, 1900 Hz y el bit de arranque) y empieza la imagen ahí.
Sin cabecera, se ancla en la última línea con buen sincronismo. Esto último falla cuando la señal se apaga antes de
terminar la foto: la imagen sale corrida hacia abajo.

## Color con ruido: la I/Q ayuda

Si el pase era de SSTV, hay grabación I/Q y la imagen quedó con menos del 85 % de líneas claras, la app la rehace:
el brillo se vuelve a demodular con el filtro centrado en la portadora, y el color se lee tono por tono, con mucho
menos grano. El original del lector normal se conserva sin retoques.

## Señal muy débil: lectura desde la I/Q (`sstv_debil.py`)

Con señal débil el demodulador FM se derrumba y el audio queda en ruido, aunque la imagen siga en la grabación I/Q.
Esta ruta no demodula: para cada instante compara la I/Q con una portadora FM modulada con cada tono entre 1475 y
2325 Hz (portadora y armónicos, con las amplitudes de Bessel), ajusta portadora y desviación, busca el ritmo de
150 ms y la cabecera, y promedia puntos y líneas vecinos.

Solo actúa cuando el `pass.json` dice que la señal del pase era SSTV y el lector normal no sacó ninguna imagen con
al menos la mitad de las líneas. Arma la imagen si hay sincronismo en 100 líneas o más y su nivel medio está claramente sobre el del ruido; si no,
solo avisa.

> Salen las formas y colores grandes. El detalle fino y el texto pequeño se pierden en el promediado: la app marca la
> imagen como *débil* y lo dice en la publicación.

En el pase de RS95S del 27-12-2026, con la señal cerca de 7 dB por debajo del ruido, el lector normal no sacó nada y
esta ruta leyó una imagen reconocible.

## Límites

- Solo Robot 36.
- No corrige la inclinación fina línea a línea: usa un periodo constante para toda la imagen.
- Si la grabación corta el final de la imagen, la alineación vertical puede quedar desplazada, porque se ancla en la última línea buena.
