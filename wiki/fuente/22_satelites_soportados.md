<!-- grupo: Base de satélites -->
# Satélites y proyectos que la app sabe leer

Esta página reúne, en un solo lugar, **todo lo que la app decodifica o reconoce**, con el módulo que lo hace, lo que necesita y qué tan comprobado está. Los detalles de cada uno están en su página.

| Satélite o señal | Módulo | Señal | Necesita IQ | Qué entrega | Comprobado con | Página |
|---|---|---|---|---|---|---|
| SSTV (ISS y otros) | `sstv.py` | SSTV en audio FM | No | Imágenes y paquete de publicación | Grabaciones reales | [SSTV](06_sstv.md) |
| Balizas CW | `cw.py`, `cwglide.py` | Telegrafía en audio | No | Texto, deriva del tono | Grabaciones reales | [CW](07_cw.md) |
| Melodías de baliza | `melodia.py` | Notas en FM | Mejor con IQ | Secuencia de notas, audio limpio | Una melodía real | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| KOSTKA | `kostka*.py` | CW, 9600 baudios (señal débil) e imagen SSDV | Sí | Imagen SSDV con CRC32; balizas débiles **sin CRC verificado** | Un pase | [KOSTKA](09_kostka.md) |
| Meteor-M N2-4 y N2-3 | `lrpt.py` | LRPT OQPSK 72k/80k, 137 MHz | I/Q ancha (140 kHz o más) | Imagen por canales y compuesta; solo lo que pasa Reed-Solomon | Un pase de N2-4 (72k) | [Satélites soportados](22_satelites_soportados.md) |
| AO-73 (FUNcube-1) | `funcube.py` | BPSK 1200 | Sí | Tramas con CRC, mensaje y órbita | Un pase | [AO-73](11_ao73.md) |
| T.MicroSat-1 y 2 | `tmicrosat.py` | AX.25 9600 | Sí | Tramas con CRC; melodía en el 2 | Un pase de cada uno | [T.MicroSat](12_tmicrosat1.md) |
| OptiSat | `optisat.py` | GMSK 4800 AX.25 | Sí | Tramas con CRC | Un pase | [T.MicroSat](12_tmicrosat1.md) |
| CubeBel-2 | `cubebel.py` | FSK 9600, AX.25 G3RUH | Sí | Balizas con CRC (a veces tras corregir 1 o 2 bits, marcadas así) y telemetría con los campos de cubebel2.ksy | 1 grabación real | [Satélites soportados](22_satelites_soportados.md) |
| Out of the Box | `ootb.py` | GMSK 9600, trama EnduroSat; melodía en FM | Sí | Paquetes con CRC (contenido sin documentar) y fragmentos de la «Oda a la alegría» | 1 grabación real | [Satélites soportados](22_satelites_soportados.md) |
| RTU MIREA1 y Geoscan 1 a 6 | `geoscan.py`, `geoscan_tm.py`, `perfiles.py` | GFSK 9600, trama Geoscan | Sí | Paquetes con CRC y telemetría con los campos de geoscan.ksy | Grabaciones reales de Geoscan-2, 4, 5 y 6 | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| Luča-1 (RS90S), RS95S, UMKA-1, RS57S, RS58S, RS38S, RS27S y RS18S | `usp.py`, `usp_deframe.py` | GMSK 9600, trama USP | Sí | Telemetría con Viterbi y Reed-Solomon | Grabaciones reales de RS90S, UmKA-1, RS57S y RS58S | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| SO-127 (HADES-SA) | `so127.py`, `so127_tm.py`, `so127_voz.py` | FSK 800 baudios: SSDV, telemetría, CODEC2 | Sí | Imagen con CRC32 y telemetría con CRC-16; voz sin comprobación | Dos pases | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| UNNE-1B y HADES-L | `hades.py`, `so127.py` | FSK 200 y 800 baudios: telemetría y voz | Sí | Telemetría con CRC-16 (campos de UNNE-1B traducidos; HADES-L en hex); voz sin comprobación | UNNE-1B: un pase; HADES-L: solo señal sintética | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| Repetidor FM (ISS y otros) | `voz_fm.py` | Voz FM | Sí | Solo las voces, sin ruido, y lista de intervenciones | Un pase de la ISS | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| MARINA | `marina.py` | Baliza en Morse y AX.25 9600 | Sí | Baliza leída dos veces igual, telemetría con CRC (campos de marina.ksy) imagen armada con los fragmentos de varios pases y publicación de sus mensajes de texto | Un pase | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| UVSQ-SAT NG | `uvsq.py` | BPSK 9600, AX.25 | Sí | Tramas con CRC | Un pase | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| ARICA-2 | `arica2.py` | CW desde la IQ | Sí | Indicativo y telemetría (sin suma de comprobación) | Un pase | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| Cualquier satélite FSK, GFSK, GMSK o AFSK hasta 9600 con perfil | `iq_generico.py`, `perfiles.py` | AX.25, Geoscan, AX100, etc. | Sí | Tramas con CRC o Reed-Solomon, CSV y KISS; ARICA-2, CANVAS, INHA-RoSAT, SPIRONE, FRAMSAT-1, KOSEN-1 y NIGHTJAR con perfiles propios | Solo señal sintética; en grabaciones reales no inventó tramas | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| FO-126 (OrigamiSat-2) | `origami.py` | CW desde la IQ | Sí | Hora interna coherente (sin suma de comprobación) | Un pase | [Melodías, FM y digital](08_melodias_fm_digital.md) |
| CAS-2T | `camsat.py` | CW desde la IQ | Sí | Repetición entre transmisiones (sin suma de comprobación) | Un pase | [Melodías, FM y digital](08_melodias_fm_digital.md) |

