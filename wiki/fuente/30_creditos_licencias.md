<!-- grupo: Créditos -->
# Créditos y licencias

RadioPases existe gracias al trabajo de muchas personas y equipos. Esta página dice qué se usa de cada uno, cómo y con qué licencia. Si algo está mal atribuido o falta, abre un reporte y se corrige.

## Partes derivadas de otros trabajos (van dentro de este repositorio)

| Origen | Qué se tomó y qué se cambió | Dónde | Licencia |
|---|---|---|---|
| [satnogs-decoders](https://gitlab.com/librespacefoundation/satnogs/satnogs-decoders), Libre Space Foundation y colaboradores | Nombres, orden y tipos de los campos de telemetría de sputnixusp.ksy, geoscan.ksy, cubebel2.ksy, kostka.ksy y marina.ksy, reescritos en Python. optisat.ksy se cita como comparación | `radiopases/usp.py`, `radiopases/geoscan_tm.py`, `radiopases/cubebel.py`, `radiopases/kostka.py`, `radiopases/kostka_tm.py`, `radiopases/optisat_tm.py` | AGPL-3.0 ([texto](https://github.com/MikeyTap/RadioPases/blob/main/LICENCIAS/AGPL-3.0-satnogs-decoders.txt)) |
| [HADES-SA_SpinnyONE](https://github.com/AMSAT-EA/HADES-SA_SpinnyONE), © AMSAT EA | Formato de paquetes, conversiones de telemetría, revolvedor y clave de la voz; adaptados a Python y **modificados** | `radiopases/so127.py`, `radiopases/so127_tm.py`, `radiopases/so127_voz.py`, `radiopases/hades.py` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), citando a AMSAT EA como fuente |
| [HADESx-Decoder](https://github.com/N6RFM/HADESx-Decoder), © 2026 N6RFM | Referencia del formato de SO-127, UNNE-1B y HADES-L | `so127*.py`, `radiopases/hades.py` | MIT ([texto](https://github.com/MikeyTap/RadioPases/blob/main/LICENCIAS/MIT-HADESx-Decoder.txt)) |
| [AMSAT-EA/UNNE-1B](https://github.com/AMSAT-EA/UNNE-1B), © AMSAT EA | Campos y fórmulas de la telemetría de UNNE-1B; adaptados a Python y **modificados** | `radiopases/hades_tm.py` | GPL-3.0 |

La GPL versión 3 permite combinar este programa con código bajo AGPL versión 3 (sección 13). Las partes derivadas de satnogs-decoders siguen bajo la AGPL: si ofreces una versión modificada como servicio en red, esa licencia te obliga a ofrecer el código a quienes lo usen.

## Formatos y protocolos en los que se basa

Implementaciones propias en Python de formatos publicados por:

- **SSDV**, de Philip Heron (fsphil): [codeberg.org/fsphil/ssdv](https://codeberg.org/fsphil/ssdv) (GPL-3.0). Su código Reed-Solomon es de Phil Karn, KA9Q; `radiopases/rs_ccsds.py` implementa el mismo código CCSDS.
- **KOSTKA (OK0KST)**: equipo YSpace (VUT, Chequia) y la página [cubesat.cz/telemetry-beacons](https://cubesat.cz/telemetry-beacons). Se usan los datos del formato; no se copia texto de la web.
- **AX.25**, **G3RUH**, **KISS**, **SSTV Robot 36**, código morse y Reed-Solomon CCSDS: especificaciones abiertas de la radioafición y del sector espacial.
- **Antena Yagi de 10 elementos**: espaciado de tipo DL6WU; simulada con NEC-2 (PyNEC).

## Programas y bibliotecas que usa (no se incluyen: los instalas tú)

| Proyecto | Autores | Para qué | Licencia |
|---|---|---|---|
| [GNU Radio](https://www.gnuradio.org) | Proyecto GNU Radio | Procesado de señal | GPL-3.0 |
| [gr-satellites](https://github.com/daniestevez/gr-satellites) | Daniel Estévez (EA4GPZ) y colaboradores | Decodificadores, corrección de errores y definiciones de telemetría (entre ellas FUNcube) | GPL-3.0 |
| [CODEC2](https://github.com/drowe67/codec2) | David Rowe (VK5DGR) y colaboradores | Voz de SO-127 y HADES | LGPL-2.1 |
| [PyEphem](https://github.com/brandon-rhodes/pyephem) | Brandon Rhodes; XEphem de Elwood Downey | Cálculo de órbitas | MIT |
| [radioconda](https://github.com/radioconda/radioconda-installer) | Ryan Volz | Instalador del entorno | BSD-3-Clause |
| NumPy, SciPy, Matplotlib, Pillow, PyYAML, Python-Markdown | Sus equipos | Cálculo, figuras, imágenes y wiki | Licencias libres propias |
| [FFmpeg](https://ffmpeg.org) | Equipo FFmpeg | Audio y video | LGPL/GPL |

## Datos y fotografías

- **[SatNOGS DB](https://db.satnogs.org)**, Libre Space Foundation y su comunidad: elementos orbitales, transmisores, datos y fotografías de satélites. Licencia [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). La app los descarga al usarse; **si publicas una ficha o una publicación con esa foto o esos datos, conserva el crédito** y comparte bajo la misma licencia lo que adaptes de ellos.
- La **base de satélites** del wiki se compiló en noviembre de 2026 a partir de [AMSAT](https://status.amsat.org), SatNOGS DB (CC BY-SA 4.0), [Libre Space Community](https://community.libre.space), AMSAT EA, PU4ELT, el UVic Propagation Lab y las páginas de los equipos. Las fuentes exactas están al final del PDF de satélites especiales.

## Gracias

A los equipos que construyen y operan estos satélites, a AMSAT y sus organizaciones hermanas, a la red SatNOGS y a quienes publican sus formatos para que cualquiera pueda escuchar.

Los nombres de satélites, equipos, productos y proyectos pertenecen a sus dueños. RadioPases no está afiliado a ninguno ni cuenta con su aval.

## Asistencia de inteligencia artificial

El código y la documentación se escribieron con ayuda de una inteligencia artificial, bajo la dirección de HJ8MEC. Léelos con criterio.
