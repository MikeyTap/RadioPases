# RadioPases

Aplicación **local** para analizar grabaciones de pases de satélites de radioaficionado. Carga tu grabación y calcula la órbita y el Doppler, busca señales (SSTV, telegrafía, melodías, paquetes), decodifica lo que puede y prepara informes y publicaciones. Todo ocurre en tu computador: no envía ni publica nada por su cuenta.

**Versión 8.5 · beta.** Funciona, pero se ha probado poco: en un solo equipo con Windows y, en muchos satélites, con una sola grabación real. Tus pruebas y reportes ayudan.

## Qué puede leer

| Señal o satélite | Qué obtiene | Necesita IQ | Probado con |
|---|---|---|---|
| SSTV (ISS y otros), telegrafía y melodías de baliza | Imágenes, texto y audio limpio | No | Grabaciones reales |
| SSTV muy débil o cortada | La imagen leída desde la grabación I/Q, en color cuando la señal alcanza | Sí | Pases de RS95S y señal sintética |
| Fotos Geoscan | La foto armada con sus trozos comprobados; lo que falta no se inventa | Sí | Un pase de Geoscan-4 y señal sintética |
| Mensajes de texto en las tramas | El texto o dibujo de letras, y su paquete para publicar | Sí | Luča-1, NIGHTJAR y CubeBel-2 |
| Patrones en las tramas | Relojes, contadores, comprobaciones, texto escondido y mapa de bytes | Sí | Tramas reales de 20 satélites y señal sintética |
| Meteor-M N2-4 y N2-3 (137 MHz, LRPT) | Imagen de la Tierra por canales | I/Q ancha (140 kHz o más) | Un pase de N2-4, con señal débil |
| AO-73, T.MicroSat-1 y 2, OptiSat | Tramas verificadas y telemetría | Sí | Un pase de cada uno |
| CubeBel-2, NIGHTJAR, Geoscan-2, Luča-1, UMKA-1 | Paquetes con CRC y telemetría | Sí | Uno o pocos pases |
| Out of the Box (402,36 MHz) | Paquetes con CRC y fragmentos de la «Oda a la alegría» | Sí | Un pase |
| SO-127 y UNNE-1B | Telemetría, imagen y voz | Sí | Uno o dos pases |
| Imágenes de KOSTKA | La foto SSDV armada con los paquetes que pasan el CRC32; lo que falta queda gris | Sí | Un pase |
| KOSTKA, FO-126, CAS-2T | Balizas, **sin suma de comprobación o con señal débil** | Sí | Un pase |
| Otros satélites FSK/GMSK hasta 9600 baudios con perfil en gr-satellites | Tramas con CRC o Reed-Solomon; en AX.25 G3RUH 4800/9600 hay un segundo lector para señales débiles | Sí | Sobre todo señal sintética |

La lista completa, con lo que se comprobó en cada caso, está en [Satélites soportados](wiki/md/22_satelites_soportados.md).

## Instalación (Windows)

1. Instala [radioconda](https://github.com/ryanvolz/radioconda) para todos los usuarios o en tu carpeta personal.
2. Abre «Radioconda Prompt» y añade las dos herramientas que no trae:

```
conda install -c conda-forge gnuradio-satellites ffmpeg
```

3. Descarga este repositorio (botón **Code → Download ZIP**) y descomprímelo.
4. Doble clic en `INICIAR.bat`.

Probado con gr-satellites 5.8.0 y FFmpeg 9. No hay instrucciones probadas para Linux ni macOS.

## Primeros pasos

1. La app abre en el navegador con un **enlace con clave** (también se ve en la ventana negra). No lo compartas.
2. En **Estación**, escribe tu indicativo, locator, altitud, zona horaria y equipos. El perfil de fábrica es neutro (`N0CALL`, `JJ00`): **cámbialo antes de analizar**, o los satélites saldrán bajo el horizonte.
3. La primera vez hace falta internet: la app descarga los datos orbitales de SatNOGS DB.
4. En **Nueva captura**, sube la grabación, elige el satélite y la frecuencia, y escribe la hora de inicio si el archivo no la trae.

## Qué grabación usar

- **Audio** (`.wav`, `.mp3`, `.m4a` y otros), grabado de un radio FM: sirve para SSTV, telegrafía y melodías.
- **IQ** (banda base): hace falta para casi todos los paquetes de datos. Debe ser un **WAV de 2 canales (I y Q), 48 000 muestras por segundo, con el nombre terminado en `_IQ.wav`**, centrado en la frecuencia del satélite. Puedes subir solo ese archivo.

Cómo obtener la IQ depende de tu programa de SDR: graba la banda base y, si sale a otra velocidad, conviértela a 48 kS/s. Si corriges el Doppler al grabar, la decodificación suele ser mejor. Más detalles en la [guía de uso](wiki/md/02_guia_uso.md).

**Meteor** es la excepción: necesita la I/Q ancha, un WAV estéreo de 140 000 muestras por segundo o más (por ejemplo `METEOR-M2-4_20261213_145903_137900kHz_160ksps.wav`), tal como lo guarda el grabador de banda base.

## Privacidad

- **Las publicaciones muestran tu ciudad y locator de 4 caracteres; el espectrograma del análisis puede mostrar la hora y la elevación.** Las publicaciones de Instagram dicen la altura máxima, la distancia mínima (redondeada a 50 km) y el rumbo (ocho puntos) del pase, para mostrar lo difícil que fue; no llevan la hora. Algunos archivos privados del paquete sí llevan datos exactos. Ver [Seguridad y privacidad](wiki/md/19_seguridad_privacidad.md).
- El informe PDF y el borrador de correo usan un locator de 4 caracteres.
- No subas a internet grabaciones, `pass.json`, `timeline.csv` ni la carpeta `datos/`.
- La app es para un solo equipo: solo escucha en `127.0.0.1`. No la expongas a la red.

## Límites

Solo se da por recibida una trama cuya comprobación de errores cierra. Cuando una señal no la trae, o hubo que corregir bits, la app lo dice. Ver [Pruebas y límites](wiki/md/20_pruebas_limites.md).

## Documentación y ayuda

El [wiki](wiki/md/01_inicio.md) explica el uso, la arquitectura y cada decodificador (también dentro de la app, en la pestaña **Wiki**). Incluye [planos de antenas](wiki/md/25_antenas.md) para recibir (tres yagis y una hélice), con su PDF para imprimir; la última es una yagi de 5 elementos para un perfil metálico, con su simulador en la carpeta `antenas/`. Para reportar errores o proponer mejoras, ver [CONTRIBUTING](CONTRIBUTING.md); para fallos de seguridad, [SECURITY](SECURITY.md).

## Origen y licencia

RadioPases nació en la estación de radioaficionado **HJ8MEC** y se desarrolló con asistencia de inteligencia artificial.

Software libre bajo la **GNU General Public License, versión 3 o posterior**, con un término adicional de atribución (sección 7b): si lo redistribuyes o creas algo a partir de él, conserva la mención **«Basado en RadioPases, proyecto original de HJ8MEC»**. Ver [LICENSE](LICENSE) y [NOTICE](NOTICE), que también reconoce el trabajo de terceros. **Los créditos completos están en [CREDITOS.md](CREDITOS.md).** Se entrega **sin ninguna garantía**.
