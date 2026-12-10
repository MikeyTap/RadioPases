<!-- grupo: Salidas -->
# Publicaciones y ficha del satélite

`publish.py` crea paquetes en `datos/publicaciones/`. La app **no publica nada**: deja los archivos listos.

> **Antes de compartir un paquete, lee esto.** Las publicaciones y la ficha no siguen las reglas de privacidad del informe y el correo. El locator sí se limita a 4 caracteres, pero junto a la **hora** y la **ciudad** del perfil pueden aparecer datos que ayudan a ubicar la estación:
>
> | Dato | Dónde aparece |
> |---|---|
> | Elevación del pase | SSTV, melodía, CW con deriva, video del pase, ficha, y el borrador de correo del paquete CW |
> | Distancia al satélite | SSTV (tarjeta, texto y formulario de ARISS) |
> | Altitud de la estación | Formulario de ARISS |
> | Nombre y correo | Formulario de ARISS; el borrador de correo del paquete CW lleva el nombre |

## Tipos de paquete

| Botón o tipo | Función | Qué genera |
|---|---|---|
| SSTV | `publicar_sstv` | Tarjeta 1080×1350, video que revela la imagen, texto, FLAC, reporte para la comunidad; para la ISS, formulario de ARISS |
| CW | `publicar_cw` | Tarjeta con la traza de puntos y rayas, video, texto y borrador de correo |
| Melodía | `publicar_melodia` | Tarjeta con espectrograma, video con cursor, audios y texto |
| CW con deriva | `publicar_cw_deriva` | Video con el espectrograma original y audio a tono fijo |
| Pase completo | `publicar_pase` | Un solo video con una escena por hallazgo, la ficha, el espectrograma y el texto |

Cada paquete incluye `05_datos/sha256.txt` con la suma de cada archivo, para detectar cambios posteriores.

## Revisa siempre los textos

Los textos salen de **plantillas con frases fijas** que no siempre corresponden a tu captura:

- Las tarjetas de melodía y de CW con deriva dicen «recibida con radio de mano», aunque hayas grabado con un SDR.
- El texto de melodía dice que recibir con un equipo de mano es posible.
- El texto SSTV de una imagen *casi completa* afirma que se arregló el color con un filtro; el de una imagen *débil* afirma que se reconocen el marco y los logos.
- El texto del paquete CW siempre dice que la señal es débil y que el mensaje no se ha leído completo.

Compara cada frase con lo que de verdad obtuviste antes de publicarla.

## Video del pase completo

```flujo publicar_pase
a [0,0] dato: resultado.json
b [0,1] paso: _escenas_pase: elegir escenas
c [0,2] decision: ¿Hay alguna escena?
d [1,3] alto: Nada publicable
e [0,4] paso: Unir los audios con pausas de 0,5 s
f [0,5] paso: Dibujar cada fotograma con cursor sobre el espectrograma
g [0,6] externo: ffmpeg codifica H.264 y AAC
h [0,7] paso: Añadir ficha, espectrograma y texto
i [0,8] fin: Carpeta del paquete con sumas SHA-256
a -> b
b -> c
c -> d : no
c -> e : sí
e -> f
f -> g
g -> h
h -> i
```

Orden de las escenas: la mejor imagen SSTV, hasta 2 melodías, el CW analizado, hasta 2 balizas CW de KOSTKA y hasta 3 tramos de CW con deriva (el primero, además, con el audio original). Se deja de añadir cuando la duración superaría unos 88 s. **No hay escenas de telemetría** de AO-73 ni de T.MicroSat-1: si la captura solo tiene esos datos, no hay video.

## Ficha del satélite (`ficha.py`)

Imagen de 1080×1350 que se crea al analizar. Contiene la fotografía de SatNOGS (o un aviso si no hay), identidad, órbita, transmisores, geometría del pase (salida, culminación con elevación, puesta, Doppler) y lo recibido.

- La foto se descarga una vez y queda en caché.
- Los datos de órbita se calculan del TLE de las **referencias** de la app, que puede ser distinto del usado en el análisis; los tiempos del pase sí vienen del análisis.
- Para el apartado «Qué emitió, según lo recibido» la ficha no incluye todavía los resultados de AO-73 ni de T.MicroSat-1; en esas capturas muestra el veredicto.

## El espectrograma

`resultados/espectrograma.png` tiene cuatro paneles: audio, elevación, desfase frente a tu sintonía y planitud espectral. Su título lleva indicativo, locator de 4 caracteres y hora. **La curva de elevación con la hora es información de ubicación**; no lo publiques sin pensarlo.
