# Yagi UHF de 5 elementos para un perfil metálico de 50 cm

Antena de recepción para 437,6 MHz (por ejemplo UmKA-1, 437,625 MHz). Se calculó para aprovechar un perfil cuadrado de aluminio de 50 cm como soporte. **Es un diseño simulado, no medido.**

La guía de construcción y el plano para imprimir están en el wiki: [Yagi UHF de 5 elementos para perfil metálico](../../wiki/md/28b_antena_yagi5_perfil.md). Este documento explica cómo se calculó y qué tan seguro es.

## Medidas

Varilla de 5 mm. Marcas desde un extremo del perfil, siempre desde el mismo.

| Elemento | Marca (mm) | Largo total (mm) | Cada lado (mm) |
|---|---|---|---|
| Reflector | 20 | 343 | 171,5 |
| Excitado (dipolo, hueco central de 10) | 125 | 318 | 159 (cada mitad mide 154) |
| Director 1 | 226 | 296 | 148 |
| Director 2 | 341 | 296 | 148 |
| Director 3 | 480 | 296 | 148 |

## Resultado calculado (437,6 MHz, 96 segmentos por elemento)

- Ganancia máxima: 10,6 dBi (sin pérdidas óhmicas).
- Frente/atrás: unos 20 dB (18 dB con 128 segmentos).
- Ancho de haz a −3 dB: unos 48° en el plano de los elementos y unos 60° en el perpendicular.
- Impedancia de entrada: unos 19 Ω. Conectada a 50 Ω directamente, la ROE es 2,6 y se pierde cerca de 1 dB. Sirve para recibir; no está pensada para transmitir.
- De 435 a 440 MHz la ganancia queda entre 10,4 y 10,7 dBi.

## Cómo se calculó

1. **Simulador propio** ([simulador_yagi.py](simulador_yagi.py)): método de los momentos en Python con numpy, para varillas delgadas paralelas en espacio libre. No es NEC-2 (los otros planos del wiki se hicieron con NEC-2), así que las cifras de esta antena y las de las otras no son del todo comparables.
2. **Punto de partida**: una yagi de 5 elementos de forma clásica (reflector algo más largo que el dipolo, tres directores que acortan) repartida en 46 cm, para dejar 2 cm libres en cada punta del perfil de 50.
3. **Ajuste**: se buscó con el método de Nelder-Mead el máximo de ganancia con buena relación frente/atrás y una impedancia razonable, con los largos y las separaciones acotados a rangos realistas y los directores obligados a no crecer hacia adelante.
4. **Redondeo a milímetros** y comprobación de que el resultado no depende de ese redondeo.

### Lo que salió mal antes (y por qué importa)

Las primeras optimizaciones se hicieron con pocos segmentos por elemento para ir rápido. Con 32 o 48 segmentos el simulador está desplazado varios milímetros (ver la tabla siguiente) y el optimizador explotó ese error: salió una antena de 10,3 dBi que, al calcularla con más segmentos, bajaba a 9,1 dBi con solo 8 dB de relación frente/atrás. Se descartó y se repitió el ajuste con 96 segmentos. El diseño final **no sale de un resultado impreciso**, pero conviene saber que el simulador necesita 96 segmentos o más.

| Segmentos por elemento | Largo de resonancia de un dipolo de 5 mm a 437,6 MHz |
|---|---|
| 56 | 326,5 mm |
| 72 | 322,6 mm |
| 96 | 320,8 mm |
| 128 | 320,7 mm |

Entre 96 y 128 segmentos el diseño final cambia: ganancia ±0,3 dBi, frente/atrás de 19,9 a 18,1 dB y la reactancia de entrada de +2 a +6 Ω. Es el orden de incertidumbre numérica del cálculo.

## Tolerancias

Todo calculado con 96 segmentos.

| Cambio | Ganancia | Frente/atrás |
|---|---|---|
| Diseño nominal | 10,6 dBi | 19,9 dB |
| Todos los elementos 2 mm más cortos | 10,5 | 22,6 |
| Todos 4 mm más cortos | 10,4 | 20,5 |
| Todos 6 mm más cortos | 10,2 | 18,5 |
| Todos 2 mm más largos | 10,6 | 16,7 |
| Todos 4 mm más largos | 10,7 | 13,9 |
| Todos 6 mm más largos | 10,6 | 11,4 |
| Cada elemento ±1,5 mm y cada posición ±3 mm al azar (20 muestras) | de 10,5 a 10,7 | de 17,5 a 23,1 |

Un error en un sentido es más tolerable que en el otro: pasarse de largo cuesta más relación frente/atrás que quedarse corto. Si dudas, corta un poco corto y lima.

El elemento excitado puede ir sobre un taco de plástico, de 1 a 3 cm por encima del plano de los demás elementos: con 30 mm de desplazamiento la ganancia no cambia y el frente/atrás baja de 19,9 a 18,8 dB.

## Lo que NO está calculado

- **El perfil metálico.** Es la mayor incógnita. El simulador es de espacio libre. Un perfil de aluminio que atraviesa los elementos cambia sus largos efectivos en unos pocos milímetros y puede deformar el haz; el signo y el tamaño exactos de la corrección dependen del ancho del perfil y no se han calculado. La tolerancia de arriba (de −6 a +4 mm sin perder más de 0,4 dBi) cubre correcciones de ese tamaño, pero no es una medición. Si puedes, comprueba la antena construida con un analizador de antenas.
- El cable coaxial, el soporte y la mano de quien la sujeta.
- Las pérdidas del aluminio y de las uniones.
- El diámetro de la varilla: otros diámetros desplazan los largos en un milímetro o dos por cada milímetro de diferencia, sin recalcular.

## Lo que esta antena no arregla

Es de **polarización lineal**. Si el satélite gira o cambia de orientación, la señal puede desvanecerse varios decibelios en segundos por polarización cruzada, y ninguna yagi lineal lo evita. Esta antena rinde parecido a la de 5 elementos «Colibrí 5» del wiki; se justifica si quieres aprovechar un perfil metálico y un soporte rígido, no si buscas más señal.

## Cómo repetir los cálculos

Con el Python de radioconda, desde la raíz del repositorio:

```
python -B antenas/yagi_uhf_5_perfil/verificar_diseno.py rapido
python -B antenas/yagi_uhf_5_perfil/verificar_diseno.py
python -B antenas/yagi_uhf_5_perfil/generar_plano.py
```

- `verificar_diseno.py rapido` tarda un minuto y repite la convergencia y el diseño base; sin argumentos repite todas las tablas de este documento (tarda varios minutos).
- `generar_plano.py` redibuja el PDF y las dos imágenes del wiki.

## Cómo comprobarla ya construida

- **Con analizador de antenas (NanoVNA):** a 437,6 MHz debería verse una impedancia cercana a 19 Ω con poca reactancia. Si la resonancia queda lejos, mide cuánto y dime en un reporte (ver [CONTRIBUTING](../../CONTRIBUTING.md)): sirve para calibrar el efecto del perfil.
- **Sin instrumentos:** compara la señal de un transmisor terrestre en UHF, fijo, con esta antena y con otra conocida, en el mismo sitio y con la misma ganancia del receptor.
