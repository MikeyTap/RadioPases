<!-- grupo: Antenas -->
# ALCOTÁN 7 · Yagi UHF de mano (400–440 MHz)

Siete elementos de **cinta métrica de 22 mm** sobre un boom de madera, para llevar en la mano. Un solo juego de medidas cubre 400–402 MHz y 435–438 MHz. [PDF de construcción](anexos/pdf/ALCOTAN-7.pdf).

| | 401 MHz | 437 MHz |
|---|---|---|
| Ganancia simulada, sin pérdidas | 10,8 dBi | 12,1 dBi |
| Ganancia esperada con pérdidas | unos 10 dBi | unos 11 dBi |
| ROE medida con NanoVNA | 1,58 | 1,63 |

> **Usa las cifras de esta página.** El PDF anuncia 13,5 dBi y ROE ≤ 1,37: una segunda simulación independiente y la medición no lo confirman. Las medidas de construcción del PDF sí son correctas.

## Medidas (mm)

| Elemento | Largo total | Centro desde el extremo trasero | Separación |
|---|---|---|---|
| R (reflector) | 362,0 | 40 | — |
| DE (dipolo) | 372,5 (2 mitades de 181,25 y hueco de 10) | 141 | 101 |
| D1 | 302,0 | 173 | 32 |
| D2 | 292,0 | 293 | 120 |
| D3 | 282,0 | 480 | 187 |
| D4 | 286,5 | 695 | 215 |
| D5 | 266,5 | 884 | 189 |

- Boom de madera de 20 × 20 × 925 mm. Cinta necesaria: unos 2,2 m.
- RG58 de 0,6 a 0,8 m directo al dipolo, con 4 a 6 ferritas junto a la alimentación.
- D1 es el que fija la impedancia: respeta su separación de 32 mm.

## Medición y simulación

![ROE medida y simulada, y ganancia](anexos/img/ALCOTAN-7_roe_ganancia.png)

En la antena construida la ROE está entre 1,32 (427 MHz) y 1,72 (440 MHz) en toda la banda de 400–440 MHz. La pérdida por desadaptación es menor de 0,3 dB. La simulación no reproduce la forma exacta de la curva medida: **vale la medición**. La ganancia solo está simulada, no medida en el aire.

## Archivos

En `antenas/alcotan7/`: el modelo `ALCOTAN-7.nec` y la medición `medicion_nanovna.s1p`.
