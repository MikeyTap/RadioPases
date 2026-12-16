<!-- grupo: Antenas -->
# Yagi UHF de 5 elementos para perfil metálico (437,6 MHz)

Yagi de recepción de 46 cm de largo, pensada para montarla sobre un perfil cuadrado de aluminio de 50 cm. Alimentación directa a 50 Ω. Diseño simulado con un programa propio, **sin medir en una antena construida**. [PDF para imprimir](anexos/pdf/Yagi-UHF-5-perfil-metalico.pdf).

| Ganancia | Frente/atrás | Ancho de haz E / H | Impedancia | Banda calculada |
|---|---|---|---|---|
| 10,6 dBi | unos 20 dB | 48° / 60° | unos 19 Ω (ROE 2,6) | 435–440 MHz |

![Plano general](anexos/img/Yagi-UHF-5-perfil-metalico_p1.png)

## Medidas (mm)

Varilla de aluminio, cobre o latón de **5 mm**. Las marcas se miden desde un extremo del perfil, siempre desde el mismo.

| Elemento | Marca | Largo total | Cada lado | Separación |
|---|---|---|---|---|
| R (reflector) | 20 | 343 | 171,5 | — |
| DE (dipolo) | 125 | 318 | 159 (cada mitad mide 154) | 105 |
| D1 | 226 | 296 | 148 | 101 |
| D2 | 341 | 296 | 148 | 115 |
| D3 | 480 | 296 | 148 | 139 |

Quedan 20 mm libres en cada punta del perfil. Los tres directores miden lo mismo.

## Dipolo y balun

- Dos varillas de 154 mm en un taco de plástico (PVC o ABS) atornillado al perfil, con 10 mm de hueco entre ellas: 318 mm de punta a punta.
- Malla del coaxial a una mitad y conductor central a la otra.
- Un choque junto al dipolo: 5 o 6 vueltas del coaxial en un aro de unos 10 cm, o varias ferritas.
- El dipolo puede quedar de 1 a 3 cm por encima del plano de los demás elementos; con 30 mm el cálculo da la misma ganancia y 1 dB menos de frente/atrás.

## Montaje

1. Marca 20, 125, 226, 341 y 480 mm en la línea central de una cara.
2. Perfora de lado a lado con broca de 5,5 mm en 20, 226, 341 y 480 mm (taladro de columna o una guía, para que los agujeros queden alineados). En 125 mm va el taco, no un agujero.
3. Corta las varillas con ±1 mm de error, lima las puntas y marca el centro de cada una.
4. Pasa el reflector y los directores centrados y fíjalos con un punto de epoxi.
5. Atornilla el taco en 125 mm y fija las dos mitades del dipolo con 10 mm de hueco.
6. Suelda el coaxial y llévalo por detrás, hacia la cola, con el choque.
7. Comprueba con escuadra que los elementos son perpendiculares al perfil y paralelos entre sí.

Lista de corte: 1 de 343 mm, 2 de 154 mm y 3 de 296 mm (1 539 mm de varilla en total).

![Lista de corte, dipolo y montaje](anexos/img/Yagi-UHF-5-perfil-metalico_p2.png)

## Rendimiento simulado

| MHz | 435 | 436 | 437,6 | 439 | 440 |
|---|---|---|---|---|---|
| Ganancia (dBi) | 10,4 | 10,5 | 10,6 | 10,6 | 10,7 |
| Frente/atrás (dB) | 22,4 | 21,7 | 19,8 | 18,0 | 16,8 |
| Impedancia (Ω) | 21 − j4 | 20 − j2 | 19 + j3 | 18 + j6 | 17 + j9 |

## Cuánto error aguanta

| Cambio | Ganancia | Frente/atrás |
|---|---|---|
| Medidas exactas | 10,6 dBi | 19,9 dB |
| Todos los elementos 4 mm más cortos | 10,4 | 20,5 |
| Todos 4 mm más largos | 10,7 | 13,9 |
| Cada largo ±1,5 mm y cada posición ±3 mm, al azar | 10,5 a 10,7 | 17,5 a 23,1 |

Pasarse de largo cuesta más frente/atrás que quedarse corto. Si dudas, corta corto y lima.

## Límites: léelos antes de construirla

- **Es un cálculo, no una medición.** El simulador es propio (método de los momentos en Python), no NEC-2 como el de las otras antenas de esta sección. Con pocos segmentos el simulador se desplaza varios milímetros; las cifras de esta página se calcularon con 96 segmentos y se comprobaron con 128. Entre ambos, el frente/atrás cambia de 19,9 a 18,1 dB.
- **El perfil metálico no está en el cálculo.** Es la mayor incógnita: un perfil que atraviesa los elementos modifica sus largos efectivos en pocos milímetros. Las medidas tolerantes de arriba cubren correcciones de ese tamaño, pero no es una medición. Compara con la [yagi de 10 elementos](27_antena_yagi10.md), que advierte lo mismo para boom metálico.
- **Impedancia de unos 19 Ω.** Conectada a 50 Ω pierde cerca de 1 dB por desadaptación. Sirve para recibir; no la uses para transmitir.
- **Polarización lineal.** Si el satélite gira, la señal puede caer varios decibelios en segundos y ninguna yagi lineal lo evita. Gira la antena sobre su eje durante los pases largos, entre una imagen y otra. Si necesitas polarización circular, mira la [hélice](28_antena_helice.md).
- **Frente a Colibrí 5.** Esta yagi rinde parecido a la [Colibrí 5](26_antena_colibri5.md) (10,6 contra 10,7 dBi) y cubre menos bandas. Úsala si quieres aprovechar un perfil metálico rígido.

## Comprobarla

- Con un NanoVNA, a 437,6 MHz debería verse una impedancia de unos 19 Ω con poca reactancia.
- Sin instrumentos: compara la señal de un transmisor terrestre fijo en UHF con esta antena y con otra conocida, en el mismo lugar y con la misma ganancia.

## Repetir los cálculos

Los programas están en la carpeta antenas/yagi_uhf_5_perfil del repositorio: el simulador, el script que repite todas las tablas de esta página, el generador del plano y una explicación técnica más larga (cómo se ajustó el diseño, qué falló en los primeros intentos y las cifras de convergencia).
