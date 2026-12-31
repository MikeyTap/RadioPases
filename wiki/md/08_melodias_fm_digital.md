# Melodías, portadoras FM y decodificación digital

En FO-126 y CAS-2T no se buscan melodías: sus balizas son morse y el buscador las tomaba por notas.

## Melodías de baliza (`melodia.py`)

Algunos satélites transmiten secuencias de notas. El módulo las busca, recorta y limpia sin sintetizar nada.

**Detección de melodías**

```mermaid
flowchart TD
  n_a[/"Audio"/]
  n_b["Por cuadro, el pico más destacado entre 280 y 2600 Hz"]
  n_c["Nota: pico sostenido de 0,1 a 2,5 s con la misma altura"]
  n_d["Agrupar notas separadas por 2 s o menos"]
  n_e{"¿Algún grupo cumple como melodía? (14 dB)"}
  n_h["Repetir todo con 10 dB y mínimo 6 notas"]
  n_i{"¿Algún grupo cumple?"}
  n_g(["Melodías con sus notas y la sensibilidad usada"])
  n_f(["Sin melodía"])
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d --> n_e
  n_e -->|"no"| n_h
  n_e -->|"sí"| n_g
  n_h --> n_i
  n_i -->|"sí"| n_g
  n_i -->|"no"| n_f
```

Un grupo cumple cuando tiene al menos 4 notas y 3 alturas distintas, mediana de duración de 0,2 s o más, notas que ocupan al menos la mitad del tiempo y ninguna por encima de 1300 Hz. Si el 75 % o más son graves, los pitidos agudos sueltos se eliminan antes.

`_artefacto` descarta falsas melodías:

| Patrón | Qué suele ser |
|---|---|
| Recorre menos de 4,5 semitonos | Portadora con deriva |
| Con 3 cambios de altura o más, casi todos en la misma dirección: la diferencia entre subidas y bajadas es el 80 % o más del total | Barrido, por ejemplo por corrección Doppler |
| Una sola altura en el 60 % o más (con 6 notas o más) | Portadora que parpadea |
| Con 8 notas o más, al menos 5 (y el 15 %) empiezan en la misma fase de un ciclo de 2 s | Escalones del Doppler por software |

### Melodía débil en el audio demodulado del IQ (v7.4)

La usa solo [T.MicroSat-2](12_tmicrosat1.md). `detectar_iq` mira el audio entre 300 y 900 Hz con ventanas de 0,25 s cada 20 ms. La ventana larga gana sensibilidad frente al detector general, que parte en trozos las notas débiles.

| Paso | Regla |
|---|---|
| Cuadro válido | El pico es al menos 20 veces la mediana de potencia entre 150 y 1400 Hz |
| Nota | Cuadros seguidos (huecos de hasta 0,07 s) a menos de medio semitono, que duran 0,2 s o más |
| Grupo | Notas separadas 2 s o menos |
| Melodía | Al menos 4 notas y 3 alturas, y que `_artefacto` no la descarte |

El umbral se fijó con grabaciones sin melodía (otros satélites y frecuencias vacías), donde no forma grupos. Se calibró con **pocas grabaciones y una sola con melodía**: otra señal podría pedir ajustes. Solo lista los tramos que superan el umbral, así que la melodía real puede ser más larga.

La limpieza (`_limpiar`) aplica un paso banda ajustado a las notas, estima el ruido de cada instante y atenúa lo que no lo supere con claridad (resta espectral con compuerta suave).

## Tu sintonía frente al Doppler (`fm_ventanas.py`)

Sirve para radios FM que no corrigen el Doppler.

- **`ventana_sintonia`:** a partir de la órbita, los tramos de 5 s o más en que el satélite estaba sobre el horizonte y a menos de 5 kHz de tu frecuencia.
- **`episodios`:** en FM, el ruido agudo desaparece cuando llega una señal fuerte. Se buscan tramos de 8 s o más en que la potencia de 4 a 8 kHz cae más de 3 dB bajo su mediana. Si hay un tono fijo entre 300 y 1500 Hz, se informa con sus armónicos.

> Una portadora detectada es una señal presente en el audio. **No demuestra** que venga del satélite. El método no sirve con audio ya filtrado por debajo de 3 kHz, y en ese caso no informa nada si el nivel de referencia es muy bajo.

## RTU MIREA1, Geoscan 1 a 6 y la trama Geoscan (`geoscan.py`)

