<!-- grupo: Antenas -->
# Antenas

Seis planos para construir antenas. Cada uno tiene una página para leer en pantalla y su PDF para imprimir.

| Antena | Para qué | PDF |
|---|---|---|
| [Colibrí 5](26_antena_colibri5.md) | Yagi de 5 elementos, ligera, para 400–402 y 435–438 MHz | [descargar](anexos/pdf/Colibri-5.pdf) |
| [Yagi de 10 elementos](27_antena_yagi10.md) | Más ganancia para 435–438 MHz | [descargar](anexos/pdf/Yagi-UHF-10-elementos.pdf) |
| [Hélice circular](28_antena_helice.md) | Polarización circular derecha, de 250 a 470 MHz | [descargar](anexos/pdf/Helice-RHCP-250-470.pdf) |
| [Yagi de 5 elementos para perfil metálico](28b_antena_yagi5_perfil.md) | Yagi de 46 cm sobre un perfil de aluminio de 50 cm, para 437,6 MHz | [descargar](anexos/pdf/Yagi-UHF-5-perfil-metalico.pdf) |
| [ALCOTÁN 7](28c_antena_alcotan7.md) | Yagi de mano de cinta métrica, para 400–440 MHz (12,1 dBi a 437 MHz, construida y medida) | [descargar](anexos/pdf/ALCOTAN-7.pdf) |
| [Prototipo 2](28d_antena_prototipo2.md) | Dipolos cruzados con reflector, sin verificar | [descargar](anexos/pdf/Prototipo-2-cruzada.pdf) |

## Más antenas en el repositorio Libros

| Antena | Para qué |
|---|---|
| [Moxon-Yagi bibanda](https://github.com/MikeyTap/Libros/blob/main/antenas/moxon-yagi-bibanda.md) | 2 m y 70 cm con un cable (diseño de CE4IEY) |
| [Log periódica bibanda (tipo Elk)](https://github.com/MikeyTap/Libros/blob/main/antenas/log-periodica-bibanda.md) | 2 m y 70 cm con un cable (medidas de PS8BR/PT2VM) |
| [Dos Yagis cruzadas VHF/UHF](https://github.com/MikeyTap/Libros/blob/main/antenas/yagi-cruzada-satelite.md) | 2 m y 70 cm con dos cables (diseño de Norman Radio Workshop) |
| [Yagi compacta Meteor, 4 elementos](https://github.com/MikeyTap/Libros/blob/main/antenas/meteor-yagi-4.md) | Imágenes Meteor en 137 MHz |
| [Yagi cruzada Meteor, 3 elementos](https://github.com/MikeyTap/Libros/blob/main/antenas/meteor-cruzada-3.md) | Meteor con polarización circular derecha |

Las tres bibanda tienen cifras calculadas, no medidas sobre antenas construidas.

## ¿Qué antena construyo?

| | Colibrí 5 | Yagi 10 | Hélice 5 vueltas | Yagi 5 en perfil |
|---|---|---|---|---|
| Bandas | 400–402 y 435–438 MHz | 435–438 MHz | 250–470 MHz | 435–440 MHz |
| Ganancia simulada | 10,7 dBi (435) · 9,4 dBi (400) | 14,0 dBi | 7,7 a 13,2 dBic | 10,6 dBi |
| Polarización | Lineal | Lineal | Circular derecha | Lineal |
| Tamaño | 58 × 36 cm | 155 cm de largo | 123 cm de largo y placa de 70 × 70 cm | 46 cm de largo, sobre perfil de 50 cm |
| Peso | unos 210 g | unos 600 g | no indicado | depende del perfil |
| Dificultad | La más sencilla | Media | La más laboriosa | Sencilla, con taladro |
| Para | Llevar en la mano | Pases débiles, mejor con trípode | Varias bandas sin girar la antena | Aprovechar un perfil metálico rígido |

ALCOTÁN 7 y el prototipo 2 no están en la tabla comparativa: la primera tiene sus cifras en su página y el segundo no tiene cifras.

> **Son diseños simulados** (ALCOTÁN 7 además tiene la ROE medida). Tres con NEC-2 y la yagi de 5 elementos para perfil metálico con un simulador propio, que no incluye el perfil. Las cifras de ganancia y ROE salen del cálculo, no de medidas sobre antenas construidas. Comprueba la tuya con un NanoVNA.

La hélice se mide en dBic (referencia circular): con una señal de polarización lineal rinde unos 3 dB menos que esa cifra. No compares los números de la tabla sin tenerlo en cuenta.
