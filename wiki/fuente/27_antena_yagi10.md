<!-- grupo: Antenas -->
# Yagi UHF de 10 elementos (435–438 MHz)

Boom de 1,55 m, alimentación directa a 50 Ω. Diseño simulado en NEC-2 (espaciado tipo DL6WU). [PDF para imprimir](anexos/pdf/Yagi-UHF-10-elementos.pdf).

| Ganancia | Frente/atrás | Ancho de haz E / H | ROE 435–438 MHz | Peso |
|---|---|---|---|---|
| 14,0 dBi | 22 dB | 36° / 40° | 1,12 o menos | unos 600 g |

## Medidas (mm)

Varilla de aluminio de 4 mm. Boom **no conductor** (PVC o madera).

| Elemento | Largo total | Posición desde atrás | Separación |
|---|---|---|---|
| R (reflector) | 330,5 | 40 | — |
| DE (dipolo) | 322,5 | 171 | 131 |
| D1 | 304,0 | 223 | 52 |
| D2 | 300,0 | 347 | 124 |
| D3 | 296,5 | 495 | 148 |
| D4 | 292,5 | 667 | 172 |
| D5 | 289,0 | 860 | 193 |
| D6 | 286,0 | 1066 | 206 |
| D7 | 283,0 | 1283 | 217 |
| D8 | 280,0 | 1511 | 228 |

![Plano general](anexos/img/Yagi-UHF-10-elementos_p2.png)

## Dipolo y balun

- Dos varillas de 156,25 mm (deja 1–2 mm de más) en una caja estanca, con 10 mm de hueco: 322,5 mm de punta a punta.
- Vivo del coaxial a una mitad y malla a la otra, con menos de 10 mm de cable sin malla.
- 6 a 8 ferritas (mezcla 43 o 61) a la salida de la caja. Alternativa: manguito de cuarto de onda de 172 mm.

![Dipolo, balun y montaje](anexos/img/Yagi-UHF-10-elementos_p3.png)

## Otros diámetros de varilla

| Varilla | Corrección a todos los largos |
|---|---|
| 3 mm | +3 mm |
| 4 mm | 0 |
| 4,76 mm (3/16") | −2 mm |
| 6,35 mm (1/4") | No recomendada: habría que recalcular |

> Con boom metálico y elementos en contacto con él, todas las medidas cambian.

## Materiales

| Cantidad | Material |
|---|---|
| unos 3,1 m | Varilla de aluminio de 4 mm |
| 1,6 m | Tubo PVC de 3/4" o listón de madera de 20 × 20 mm |
| 1 | Caja estanca de unos 50 × 50 mm |
| 1–2 m | Coaxial RG-8X o LMR-240 (el RG-58 pierde unos 0,4 dB por metro) |
| 1 | Conector SMA o el de tu radio |
| 6–8 | Ferritas mezcla 43 o 61 |
| — | Epoxi o silicona neutra y tornillos M3 inoxidables |
| 1 | Mango, en el centro de gravedad (unos 0,7 m desde atrás) |

## Montaje y ajuste

1. Marca las 10 posiciones midiendo siempre desde el mismo cero.
2. Taladra agujeros de 4,2 mm, paralelos y centrados.
3. Corta los elementos con ±1 mm y marca su centro.
4. Móntalos centrados y fíjalos con epoxi.
5. Instala la caja del dipolo a 171 mm, el coaxial y las ferritas.
6. Opcional, con NanoVNA: si el mínimo de ROE cae por debajo de 436 MHz, acorta el dipolo 0,5 mm por lado cada vez.
7. Sella la caja y el conector.

## Rendimiento simulado

| MHz | 433 | 435 | 436,5 | 438 | 440 |
|---|---|---|---|---|---|
| Ganancia (dBi) | 13,9 | 14,0 | 14,0 | 14,0 | 14,0 |
| Frente/atrás (dB) | 21 | 22 | 22 | 23 | 19 |
| ROE | 1,27 | 1,12 | 1,03 | 1,12 | 1,29 |

![Diagramas y comparación por número de elementos](anexos/img/Yagi-UHF-10-elementos_p4.png)

Para usar siempre a pulso en pases rápidos, una versión de 7 elementos (unos 12,2 dBi y 0,82 m) cansa menos. Durante el pase, gira la antena sobre su eje para buscar la señal más fuerte.
