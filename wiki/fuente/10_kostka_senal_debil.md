<!-- grupo: Algoritmos -->
# KOSTKA: lectura de señal débil

Módulo `kostka_debil.py`. Intenta leer balizas 9600 cuando el [decodificador normal](09_kostka.md) no saca ninguna.

> **Lo más importante:** el FCS (CRC) se **calcula dentro de la búsqueda**, no se recibe y se comprueba. Por eso **no demuestra nada**. Estas lecturas nunca se presentan como tramas válidas.

## Idea general

Se conoce el comienzo de la trama: la cabecera `CQ ← OK0KST`. Eso permite sincronizarse aunque la señal sea muy débil. Después se prueban posibles textos y se elige el que mejor explica la señal, usando que el scrambler G3RUH encadena los bits y que la baliza es texto CSV.

## Flujo completo

```flujo kostka_debil.buscar
a [0,0] dato: IQ centrado en el satélite
b [0,1] paso: 1. Atenuar interferencias fijas en tierra
c [0,2] paso: 2. Detectar ráfagas GMSK 9600
d [0,3] paso: 3. Buscar la cabecera conocida de forma coherente
e [0,4] decision: ¿Puntaje de cabecera ≥ 35?
x [1,5] alto: Candidata descartada
f [0,6] paso: 4. Decodificar por secuencias con 5 configuraciones
g [0,7] decision: ¿3 lecturas o más con forma de baliza y 3 campos de acuerdo?
h [0,8] decision: ¿El indicativo real supera al falso en 1,15 veces?
i [0,9] fin: Lectura aceptada como «por confirmar»
j [0,10] paso: Comparar contadores entre balizas U
a -> b
b -> c
c -> d
d -> e
e -> x : no
e -> f : sí
f -> g
g -> x : no {der}
g -> h : sí
h -> x : no {der}
h -> i : sí
i -> j
```

Las ráfagas se leen **en paralelo**: cada proceso recibe solo su trozo de IQ (`paralelo.py`). El resultado es el mismo que leyéndolas una tras otra.

## 1. Quitar interferencias fijas

Una interferencia generada en tierra está quieta en la frecuencia original, mientras que el satélite se mueve por el Doppler. `limpiar` **deshace** la corrección Doppler, busca en bloques de unos 12 s las líneas que sobresalen más de 2 dB del fondo, las atenúa y vuelve a aplicar la corrección. Solo se usa si el `pass.json` indica si el IQ venía corregido.

## 2. Detectar ráfagas GMSK

En GMSK con índice 0,5, el **cuadrado** de la señal tiene dos líneas separadas exactamente 9600 Hz. Se calcula en ventanas de 160 ms cada 20 ms y se puntúa la media geométrica de ambas. Se admiten hasta {{c:kostka_debil.MAX_CANDIDATAS}} candidatas con puntaje de {{c:kostka_debil.UMBRAL_RAFAGA}} o más, separadas más de 1 s. El umbral solo preselecciona: el ruido real puede llegar a ese nivel.

## 3. Cabecera coherente

La plantilla son 24 banderas y los 16 bytes de la cabecera. Se correlaciona contra todas estas incógnitas:

| Incógnita | Valores probados |
|---|---|
| Posición en el tiempo | Todas las de la ventana |
| Fase del reloj | 4 de 20 posibles (4 muestras extra por muestra original) |
| Polaridad | 2 |
| Estado inicial del scrambler | Los {{c:kostka_debil.PER}} posibles, calculados a la vez con FFT |

El scrambler `x¹⁷ + x¹² + 1` genera una secuencia que se repite cada 131 071 bits; por eso se pueden probar todos sus estados con una correlación circular. El filtro adaptado es el **pulso principal de Laurent** de GMSK (BT = 0,5). Según el módulo, el ruido puntúa entre 16 y 21, y el umbral es {{c:kostka_debil.UMBRAL_CABECERA}}.

`_preparar` afina después la frecuencia (±25 Hz en pasos de 0,25), la fase, la amplitud y la potencia del ruido.

## 4. Decodificación por secuencias

Es una búsqueda **en haz**: se construye el texto carácter a carácter y solo sobreviven los caminos más probables.

```flujo Búsqueda en haz de decodificar_secuencia
a [0,0] dato: Señal sincronizada y estado tras la cabecera
b [0,1] paso: Extender cada camino con cada carácter del alfabeto
c [0,2] paso: Avanzar 8 bits: relleno HDLC, NRZI, scrambler y lazo de fase propio
d [0,3] paso: Sumar la verosimilitud de la señal y la preferencia por texto CSV
e [0,4] paso: Conservar los 3500 mejores caminos
f [0,5] paso: Probar a cerrar: calcular FCS, añadir banderas y puntuar
g [0,6] decision: ¿Se llegó al máximo o ya no puede mejorar?
h [0,7] fin: Mejor texto
a -> b
b -> c
c -> d
d -> e
e -> f
f -> g
g -> b : no, siguiente carácter {izq}
g -> h : sí
```

El alfabeto son dígitos, coma, letras mayúsculas, guion, punto, espacio y saltos de línea. La *preferencia* (prior) favorece dígitos y comas, porque la baliza es CSV.

## Reglas de aceptación

1. **Forma de baliza:** el texto debe empezar como `U,…`, `OBC,…`, `EPS,…` o `SOL,…`. Si las dos primeras configuraciones no la tienen, no se prueban las demás.
2. **Acuerdo campo a campo** (`acordar`): un campo se conserva mientras coincidan al menos 3 de 5 lecturas. La confianza **nunca sube** hacia el final del mensaje.
3. **Control con indicativo falso:** se repite la búsqueda de cabecera con `{{c:kostka_debil.INDICATIVO_FALSO}}`. El real debe ganar por un factor de {{c:kostka_debil.MARGEN_FALSO}}.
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
