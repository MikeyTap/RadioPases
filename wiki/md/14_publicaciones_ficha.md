# Publicaciones y ficha del satélite

`publish.py` crea paquetes en `datos/publicaciones/`. La app **no publica nada**: deja los archivos listos.

## Un solo diseño

Todas las publicaciones salen de `plantilla.py`: nombre del satélite, qué se recibió, frecuencia y fecha, la imagen o la señal con un cursor, una nota de lo que se le hizo y la firma «indicativo · ciudad · locator de 4 caracteres».

> **Privacidad.** Las imágenes, los videos y los textos de Instagram **no llevan la hora del pase ni el Doppler**. Sí dicen la altura máxima, la distancia mínima y el rumbo, redondeados (ver abajo); la ficha no los lleva. Otros archivos del paquete son **privados** y sí los pueden llevar:
>
> | Archivo | Qué lleva |
> |---|---|
> | Formulario de ARISS (SSTV de la ISS) | Hora, elevación, distancia, altitud, nombre y correo |
> | `05_datos/` de SSTV (informe y reporte para la comunidad) | Hora y elevación |
> | Borrador de correo del paquete CW | Hora, elevación y nombre |

## Qué tan difícil fue el pase

Láminas, tarjetas, videos y textos de Instagram dicen cómo pasó el satélite durante la grabación, para mostrar lo fácil o difícil de la captura:

| Dato | Cómo se muestra |
|---|---|
| Altura máxima sobre el horizonte | En grados enteros |
| Distancia mínima | Redondeada a 50 km |
| Rumbo al empezar, en el punto más alto y al terminar | Ocho puntos cardinales (N, NE, E…) |
| Dificultad | Difícil por debajo de 15°, intermedia de 15° a 34°, favorable desde 35° |

Lo calcula `plantilla.geometria` con la órbita guardada en `resultado.json`. El decorador `plantilla.con_pase` deja a mano la captura en cada publicación; si no hay órbita, no se escribe nada. El redondeo reduce la precisión, pero **estos datos dan una idea de la zona desde donde se recibió**: si eso te preocupa, recorta la línea antes de publicar. Los paquetes generados antes de este cambio no lo muestran hasta que se vuelven a generar.

## Tipos de paquete

| Botón o tipo | Función | Qué genera |
|---|---|---|
| SSTV | `publicar_sstv` | Tarjeta 1080×1350, video que revela la imagen, texto, FLAC, reporte para la comunidad; para la ISS, formulario de ARISS |
| CW | `publicar_cw` | Tarjeta con la traza de puntos y rayas, video, texto y borrador de correo |
| Melodía | `publicar_melodia` | Tarjeta con espectrograma, video con cursor, audios y texto |
| CW con deriva | `publicar_cw_deriva` | Video con el espectrograma original y audio a tono fijo |
| Pase completo | `publicar_pase` | Un solo video con una escena por hallazgo, la ficha, el espectrograma y el texto |

Cada paquete incluye `05_datos/sha256.txt` con la suma de cada archivo, para detectar cambios posteriores.

## Todos los datos en la publicación (`telemetria_completa.py`)

Las publicaciones de datos de Geoscan, USP, AO-73, CubeBel-2, T.MicroSat, UNNE-1B y HADES-L no se quedan en un resumen: añaden láminas con todos los datos que entrega el decodificador (13 por lámina), las muestran en el video 5 segundos cada una y las listan en el texto. Si la lista no cabe, el texto dice cuántos datos quedan en las imágenes. No se ponen horas por mensaje, relojes de a bordo ni posición. De UNNE-1B y HADES-L solo se cuentan los paquetes por tipo, porque sus campos aún no se interpretan. KOSTKA, SO-127, CAS-2T y FO-126 conservan su diseño propio.

Los satélites cuyos campos todavía no se interpretan (por ejemplo Out of the Box, OptiSat o los de la decodificación genérica) llevan la lámina «Lo que envió»: paquetes, bytes, modulación y frecuencia. Así toda publicación de datos tiene la misma estructura: presentación, datos, tarjeta y resumen. Cuando no se sabe en qué segundo llegó cada paquete, la tarjeta no dibuja el audio (sería solo ruido) y el video va en silencio.

## Revisa siempre los textos

Los textos salen de **plantillas con frases fijas** que no siempre corresponden a tu captura:

- El texto SSTV de una imagen *casi completa* afirma que se arregló el color con un filtro; el de una imagen *débil* afirma que se reconocen el marco y los logos.
- El texto del paquete CW siempre dice que la señal es débil y que el mensaje no se ha leído completo.

Compara cada frase con lo que de verdad obtuviste antes de publicarla.

## Video del pase completo

**publicar_pase**

```mermaid
flowchart TD
  n_a[/"resultado.json"/]
  n_b["_escenas_pase: elegir escenas"]
  n_c{"¿Hay alguna escena?"}
  n_d(["Nada publicable"])
  n_e["Unir los audios con pausas de 0,5 s"]
  n_f["Dibujar cada fotograma con cursor sobre el espectrograma"]
  n_g[["ffmpeg codifica H.264 y AAC"]]
  n_h["Añadir ficha, espectrograma y texto"]
  n_i(["Carpeta del paquete con sumas SHA-256"])
  n_a --> n_b
  n_b --> n_c
  n_c -->|"no"| n_d
  n_c -->|"sí"| n_e
  n_e --> n_f
  n_f --> n_g
  n_g --> n_h
  n_h --> n_i
```

