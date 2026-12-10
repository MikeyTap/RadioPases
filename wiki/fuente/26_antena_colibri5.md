<!-- grupo: Antenas -->
# Colibrí 5: Yagi UHF de doble banda

Cinco elementos para 400–402 y 435–438 MHz. Diseño simulado en NEC-2. [PDF para imprimir](anexos/pdf/Colibri-5.pdf) (Carta horizontal al 100 %).

| 435–438 MHz | 400–402 MHz | ROE simulada | Peso | Armada |
|---|---|---|---|---|
| 10,7 dBi | 9,4 dBi | 1,3 o menos | unos 210 g | 58 × 36 cm |

## Medidas (mm)

Elementos de aluminio macizo de 4 mm. Las posiciones se miden **siempre desde el extremo trasero** del boom.

| Pieza | Largo total | Cada lado | Posición | Separación |
|---|---|---|---|---|
| R (reflector) | 358,0 | 179,0 | 40 | — |
| DE (dipolo) | 345,0 | 172,5 | 137 | 97 |
| D1 | 313,0 | 156,5 | 191 | 54 |
| D2 | 303,5 | 151,75 | 371 | 180 |
| D3 | 302,0 | 151,0 | 540 | 169 |

El dipolo lleva un hueco de 10 mm en el centro. Boom de 580 mm, de madera, PVC o fibra: **nunca metálico**. D1 y D2 son las piezas críticas: corta con ±0,5 mm y, si dudas, un poco corto, nunca largo.

![Plano general](anexos/img/Colibri-5_p1.png)

## Si tu varilla es de otro grosor (largo total, mm)

| Pieza | 3,2 mm | 4,0 mm | 4,76 mm |
|---|---|---|---|
| R | 360,5 | 358,0 | 356,0 |
| DE | 347,5 | 345,0 | 343,0 |
| D1 | 315,5 | 313,0 | 311,0 |
| D2 | 306,0 | 303,5 | 301,5 |
| D3 | 304,5 | 302,0 | 300,0 |

Las posiciones no cambian. Con varilla de 6 mm resta 5 mm a cada largo.

## Materiales

| Cantidad | Material |
|---|---|
| 2 m | Varilla de aluminio maciza de 4 mm |
| 1 | Listón de madera seca de 15 × 20 mm, 600 mm |
| 8 | O-rings de goma de 3,5 mm de diámetro interior |
| 1 | Caja plástica de unos 45 × 45 × 20 mm |
| 2 | Bornes de regleta (6–10 mm²) |
| 1,2 m | Coaxial de 50 Ω (RG-58 o RG-8X) |
| 1 | Conector SMA hembra para ese coaxial |
| 2–3 | Ferritas de clip, mezcla 43 o 61 |
| 1 | Mango: listón de 20 × 30 mm o palo de 22 mm, 150 mm |
| 2 + 2 | Tornillos para madera de 3,5 × 40 y 3 × 12 mm |
| 4 | Bridas pequeñas |
| — | Silicona o pegamento caliente; barniz opcional |

Herramientas: sierra para metal y lima, taladro con brocas de 2 y 4 mm, calibrador o regla metálica, escuadra, destornillador, cautín y pelacables.

## Montaje

1. Corta el boom a 580 mm y marca 40, 137, 191, 371 y 540 mm.
2. Taladra el costado en 40, 191, 371 y 540 mm, a 5 mm del borde superior. En 137 mm no: ahí va la caja.
3. Corta R, D1, D2 y D3 a su medida y dos mitades de 170 mm para el dipolo. Redondea las puntas (sin capuchones).
4. Pasa los elementos, céntralos y pon un O-ring a cada lado.
5. Arma la caja del dipolo con 10 mm de hueco, conecta vivo y malla y recorta hasta 345,0 mm de punta a punta.
6. Pon las ferritas a la salida de la caja y lleva el cable por debajo del boom.
7. Atornilla el mango en el punto de equilibrio (unos 245 mm). Sujétalo con el antebrazo alineado con el boom.

![Detalles de construcción](anexos/img/Colibri-5_p3.png)

## Comprobación con NanoVNA

Calibra en el extremo del coaxial y apunta al cielo, a más de 1 m de paredes y metal.

| MHz | 400 | 401 | 402 | 435 | 437 | 438 | 440 |
|---|---|---|---|---|---|---|---|
| ROE simulada | 1,19 | 1,15 | 1,13 | 1,29 | 1,02 | 1,18 | 1,99 |

Tu antena debería dar 1,5 o menos entre 400–402 y 435–438 MHz. Si no, casi siempre es D1 o D2 demasiado largo. En 440 MHz es normal que suba.

![Vista lateral y comprobación](anexos/img/Colibri-5_p4.png)
