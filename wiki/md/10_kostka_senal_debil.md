# KOSTKA: lectura de señal débil

Módulo `kostka_debil.py`. Intenta leer balizas 9600 cuando el [decodificador normal](09_kostka.md) no saca ninguna.

> **Lo más importante:** el FCS (CRC) se **calcula dentro de la búsqueda**, no se recibe y se comprueba. Por eso **no demuestra nada**. Estas lecturas nunca se presentan como tramas válidas.

## Idea general

Se conoce el comienzo de la trama: la cabecera `CQ ← OK0KST`. Eso permite sincronizarse aunque la señal sea muy débil. Después se prueban posibles textos y se elige el que mejor explica la señal, usando que el scrambler G3RUH encadena los bits y que la baliza es texto CSV.

## Flujo completo

**kostka_debil.buscar**

```mermaid
flowchart TD
  n_a[/"IQ centrado en el satélite"/]
  n_b["1. Atenuar interferencias fijas en tierra"]
  n_c["2. Detectar ráfagas GMSK 9600"]
  n_d["3. Buscar la cabecera conocida de forma coherente"]
  n_e{"¿Puntaje de cabecera ≥ 35?"}
  n_x(["Candidata descartada"])
  n_f["4. Decodificar por secuencias con 5 configuraciones"]
  n_g{"¿3 lecturas o más con forma de baliza y 3 campos de acuerdo?"}
  n_h{"¿El indicativo real supera al falso en 1,15 veces?"}
  n_i(["Lectura aceptada como «por confirmar»"])
  n_j["Comparar contadores entre balizas U"]
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d --> n_e
  n_e -->|"no"| n_x
  n_e -->|"sí"| n_f
  n_f --> n_g
  n_g -->|"no"| n_x
  n_g -->|"sí"| n_h
  n_h -->|"no"| n_x
  n_h -->|"sí"| n_i
  n_i --> n_j
```

Las ráfagas se leen **en paralelo**: cada proceso recibe solo su trozo de IQ (`paralelo.py`). El resultado es el mismo que leyéndolas una tras otra.

## 1. Quitar interferencias fijas

Una interferencia generada en tierra está quieta en la frecuencia original, mientras que el satélite se mueve por el Doppler. `limpiar` **deshace** la corrección Doppler, busca en bloques de unos 12 s las líneas que sobresalen más de 2 dB del fondo, las atenúa y vuelve a aplicar la corrección. Solo se usa si el `pass.json` indica si el IQ venía corregido.

## 2. Detectar ráfagas GMSK

En GMSK con índice 0,5, el **cuadrado** de la señal tiene dos líneas separadas exactamente 9600 Hz. Se calcula en ventanas de 160 ms cada 20 ms y se puntúa la media geométrica de ambas. Se admiten hasta 14 candidatas con puntaje de 75 o más, separadas más de 1 s. El umbral solo preselecciona: el ruido real puede llegar a ese nivel.

## 3. Cabecera coherente

La plantilla son 24 banderas y los 16 bytes de la cabecera. Se correlaciona contra todas estas incógnitas:

| Incógnita | Valores probados |
|---|---|
| Posición en el tiempo | Todas las de la ventana |
| Fase del reloj | 4 de 20 posibles (4 muestras extra por muestra original) |
| Polaridad | 2 |
| Estado inicial del scrambler | Los 2 ** 17 - 1 posibles, calculados a la vez con FFT |

El scrambler `x¹⁷ + x¹² + 1` genera una secuencia que se repite cada 131 071 bits; por eso se pueden probar todos sus estados con una correlación circular. El filtro adaptado es el **pulso principal de Laurent** de GMSK (BT = 0,5). Según el módulo, el ruido puntúa entre 16 y 21, y el umbral es 35.

`_preparar` afina después la frecuencia (±25 Hz en pasos de 0,25), la fase, la amplitud y la potencia del ruido.

## 4. Decodificación por secuencias

Es una búsqueda **en haz**: se construye el texto carácter a carácter y solo sobreviven los caminos más probables.

**Búsqueda en haz de decodificar_secuencia**

```mermaid
flowchart TD
  n_a[/"Señal sincronizada y estado tras la cabecera"/]
  n_b["Extender cada camino con cada carácter del alfabeto"]
  n_c["Avanzar 8 bits: relleno HDLC, NRZI, scrambler y lazo de fase propio"]
  n_d["Sumar la verosimilitud de la señal y la preferencia por texto CSV"]
  n_e["Conservar los 3500 mejores caminos"]
  n_f["Probar a cerrar: calcular FCS, añadir banderas y puntuar"]
  n_g{"¿Se llegó al máximo o ya no puede mejorar?"}
  n_h(["Mejor texto"])
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d --> n_e
  n_e --> n_f
  n_f --> n_g
  n_g -->|"no, siguiente carácter"| n_b
  n_g -->|"sí"| n_h
```

El alfabeto son dígitos, coma, letras mayúsculas, guion, punto, espacio y saltos de línea. La *preferencia* (prior) favorece dígitos y comas, porque la baliza es CSV.

## Reglas de aceptación

1. **Forma de baliza:** el texto debe empezar como `U,…`, `OBC,…`, `EPS,…` o `SOL,…`. Si las dos primeras configuraciones no la tienen, no se prueban las demás.
2. **Acuerdo campo a campo** (`acordar`): un campo se conserva mientras coincidan al menos 3 de 5 lecturas. La confianza **nunca sube** hacia el final del mensaje.
3. **Control con indicativo falso:** se repite la búsqueda de cabecera con `"OK9ZZZ"`. El real debe ganar por un factor de 1.15.
4. **Coherencia de contadores:** entre dos balizas U, el contador de tiempo debe avanzar lo mismo que la grabación (±2 s).

| Confianza | Significado en balizas U |
|---|---|
| firme | Campos iniciales (índices 0 a 8) con 4 votos o más |
| probable | Índices 9 y 10, o acuerdo menor |
| dudoso | Campos posteriores; se omiten del borrador de correo |

En los demás tipos de baliza el máximo es *probable*, porque no se han probado con señal real.

## Sensibilidad a la hora de inicio

La hora se usa para deshacer la corrección Doppler al quitar interferencias, así que cambia un poco la señal que llega al decodificador. **Comprobado** en una grabación, variando la hora de inicio en décimas de segundo: los campos leídos conservaron su valor, pero en una baliza débil cambió cuántos se pudieron conservar. **El final de una baliza débil está en el límite de lectura.** Repetir con la misma grabación no es una confirmación independiente.

## Cómo valorar un resultado

La evidencia que aporta es la **suma** de forma de baliza, acuerdo entre configuraciones, ventaja sobre el indicativo falso y, si hay dos balizas, coherencia de contadores. La confirmación definitiva solo puede darla el equipo del satélite comparando con sus registros.