Orden de las escenas: la mejor imagen SSTV, hasta 2 melodías, el CW analizado, hasta 2 balizas CW de KOSTKA y hasta 3 tramos de CW con deriva (el primero, además, con el audio original). Se deja de añadir cuando la duración superaría unos 88 s. **No hay escenas de telemetría** de AO-73 ni de T.MicroSat-1: si la captura solo tiene esos datos, no hay video.

## Video del recorrido (`video_pase.py`)

El botón **Generar video del recorrido** de cualquier captura crea un solo video (1080×1350) con la hora UTC, la altitud, la longitud y la latitud del satélite, su recorrido en un mapa de cuadrícula, la cascada y el audio. Queda en `datos/publicaciones/..._recorrido_.../video_recorrido.mp4`.

**Si el SDR se desconecta a mitad del pase**, el grabador deja varios archivos. Analiza cada uno en la app y genera el video desde cualquiera de ellos: se unen las capturas del mismo satélite separadas menos de 15 minutos y el hueco queda marcado en rojo. Dice «SDR desconectado» solo si el `pass.json` registra la pérdida del USB; si no, «Sin grabación».

**Corrección del TLE.** El receptor descuenta el Doppler que predice el TLE. Si el satélite va adelantado o atrasado, la portadora que queda en la I/Q dibuja una curva. La app busca cuántos segundos de diferencia explican esa curva y mueve las posiciones ese tiempo. Solo lo aplica con al menos 60 segundos de portadora, 70 % de puntos que encajan y menos de 150 Hz de error; si no, usa el TLE tal cual y el video no dice que esté ajustado.

**Privacidad.** Muestra únicamente datos del satélite y tu indicativo: ni elevación, ni azimut, ni distancia, ni ciudad o locator. La hora y la intensidad de la señal siguen dando una idea aproximada de la zona, como en cualquier grabación de un pase.

## Ficha del satélite (`ficha.py`)

Imagen de 1080×1350 que se crea al analizar. Contiene la fotografía de SatNOGS (o un aviso si no hay), identidad, órbita, transmisores, geometría del pase (salida, culminación con elevación, puesta, Doppler) y lo recibido.

- La foto se descarga una vez y queda en caché.
- Los datos de órbita se calculan del TLE de las **referencias** de la app, que puede ser distinto del usado en el análisis; los tiempos del pase sí vienen del análisis.
- Para el apartado «Qué emitió, según lo recibido» la ficha no incluye todavía los resultados de AO-73 ni de T.MicroSat-1; en esas capturas muestra el veredicto.

## El espectrograma

`resultados/espectrograma.png` tiene cuatro paneles: audio, elevación, desfase frente a tu sintonía y planitud espectral. Su título lleva indicativo, locator de 4 caracteres y hora. **La curva de elevación con la hora es información de ubicación**; no lo publiques sin pensarlo.

## Mensajes de texto de cualquier satélite (`mensajes.py`, `publicar_texto.py`)

Algunos satélites mandan texto entre su telemetría: un saludo, el nombre de la baliza o hasta un dibujo hecho con letras.
La app lo busca en las tramas que ya pasaron el CRC o la corrección de errores, de cualquier decodificador, lo muestra
en la pantalla del pase y en el resumen, y deja listo el paquete de Instagram. No publica nada.

- En las tramas USP de SPUTNIX el texto viaja en un bloque propio y se lee tal cual, con su dibujo.
- En las demás tramas se pide un texto que se deje leer (letras variadas, espacios y palabras), para no tomar datos por texto.
- Lo que llega por un repetidor lo escribió otra estación: se muestra, pero el paquete solo se crea si lo pides.

## Patrones y textos escondidos (`patrones.py`)

Con las tramas comprobadas del pase analizado (nada de otros pases), la app busca:

- **Qué es cada byte:** fijo, contador, reloj, suma de comprobación, texto, pocos estados, medida que varía o aleatorio.
- **Texto escondido** tras XOR, inversión, letras rotadas, bits corridos, aleatorizadores, Base64 o compresión. Un texto solo
  se informa si puntúa más que todo lo que sale de los mismos bytes desordenados al azar.
- **Fotos y archivos** dentro de las tramas, también las fotos Geoscan repartidas en trozos.
- Un **mapa de bytes** (una fila por trama) para ver los patrones a ojo.

No rompe cifrados: un mensaje cifrado con clave se ve como bytes aleatorios. Lo que dice «parece» es una deducción.

## Imágenes que llegan a trozos (`acumula.py`)

Una imagen SSDV o una foto Geoscan casi nunca cabe en un solo pase. La app la completa así:

- Solo suma si el pase analizado trajo trozos de esa imagen.
- Solo con pases del mismo satélite, a menos de 7 días entre sí, cuyos trozos repetidos sean idénticos.
- La imagen sumada sale **aparte**, rotulada «Sumando N pases»; la del pase solo no cambia.
- Los trozos se guardan en `datos/imagenes_trozos.json`, por captura: reanalizar no duplica nada.

Si dos pases no comparten ningún trozo, no hay forma de comprobar que sea la misma imagen: se confía en el identificador y la fecha. MARINA usa su propio almacén (`marina_imagen.py`).