## Meteor: imagen de la Tierra (LRPT)

1. Graba la **banda base** (I/Q) centrada en 137,900 o 137,100 MHz, a 140 000 muestras por segundo o más.
2. Carga el WAV. Si el nombre trae el satélite y la sintonía (`METEOR-M2-4_..._137900kHz_160ksps.wav`), se rellenan solos.
3. La app demodula, corrige errores y arma la imagen; tarda varios minutos.

Las franjas negras son tramos que no llegaron con suficiente señal: no se rellenan. Para tener menos, usa una antena de polarización circular para 137 MHz (V-dipolo, QFH o turnstile) en lugar de una Yagi de otra banda, y evita ruido de USB cerca del receptor. No se ha probado con LRPT entrelazado (80k).

## Out of the Box: paquetes y melodía

La app mide sola a qué distancia de 402,360 MHz llega la portadora (en la grabación probada, unos 2,8 kHz por debajo), así que no hace falta ajustar la sintonía para analizar. Los paquetes se demodulan en coherente y solo cuentan si el CRC cuadra; si hizo falta cambiar un símbolo dudoso se marca, y además deben empezar con la cabecera conocida del satélite. El contenido de los paquetes no está documentado. Entre ráfagas el satélite puede tocar la «Oda a la alegría»: la app reconoce el fragmento aunque sea corto, siempre que las notas sean exactas.

## Señal débil: segundo lector y avisos

- **AX.25 G3RUH a 4800 y 9600** (perfil de gr_satellites): además del lector normal, `gmsk_coherente.py` demodula de forma coherente. En señales de prueba con índice de modulación 0,5 leyó ráfagas unos 5 dB más débiles. Solo acepta CRC correcto con indicativos legibles y no cambia bits. Con índice 0,6 no lee nada: ahí queda el lector normal. **Todavía no ha sacado tramas de una grabación real.**
- **Señal identificada, sin paquetes:** si la cabecera AX.25 se lee en dos ráfagas distintas pero ningún CRC cierra, la app lo dice. No es un paquete recibido.
- **SO-127, señal oída:** si no sale ningún paquete pero hay dos tonos a 1600 Hz con reloj de 800 baudios, la app lo dice. Tampoco cuenta como datos recibidos.

## Reglas comunes

- Un paquete o trama solo se da por bueno si **su comprobación de errores cierra** (CRC, o Reed-Solomon en USP). Lo que no la pasa se informa aparte como «sin verificar».
- Los decodificadores de datos necesitan la **grabación IQ de 48 kHz** del SDR. El audio solo no basta; la app lo avisa.
- Muchos decodificadores se probaron con **muy pocas grabaciones reales** (la columna «Comprobado con» dice cuántas). Otra grabación puede rendir distinto: ver [Pruebas y límites](20_pruebas_limites.md).
- Para comprobar que no inventa nada, cada uno se corrió también sobre grabaciones de otros satélites y sobre ruido: debe dar cero.
- Los CSV, KISS y paquetes crudos son **privados**: se comparten solo con el operador del satélite. La publicación de datos no muestra elevación, distancia ni datos en hex ([Publicaciones](14_publicaciones_ficha.md)).

## Cómo se decide qué módulo corre

`analyze.analizar` reconoce el satélite por su número NORAD o por su nombre (por ejemplo `usp.es_usp`, `geoscan.es_geoscan`, `so127.es_so127`). Si lo reconoce y hay IQ, llama al módulo de ese satélite; el resultado se guarda dentro de la captura y alimenta el veredicto, la pantalla, el resumen, el informe y el correo. Para añadir uno nuevo, sigue [Cómo ampliar](21_extender_glosario.md).