**Desde v8.5** la lista incluye Geoscan 1 a 6 (NORAD 64880, 64890, 64893, 64892, 64891 y 64879). SatNOGS los lista a 9600 baudios GFSK; la descripción de SatNOGS dice «Geoscan framing», y antes ese texto hacía que la app probara AX.25 y nunca la trama Geoscan. Sus perfiles de `gr_satellites` salen de `perfiles.py` (la versión instalada, 5.8.0, no los trae) y prueban dos desviaciones, 2400 y 4800 Hz, porque la real no está publicada. Además de los tres filtros de abajo, la app **estima el desfase** que queda en la IQ (como en [la decodificación desde la IQ](#decodificación-desde-la-iq-para-cualquier-satélite-iq_genericopy)) y prueba también con él. La baliza de telemetría (`geoscan_tm.py`: 72 bytes, de ellos 56 de campos según geoscan.ksy de satnogs-decoders) se muestra con sus valores tal como llegan; sin el decodificador público no se inventan escalas.

RTU MIREA1 (RS51S, NORAD 61785) transmite en 436,200 MHz paquetes GFSK de 9600 baudios con la trama propia de la plataforma Geoscan. La app los busca **sola**, sin marcar ninguna casilla, y además sigue buscando CW, SSTV y melodías.

1. Con IQ de 48 kS/s: centra la señal usando `receiver.nominal_hz` del `pass.json`. Si la app del SDR ya corrigió el Doppler (`doppler_correction`), no lo vuelve a corregir; si no lo corrigió, lo calcula con la órbita; si no se sabe, prueba las dos cosas.
2. Demodula FM con tres anchos de filtro: 6000, 7500 y 10000 Hz.
3. Pasa cada resultado a `gr_satellites` con el perfil `RTU-MIREA1.yml`: sincronía de 32 bits, aleatorización PN9 y CRC-16. Solo salen tramas que pasan ese CRC.
4. Junta las tramas distintas y guarda CSV y KISS. Las tramas no llevan hora.

Sin IQ prueba el audio, que solo sirve si es audio FM sin filtrar.

**Señal débil** (`geoscan_debil.py`). Después de `gr_satellites`, para los satélites con trama de tamaño conocido (Geoscan 1 a 6) la app busca cada ráfaga corta en la IQ y la demodula por separado, con varias sintonías, tiempos y filtros; si la cabecera coincide, prueba a corregir los bits más dudosos. Con tantos intentos un CRC de 16 bits puede acertar por azar, así que una trama solo se acepta si además su hora de a bordo coincide con la de la grabación (margen de 300 s). Solo sirve para la baliza y el segundo paquete periódico, no para trozos de foto. **Probado con una única grabación real** de Geoscan-2, en la que `gr_satellites` no sacó ninguna trama y este lector recuperó 2.

**Fotos.** Si entre las tramas de 72 bytes llegan trozos de imagen (9 bytes de cabecera, posición de 32 bits múltiplo de 54, 2 bytes que distinguen la imagen, 54 bytes de JPEG y 3 ceros), la app arma el JPEG. Solo lo hace si llegó el primer trozo con la cabecera JPEG. Con IQ, repasa en tramos cortos y con otros filtros los momentos de los trozos que faltan; lo que no pase el CRC no se rellena. El formato se dedujo de un pase real de Geoscan-4 del 19-12-2026 (foto de 640×480, 134 de 134 trozos); no está comprobado con otros satélites de la plataforma.

**Pruebas (solo señal sintética, ninguna grabación real):** con 6 tramas fabricadas según ese formato, ruido y 900 Hz de error de frecuencia, recuperó 6 con señal clara (Eb/N0 de 18 dB), 6 con desviación de 4800 Hz, 4 a 12 dB y 0 a 10 dB. Solo audio a 18 dB: 5. Con puro ruido: 0 tramas. Esto comprueba la cadena frente al formato que define `gr_satellites`, no frente al satélite.

**Foto en camino** (`geoscan_foto.py`). Una foto llega como tandas de tramas seguidas. La app busca los ratos de señal continua y los demodula de forma coherente: el FSK de desviación 4,8 kHz deja dos rayas fijas que dan la fase de referencia. Como las tramas van en orden, la cabecera, la posición y los tres ceros finales se saben de antemano; con ellos y, como mucho, un bit dudoso cambiado, una trama se comprueba con el CRC (las corregidas se cuentan aparte). Si no alcanza para armar la imagen, el veredicto añade «FOTO EN CAMINO (sin armar)», con cuántos trozos se oyeron y cuántos pasan el CRC, y un CSV con todos. Los trozos sin CRC nunca se usan para la imagen.

En el pase de Geoscan-5 del 26-12-2026 hubo tandas de foto más débiles desde el segundo 130 y otra desde el byte cero entre los segundos 398 y 495: las rayas sobresalen mucho en la cascada, pero los datos quedan a unos pocos decibelios del ruido, con cerca de 1 bit errado de cada 100. El satélite la envió una sola vez y la trama no tiene corrección de errores, así que casi todos los trozos quedaron sin comprobar.

**Órbita muy baja.** Si el movimiento medio del TLE llega a 16 vueltas por día, «Próximos pases» avisa de que los horarios pueden fallar y pide actualizar los datos.

> Hasta esta versión, en Windows la app buscaba los perfiles de `gr_satellites` en una carpeta que no existe, así que solo usaba el perfil que ella misma generaba. Ya busca en la carpeta correcta.

## Luča-1 (RS90S), RS95S, UMKA-1 y la trama USP (`usp.py`)

El mismo lector atiende además a RS57S (Monitor-4), RS58S (Monitor-3), RS38S (VIZARD-meteo), RS27S (UTMN2) y RS18S, que SatNOGS lista con trama USP. **Probado con grabación real solo en RS57S** (21-12-2026: 9 tramas, frente a 6 de la ruta genérica). Los sensores de temperatura de la placa de energía se muestran como valores crudos porque la fuente no da su escala.

**Desde v8.5** también UMKA-1 (RS40S, NORAD 57172, 437,625 MHz; 3 tramas USP en su pase del 5-12-2026) y RS95S (QMR-KWT-2, NORAD 67291, 436,950 MHz). Es la misma plataforma USP; SatNOGS lista casi todo lo reciente a 9600. La lectura de 9600 es la de abajo; si no sale nada, corre además la ruta genérica con el perfil `QMR-KWT.yml` de `gr_satellites`, que también cubre 2400. La estructura de telemetría es la general de la plataforma: no se comprobó que encaje con este satélite. Los archivos se llaman `RS95S_*` en lugar de `RS90S_*`.

Luča-1 (RS90S, NORAD 67287) transmite en 437,180 MHz. SatNOGS lista ahí GMSK a 2400 y 9600 baudios con trama USP, y SSTV. La app lee la telemetría **a 9600** sola, sin marcar ninguna casilla, y además sigue buscando SSTV, CW y melodías. **Necesita la IQ de 48 kS/s.** No busca la trama de 2400 baudios.

1. Centra la señal. Si el `pass.json` dice que el SDR no corrigió el Doppler, lo corrige con la órbita; si no lo dice, se queda con la versión en la que las ráfagas puntúan mejor.
2. Busca ráfagas: al elevar la señal al cuadrado, una de 9600 baudios deja dos rayas separadas 9600 Hz. Exige las dos, así una portadora sola no cuenta. Revisa las 40 mejores.
3. Demodula cada una de forma coherente con 360 combinaciones de filtro, reloj, giro, memoria de fase y signo (el doble si hay dos portadoras posibles).
4. El lector USP de `gr_satellites` hace la sincronía, el Viterbi y el Reed-Solomon. Corre en un proceso aparte (`usp_deframe.py`).
5. Separa la telemetría según `sputnixusp.ksy`, de satnogs-decoders, y guarda CSV y KISS.

La telemetría usa la estructura general de la plataforma: no hay un documento propio del satélite. La app muestra los valores tal como llegan y no convierte los que no tienen escala publicada (`t1` a `t4`).

**Pruebas:** con la única grabación real disponible, el buscador puso las 10 ráfagas de ese pase en los 10 primeros puestos y se leyeron 5 tramas. Con el Doppler añadido de nuevo a esa IQ (unos ±10 kHz) salieron las mismas 5. Con las grabaciones de otros tres satélites (KOSTKA, que también usa 9600, OptiSat y AO-73) y con ruido puro: 0 tramas. Tarda alrededor de un minuto. **Falta probarlo con un segundo pase real.**

> El CSV y los datos en hex son privados: compártelos solo con el operador del satélite.

## SO-127 (HADES-SA / SpinnyONE): imagen, telemetría y voz (`so127.py`)

SO-127 (HADES-SA, NORAD 68446, AMSAT-EA) transmite en 436,875 MHz. La app lee desde la IQ el enlace de **FSK a 800 baudios con tonos separados 1600 Hz** (el grave vale 1). **Necesita la IQ de 48 kS/s.** Se reconoce sola, sin marcar nada.

1. Recorre la IQ en ventanas de 4,5 s cada 1,5 s y busca la pareja de tonos.
2. Demodula de dos formas: comparando la energía de cada tono y de forma coherente (cada tono es una portadora continua, así que se sigue su fase).
3. Tras la sincronía `BF35` vienen un byte de largo y otro de tipo y dirección; según el tipo es imagen, telemetría o voz.
4. **Imagen (SSDV):** el paquete se acepta **solo si el CRC32 cierra**, tal cual o tras Reed-Solomon (255,223) con borrados en los bytes menos fiables (`rs_ccsds.py`). Como salen cada 2,71 s, se reintentan todas las posiciones de esa rejilla.
5. **Telemetría (`so127_tm.py`):** solo con CRC-16 correcto, sin cambiar bits. Lee estado, energía, temperaturas e historias de 30 muestras.
6. **Voz (`so127_voz.py`):** paquetes de 0,4 s en CODEC2 700C, decodificados con `c2dec`. No traen suma de comprobación y pueden oírse deformados.

La cuantización de la imagen se supone de calidad máxima: el brillo y el color pueden variar. El formato y las conversiones siguen el decodificador [HADES-SA_SpinnyONE](https://github.com/AMSAT-EA/HADES-SA_SpinnyONE) de AMSAT EA (CC BY 4.0) y [HADESx-Decoder](https://github.com/N6RFM/HADESx-Decoder) de N6RFM.

**Pruebas:** pase del 6-12-2026: 6 paquetes de imagen (55 de 300 bloques), 3 de telemetría y 22 de voz. Pase del 1-12-2026: 23 de imagen (la versión anterior sacaba 17), 1 de telemetría y 37 de voz. Con la IQ de otro satélite (CAS-2T): nada. Tarda unos 2 minutos.

**Límites:** dos grabaciones; la voz no se puede comprobar; el modo de 200 baudios está comprobado con un solo pase; no todos los tipos de telemetría se traducen a campos.

La publicación de Instagram incluye la telemetría y sus gráficas, declara la imagen como parcial y no muestra elevación, horas ni datos en hex; si hay voz, la incluye y hay que escucharla antes de publicar. El informe y el borrador de correo incluyen los datos para el operador.

### Modo de 200 baudios (voz, buzón e imagen)

SO-127 alterna 800 y 200 baudios, así que la app busca **los dos** en cada pase. A 200 baudios los tonos están separados unos 1.125 Hz en teoría; en una grabación real se midieron unos 1.180, y por eso se acepta un margen. Del modo de 200 baudios se lee:

- **Voz CODEC2:** cada paquete tarda 1,6 s en llegar y trae 0,4 s de voz. Sin suma de comprobación.
- **Telemetría y buzón de mensajes:** solo con CRC-16. Hay una segunda pasada con filtros más cortos.
- **Imagen SSDV:** cada paquete dura unos 10 s, más que la ventana normal, y se busca aparte. Solo con CRC32.

Comprobado con un pase real: voz, buzón, efemérides y un paquete de imagen.

## CANVAS (`canvas.py`, `publicar_canvas.py`)

CANVAS (NORAD 68635, LASP, Universidad de Colorado) transmite en 437,250 MHz una baliza **GMSK 9600, AX.25** con paquetes CCSDS, una ráfaga cada 5 segundos. **Necesita la IQ de 48 kS/s.** Se reconoce solo.

- **Demodulador coherente por ráfaga.** Busca las ráfagas, mide el desfase de cada una y sigue la fase de la portadora. Rinde más que la ruta genérica: en el pase del 25-12-2026 la genérica sacó 24 tramas y este, 38.
- **Comprobación.** Cada trama debe cerrar el CRC-16 de AX.25. A las que no salen limpias se les prueba cambiar 1 o 2 bits dudosos; entonces deben cerrar además el **Fletcher-32** del propio paquete (palabras de 16 bits en orden bajo-alto, desde el byte 16 hasta antes de los 4 últimos). Esta fórmula se dedujo de las tramas recibidas. Esa búsqueda tiene un tope de 7 minutos.
- **Campos.** La baliza de estado (APID 0x20, 236 bytes) sigue el orden de `canvas.ksy` de satnogs-decoders. Se traducen modo, batería, voltajes, comandos, giro, actitud, instrumento, tarjetas SD y versión. Temperaturas, corrientes y ruedas van **en crudo** en el CSV: sus unidades no están publicadas. La escala de los voltajes (mV) se dedujo porque cuadra con los rieles de 3,3 y 12 V.
- **Otros paquetes (APID 0x05).** Se guardan en hexadecimal: no hay definición publicada.
- **Publicación.** Botón en el panel: presentación, datos, tarjeta y conclusión; carrusel, video y texto.

## UNNE-1B y HADES-L (`hades.py`)

UNNE-1B (HADES-E2, SO-131, NORAD 101101, 436,888 MHz, Universidad Nebrija y AMSAT EA) y HADES-L (436,665 MHz) son de la misma familia que SO-127: sincronía `BF35`, scrambler `1 + x^12 + x^17` y CRC-16/CCITT-FALSE sobre los bytes tal como llegan. **Necesitan la IQ de 48 kS/s.** Se reconocen solos. Reutilizan el demodulador de `so127.py`, que ahora recibe un `Modo` por satélite:

| | SO-127 | UNNE-1B | HADES-L |
|---|---|---|---|
| Baudios | 800 (y 200, ver abajo) | **200** | 800 |
| Separación de tonos | 1600 Hz | unos **1640 Hz** | 1600 Hz |
| Byte de largo tras la sincronía | sí | **no** (el largo sale del tipo) | sí |
| Dirección (nibble bajo del byte de tipo) | 3 | **0xC** | 5 |
| Voz CODEC2 | tipo 11 | tipo 15, con byte de largo `0x25` | tipo 11 |

- Los tipos de UNNE-1B son 1 energía, 2 temperaturas, 3 estado, 4 y 5 estadísticas, 6 sensores solares, 8 antena, 9 energía detallada, 10 juego de la Universidad Nebrija, 12 efemérides y 14 series; los largos están en `hades.LARGOS_UNNE`.
- Sin byte de largo, varios tipos pueden quedar a un bit de error del byte leído: se prueban todos y decide el CRC.
- La ventana de análisis se alarga a 200 baudios (9 s, salto de 3 s) y el umbral de «hay dos tonos» baja a 3,5, porque los paquetes son cortos frente a la ventana. El CRC protege de los falsos positivos.
- **Campos de UNNE-1B (`hades_tm.py`).** Se traducen los tipos 1 (energía), 2 (temperaturas), 3 (estado), 4 y 5 (estadísticas), 10 (juego) y 14 (series), con las fórmulas del programa que AMSAT EA publica en [AMSAT-EA/UNNE-1B](https://github.com/AMSAT-EA/UNNE-1B). Los demás tipos, y todo HADES-L, se muestran en hexadecimal. No se reutilizan las conversiones de SO-127. Los tipos 1, 2, 10 y 14 se han comprobado con paquetes reales; los tipos 3, 4 y 5 todavía no.
- La voz no tiene suma de comprobación; sale como en SO-127.

**SO-127 a 200 baudios.** SO-127 alterna 800 y 200 baudios cada 30 días. Si a 800 no sale nada, `so127.analizar` prueba 200 baudios con separaciones de 1600 y 1125 Hz y muestra solo telemetría con CRC. No se ha visto con señal real de SO-127.

**Pruebas:** señal sintética con las dos familias, 5 de 5 paquetes en cada una. Con la grabación real de UNNE-1B del 8-12-2026 (la app había dado «sin resultados») salieron **2 paquetes con CRC correcto**: un tipo 5 y un tipo 3 separados exactamente 90,00 s, y el reloj de a bordo de ambos difiere en 90 s igual que su hora de llegada. SO-127 con sus dos grabaciones da lo mismo que antes (23/1/37 y 6/3/22). No salió voz en la de UNNE-1B.

Formato según HADESx-Decoder de N6RFM (MIT) y los documentos de AMSAT EA (CC BY 4.0). Hay una discrepancia que el propio proyecto de referencia anota: el documento de AMSAT EA dice 1125 Hz de separación para UNNE-1B y lo medido son unos 1640 Hz. SatNOGS lista UNNE-1B como BPSK 200; aquí se trata como FSK, que es lo que dicen la universidad y el decodificador de referencia.

## UVSQ-SAT NG (`uvsq.py`)

UVSQ-SAT NG (NORAD 63251, LATMOS) transmite en 401,850 MHz paquetes AX.25 con G3RUH por BPSK. **Necesita la IQ de 48 kS/s** y se reconoce solo. En la primera grabación la velocidad real era de unos 9570 baudios, no 9600: el decodificador de `gr_satellites` sacaba 1 trama y el lector propio, que prueba varias velocidades, 3. Solo se aceptan tramas con CRC correcto y no se corrigen bits. La hora Unix que trae cada trama coincidió con la de la grabación con menos de 2 s de diferencia. **Los campos de telemetría no están documentados**, así que se muestran en hexadecimal. **Probado con una sola grabación real** (13 ráfagas detectadas, 3 tramas).

## MARINA: baliza en Morse y telemetría (`marina.py`)

MARINA (OM9MAR, NORAD 69920, Universidad Técnica de Košice) transmite en 436,680 MHz. La app lee desde la IQ:

- **Baliza CW** `DE OM9MAR = U…R…T…P… AR`: tiempo encendido, reinicios y dos temperaturas. Se acepta si dos demodulaciones coinciden.
- **Telemetría GFSK 9600 AX.25**: líneas `OBC`, `PSU`, `SOL` y `LOD`, solo con CRC correcto.
- **Fragmentos `IMG`**: se cuentan, pero su formato no está publicado y no se reconstruyen.

El orden de los campos sigue `marina.ksy` de satnogs-decoders. Las unidades no están publicadas: voltios y grados van marcados como supuestos.

## Repetidor FM: solo las voces (`voz_fm.py`, `publicar_fm.py`)

Cuando la señal elegida es un repetidor de voz FM (ISS, SO-50, AO-91...) y hay grabación IQ, la app:

1. Localiza las transmisiones: con portadora, el ruido del discriminador entre 5 y 8 kHz cae al menos 3,5 dB; el tramo se extiende mientras la caída siga por encima de 2 dB, para no cortar las señales que se apagan.
2. Demodula cada una desde la IQ, centrada en su portadora, quita chasquidos y deja la banda de 300 a 3000 Hz.
3. Resta el ruido de fondo y conserva solo las que tienen tono de voz.
4. Con al menos 2 intervenciones y 8 s de voz crea el paquete de Instagram (video de hasta 90 s, portada, carrusel y texto). No publica nada.

No añade sonidos ni reconstruye palabras. Las voces y los indicativos son de otras personas: hay que escucharlas antes de publicar.

## ARICA-2: baliza en Morse (`arica2.py`)

ARICA-2 (NORAD 68796, JS1YSD) alterna en 436,830 MHz su indicativo y tres bloques de telemetría en hexadecimal (CW1 de 8 bytes, CW2 de 6 y CW3 de 7), en Morse. **Necesita la IQ de 48 kS/s**. El lector localiza las transmisiones y las demodula con un decodificador de duración variable. El Morse no tiene suma de comprobación: un bloque se acepta solo si tiene la longitud exacta y dos demodulaciones distintas coinciden, y el primer carácter, que suele taparse con el arranque de la portadora, se marca con «?». Las posiciones de los campos y sus fórmulas son las de `arica2.ksy` (satnogs-decoders). **Probado con dos grabaciones reales:** 21-12-2026 (indicativo y un bloque CW1) y 10-12-2026 (indicativo y un bloque CW3); los demás llegaron cortados y no se interpretan. CW2 no se ha probado con una lectura completa.

## Decodificación desde la IQ para cualquier satélite (`iq_generico.py`)

**Desde v8.5.** Antes solo había IQ para una lista fija de satélites; para los demás, `digital.py` trabajaba sobre el **audio** y solo si marcabas la casilla. Ahora, si la grabación trae IQ y hay un perfil de `gr_satellites` con un transmisor FSK, GFSK, GMSK o AFSK de hasta 9600 baudios, la app lo decodifica **sola**. Los satélites con módulo propio (KOSTKA, AO-73, T.MicroSat, OptiSat, Geoscan, SO-127, UNNE-1B, FO-126, CAS-2T y USP) siguen con el suyo. BPSK no se trata aquí.

**Decodificación desde la IQ**

```mermaid
flowchart TD
  n_a[/"IQ de 48 kS/s, perfil y transmisor"/]
  n_b["Quitar la sintonía y, si no la quitó el SDR, el Doppler"]
  n_c["Estimar el desfase que queda (raya doble al cuadrado)"]
  n_d["Demodular en FM sin mover y con el desfase, con tres filtros"]
  n_e[["gr_satellites comprueba cada trama"]]
  n_f["Repetir con ruido de control del mismo espectro"]
  n_g(["Tramas comprobadas, dudosas y controles"])
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d --> n_e
  n_e --> n_f
  n_f --> n_g
```

1. **Centrado.** Se resta `receiver.nominal_hz` (o tu sintonía) y, si el `pass.json` dice que el SDR no corrigió el Doppler, se calcula con la órbita. Si no lo dice, gana la versión en la que las ráfagas puntúan más.
2. **Desfase.** Al elevar al cuadrado una señal FSK aparecen dos rayas en `2·fc ± 2·desviación`; se exigen las dos (media geométrica), así una portadora suelta no cuenta. Es el método de `usp.candidatas`, para cualquier velocidad. Da un solo valor para todo el pase.
3. **Demodulación.** FM con tres filtros, a 0,85, 1,05 y 1,4 veces la mitad del ancho ocupado (`desviación + baudios/2`), tanto sin mover como con el desfase estimado.
4. **Comprobación.** `gr_satellites` hace el reloj, la sincronía y el CRC o el Reed-Solomon. Una trama AX.25 sin indicativos legibles se aparta como **dudosa**: el CRC de 16 bits deja pasar de vez en cuando basura del ruido.
5. **Control de ruido.** Si salió algo, se repite todo con señales de ruido de control (mismo espectro, fase al azar). Solo cuentan en el aviso las tramas que se habrían aceptado. **El veredicto «NOMBRE: TRAMAS CON CRC (n)» solo se da si los controles aceptados son cero.**

El perfil sale de `gr_satellites` si lo trae; si no, de `perfiles.py` (los que faltan, ver abajo); si no, el que genera la app desde SatNOGS. Los CSV y el archivo **KISS** (el formato que piden los equipos que reconstruyen una misión) quedan en `resultados/IQ`.

**Cuánto tarda.** Es la parte más lenta del análisis: en las grabaciones reales de unos 9 minutos tardó entre 1 y 4 minutos más por pase (UO-11 unos 3, Replicator-2 unos 4), porque demodula la IQ varias veces y llama a `gr_satellites` en cada variante. La pantalla muestra el avance y dice que no cierres la app. Solo corre si hay IQ, perfil con un transmisor que sepa tratar y el satélite no tiene módulo propio.

**Lo medido con señal sintética** (20 tramas por caso, ruido blanco; sirve para comparar métodos, no predice un pase real):

| Caso | Con desfase +5,2 kHz |
|---|---|
| AX.25 G3RUH 9600, fuerte | 20 de 20 |
| AX.25 4800, fuerte | 20 de 20 |
| GEOSCAN 9600, fuerte | 20 de 20 |
| AX.25 G3RUH 9600, débil (54 dBHz) | 15 de 20 |
| AFSK 1200 con el perfil que genera la app | 20 de 20 |

El centrado decide todo. En las pruebas previas de la propuesta (AX.25 9600 con FM y tres filtros) a 54 dBHz salían 15 tramas centradas y 2 con 5 kHz de desfase, y 0 con 52 dBHz. Sin indicar el desfase, `gr_satellites --iq` dio 0 de 20 con +5 kHz.

**Con grabaciones reales:** en el pase de LASARsat del 30-11-2026 no salió ninguna trama aceptada, y el ruido de control también produjo AX.25 sin indicativos (por eso esas se apartan). En el de UMKA-1 del 5-12-2026 (RS40S, USP 9600, perfil propio de `gr_satellites`) salió **1 trama USP de 103 bytes con Reed-Solomon**, de un satélite que la app no leía. Eso llevó a añadir UMKA-1 al lector USP dedicado, que en el mismo pase sacó 3 tramas, una cada 30 s.

### Perfiles que faltan (`perfiles.py`)

La versión 5.8.0 de `gr_satellites` no trae Geoscan 1 a 6, INHA-RoSAT, SPIRONE, CANVAS, FRAMSAT-1, ARICA-2, KOSEN-1 ni NIGHTJAR. RadioPases los escribe en `datos/referencias/perfiles` (nunca en la carpeta de radioconda) y los usa solo si el instalado no trae uno para ese NORAD. `gr_satellites` los cargó todos sin error.

| Satélites | Entramado y de dónde sale | Seguridad |
|---|---|---|
| Geoscan 1 a 6 | GEOSCAN, perfiles de gr-satellites; en Geoscan-6, además, la decodificación de un colega (72 bytes, GFSK 9600). La desviación de 2400 Hz es un supuesto: se prueba también 4800 | Alta |
| INHA-RoSAT, SPIRONE | AX.25 G3RUH, perfiles de gr-satellites | Alta |
| CANVAS | AX.25 G3RUH, desviación 2900 Hz, decodificación de un colega | Alta |
| FRAMSAT-1 | AX.25 G3RUH, descripción en SatNOGS | Alta |
| ARICA-2 | GMSK 4800 AX.25; el equipo no dice si usa G3RUH: se prueban las dos | Media |
| KOSEN-1 | GMSK 9600; SatNOGS la lista, aunque casi todo lo recibido es CW | Media |
| NIGHTJAR | Entramado sin publicar: es exploración | Baja |

**ARICA-2** (NORAD 68796, JS1YSD, 436,830 MHz): su equipo reconstruye una imagen con paquetes de 100 bytes que se piden por número desde tierra, y pide los datos recibidos en **KISS**. La app deja ese archivo (`resultados/IQ/*_tramas.kss`) y cuenta los paquetes distintos; no reimplementa la reconstrucción (el equipo publica su propio programa) ni supone un formato de identificadores. Para recibir no hay restricción; no se debe transmitir fuera del periodo de la misión.

**Dudas abiertas:** si ARICA-2 usa G3RUH, la desviación real de Geoscan 1 a 6, la señal de NIGHTJAR (SatNOGS dice 4800 y la descripción «9k6») y la melodía de INHA-RoSAT, que consta por un solo reporte y no se escuchó.

## FO-126 (OrigamiSat-2) y su baliza CW (`origami.py`)

FO-126 (NORAD 68795) envía en 437,505 MHz una baliza morse como portadora que se enciende y se apaga: **en el audio FM no suena**. La app la lee desde la IQ con el Doppler ya corregido.

1. Busca líneas estrechas intermitentes a menos de 1,5 kHz del centro y sigue su deriva.
2. Lee el morse con 16 ajustes de filtro y umbral y vota palabra por palabra.
3. Separa las tramas por los silencios. Cada una es `JS1YRU ORIGAMI2` más 28 bytes.
4. Acepta una trama si trae el encabezado o si la hora que lleva dentro coincide con la de recepción (±120 s).

El mapa de bytes (batería, temperaturas, giro, hora) **no es el oficial**: se dedujo de un ejemplo decodificado publicado en el foro Libre Space.

**Pruebas:** una grabación con señal dio 5 tramas (4 con hora coincidente) en unos 4 s; con ruido y con otras dos grabaciones, 0.

**Límites:** una sola grabación con señal; la trama no trae suma de comprobación; los bytes dudosos quedan como `??`; no lee la telemetría AFSK 1200.

**Publicaciones (`publicar_origami.py`):** el botón del panel crea tres carpetas, cada una con su texto: `1_cw` (video con el morse), `2_telemetria` (tarjeta) y `3_conjunto` (morse y datos en un video). No muestran elevación, horas ni bytes en hex, y avisan que los datos no tienen suma de comprobación. Las capturas analizadas antes de esta función deben volver a analizarse para sincronizar el texto con el sonido.

**Informe y correo:** el informe de recepción incluye las tramas CW (tabla, bytes leídos y fórmulas usadas), marcadas como sin verificar, y el borrador de correo adjunta el CSV. La app no envía nada.

## CAS-2T y su baliza CW (`camsat.py`)

CAS-2T (NORAD 41847) envía en 435,710 MHz una baliza morse. La portadora llega desplazada del centro y deriva decenas de hercios, así que el lector CW de audio (filtro fijo) no la sigue; `camsat.py` la lee desde la IQ.

1. Busca la portadora y sigue su deriva con ventanas de 4 segundos.
2. Lee con 8 ajustes (suavizado y umbral).
3. Solo cuenta las transmisiones donde aparece `CAS2T` o `CAMSAT`.
4. Sitúa los 13 grupos desde `CAS2T FT FT` o desde `CAMSAT`, y se detiene en la primera palabra que no tiene 3 caracteres.
5. Cada grupo se decide por voto y se indica cuántas transmisiones lo apoyan. No se completa con una trama esperada.

**Límites:** no trae suma de comprobación y no se encontró el documento de formato de CAS-2T, así que los grupos no se convierten a magnitudes. El número que sale en el resumen y el CSV es una hipótesis (abreviaturas morse habituales). El lector se ajustó y probó con un solo pase; con ruido, frecuencias vecinas y la IQ invertida no identificó nada.

La publicación de CAS-2T (`publicar_camsat.py`, botón en el panel de la captura) crea carrusel, video y texto en el orden de abajo. Muestra los 13 grupos tal como llegaron, sin elevación ni horas del pase.

## Orden de las publicaciones de satélite

La publicación de SO-127 (`publicar_so127.py`) y la conjunta de FO-126 siguen este orden: **presentación del satélite, datos recibidos, tarjeta del satélite y conclusión**. Salen como carrusel, video y texto. La tarjeta pública no lleva elevación, Doppler ni horas del pase (tampoco la ficha de la captura). La publicación de SO-127 no incluye la voz CODEC2: la voz tiene su propio paquete.

## Publicación de la voz digital (`publicar_voz.py`)

Cuando un análisis recupera voz CODEC2 (UNNE-1B, HADES-L o SO-127) con al menos 8 paquetes, unos 3 segundos, la app deja listo en `datos/publicaciones` un video, la portada, el carrusel y el texto. El botón del panel de la voz lo vuelve a generar.

- Si la voz es la grabación conocida del comienzo del Quijote, la reconoce comparando paquetes y usa un diseño propio. Para cualquier otra usa un diseño genérico.
- Escucha la voz antes de publicar: puede llevar indicativos o nombres de otras personas. La voz no tiene suma de comprobación.
- La app no publica nada.

Probado con una grabación de UNNE-1B. El diseño genérico solo se probó con esa misma voz bajo otro nombre.

## Publicación de los datos (`publicar_datos.py`)

Cuando un pase trae tramas o balizas de datos, la pantalla del resultado ofrece **Generar paquete Instagram de los datos**. Antes, un pase sin SSTV, melodía ni CW no tenía cómo publicarse.

- Crea la tarjeta, el texto y, si las tramas tienen hora, un video en el que suenan hasta 8 ráfagas del audio real.
- No pone la elevación, la distancia, datos en hex, posiciones GPS, mensajes ni indicativos de terceros. De la señal muestra solo trozos de poco más de un segundo.
- Si las lecturas no tienen CRC verificado, la tarjeta y el texto dicen «por confirmar». En KOSTKA solo usa valores marcados como firmes o probables.
- Con AO-73 y Geoscan las tramas no tienen hora: salen la tarjeta y el texto, sin video.
- La app no publica nada: deja los archivos en `datos/publicaciones`.

Probado con una grabación de KOSTKA (balizas sin CRC) y una de Luča-1. Los demás tipos de datos no se han probado con una grabación.

## Decodificación digital (`digital.py`)

Solo se ejecuta si marcas la casilla. Usa gr_satellites sobre el **audio** (para la IQ, ver arriba).

**Tres fallos corregidos en v8.5:**

1. Un transmisor **AFSK** se escribía con `modulation: FSK` y nunca decodificaba (0 de 20 en la prueba). Ahora el perfil generado lleva `modulation: AFSK`, `af_carrier: 1700` y `deviation: -500` (20 de 20). Afecta a FO-126, LO-74, KOSEN-1 cuando transmiten AFSK, y al APRS de la ISS.
2. Los satélites Geoscan recibían un perfil AX.25 porque su descripción en SatNOGS dice AX.25. Ahora «Geoscan» elige el entramado `GEOSCAN` (con `frame size: 74`).
3. Se descartaban tramas legítimas por el indicativo: la regla pedía 3 a 6 mayúsculas, y `JS1YSD>CQ` (2 caracteres) o `ABCDXO>RoSat1` (minúsculas) no pasaban. Ahora son 2 a 6 letras o cifras. El control de ruido sigue, porque el filtro es algo más permisivo.

**Decodificación digital con controles de ruido**

```mermaid
flowchart TD
  n_a[/"Audio y transmisores de SatNOGS"/]
  n_b["Perfiles de gr-satellites con ese NORAD, más uno generado"]
  n_c[["Ejecutar gr_satellites con cada perfil"]]
  n_d["Crear 2 audios de control: mismo espectro, fases aleatorias"]
  n_e[["Ejecutar el mismo perfil sobre los controles"]]
  n_f["«Fuerte» = trama USP, o AX.25 con indicativos legibles"]
  n_g(["Tramas, tramas fuertes y conteo de cada control"])
  n_a --> n_b
  n_b --> n_c
  n_c --> n_d
  n_d --> n_e
  n_e --> n_f
  n_f --> n_g
```

El perfil generado incluye transmisores FSK, GMSK, MSK o AFSK de hasta 9600 baudios a menos de 200 kHz de tu sintonía.

**Cómo interpretar el resultado:** compara el número de tramas con el de los controles. Si el ruido produce una cantidad parecida, no hay evidencia de señal.

> **Limitaciones comprobadas al leer el código:**
> - La app **no usa los controles automáticamente** para descartar tramas: solo los muestra en el resumen.
> - No revisa el código de salida de gr_satellites, así que un fallo del programa se ve igual que «0 tramas».
> - La interfaz pinta en **verde** el veredicto «POSIBLE TRAMA DIGITAL: revisar», porque su regla busca la palabra *TRAMA*. Trátalo como no confirmado.

## Imagen de MARINA (`marina_imagen.py`)

MARINA envía imágenes en trozos de 128 bytes dentro de sus paquetes: `IMG,fecha,identificador,número,total,base64`. El formato es el de [sm-ham-image-reconstruct](https://gitlab.com/spacemanic-public/satellites/marina/sm-ham-image-reconstruct), de Spacemanic; el código de RadioPases es propio.

- Los fragmentos se guardan en `datos/marina_fragmentos.json` y **se suman entre pases**.
- La imagen va comprimida: se muestra desde el principio **hasta el primer fragmento que falte**; lo demás queda cuadriculado. No se rellena nada.
- Con PNG se dibujan las filas legibles; con JPEG se muestra lo que el lector de imágenes admita.
- Se supone que el mismo identificador es la misma imagen. Si un fragmento cambia entre pases, la app avisa y usa el nuevo.
- Si se leen al menos 24 filas, se crea el paquete de Instagram (`publicar_marina.py`). No publica nada.

## Mensajes de texto de MARINA y sus publicaciones (`publicar_marina.py`, `marina_cw.py`)

Además de telemetría, MARINA puede enviar textos para personas. Por ejemplo, en las fiestas: «If you can hear me, you are not alone. Happy holidays!».

- Un paquete se trata como **mensaje** si no es una línea de telemetría ni una dirección web y está formado sobre todo por palabras.
- Al analizar se crea solo un paquete de Instagram: video, portada, carrusel y texto. También hay un botón en el panel de MARINA para repetirlo.
- La traducción solo aparece para los mensajes cuya traducción ya está revisada en el programa; la app no traduce sola.
- Si el pase trajo fragmentos de una imagen y con lo guardado hay al menos 24 filas legibles, se incluye como «sumando pases».

### Pitidos y cascada

Si la grabación IQ trae la baliza en Morse, el video del mensaje y el de la imagen:

- **suenan con sus pitidos**: la manipulación real de la baliza más fuerte, pasada a 700 Hz y sin el ruido de fondo;
- llevan abajo la **cascada** de esa misma señal sin limpiar, que corre al ritmo del sonido.

No se sintetiza ningún texto en Morse: los pitidos son la baliza del satélite, no el mensaje escrito. Sin baliza, suenan los paquetes recibidos.
