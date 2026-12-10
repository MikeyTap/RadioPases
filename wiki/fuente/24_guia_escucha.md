<!-- grupo: Base de satélites -->
# Satélites que cantan, pitan y transmiten datos

Balizas CW, telemetría, música e imágenes SSTV. [PDF completo](anexos/pdf/Satelites-especiales.pdf).

> **Foto fija de noviembre de 2026** (estado revisado entre el 2 y el 14). Los satélites cambian: antes de un pase consulta [AMSAT](https://status.amsat.org) y [SatNOGS](https://db.satnogs.org).

**Estados:** *activo* = reportado en AMSAT esa semana · *activo\** = según boletín o SatNOGS · *esporádico* = solo en campañas · *listado* = en listas de AMSAT sin reporte · *incierto* = histórico o intermitente.

## Qué puede cada equipo

| Señal | Modo | Retevis HA2 | Quansheng UV-K5 | Programa o nota |
|---|---|---|---|---|
| Balizas CW | CW / USB | No | Sí | De oído, CW Decoder o fldigi |
| AFSK 1200 | FM | Sí | Sí | Direwolf o SoundModem |
| BPSK 1200 | USB | No | Sí | FUNcube Dashboard |
| FSK 200 bps (AMSAT-EA) | FM | Sí | Sí | Decodificador de AMSAT-EA |
| Música (400–402 MHz) | FM | Sí | Sí | Fuera de banda de aficionado |
| FSK 200/800 (SO-127) | USB | No | Parcial | Mejor con RTL-SDR |
| SSTV | FM | Sí | Sí | Robot36, MMSSTV o QSSTV |
| GMSK/GFSK 4k8–9k6 | — | No | No | Requiere SDR |

![Mapa de frecuencias](anexos/img/Satelites-especiales_p5.png)

## Balizas CW

Escucha en USB, unos 600–800 Hz por debajo de la frecuencia, y sigue el Doppler.

| Satélite | MHz | Qué transmite | Estado |
|---|---|---|---|
| CO-128 (MARMOTSat) | 145,875 | CW de 2 W con mensaje | Activo |
| FO-126 (OrigamiSat-2) | 437,505 | CW alterna con AFSK 1200 | Activo |
| CAS-2T | 435,710 | CW de telemetría | Activo |
| FO-29 | 435,795 | Baliza del transpondedor | Activo |
| RS-44 | 435,605 | Baliza del transpondedor | Activo |
| LASARsat (OK0LSR) | 436,925 | CW y telemetría 9k6 | Activo |
| KOSTKA (OK0KST) | 436,870 | CW, 9k6 AX.25 y repetidor digital | Activo |
| UNNE-1B (HADES-E2) | 436,888 | CW, FSK 200 y voz CODEC2 | Activo* |
| UmKA-1 (RS40S) | 437,625 | CW a petición o en eventos | Esporádico |
| TO-108 (CAS-6) | 145,910 | Solo portadora | Listado |
| LO-19 | 437,125 | CW o portadora, histórico | Incierto |

Para empezar: CO-128 en 2 m, y FO-29 o RS-44 en 70 cm.

## Telemetría al alcance de un portátil

| Satélite | MHz | Formato | Estado |
|---|---|---|---|
| UO-11 | 145,826 | AFSK 1200 en FM, texto (no AX.25) | Activo |
| AO-73 | 145,935 | BPSK 1200 en USB | Activo |
| FO-126 | 437,505 | AFSK 1200 AX.25 | Activo |
| UNNE-1B | 436,888 | FSK 200 bps | Activo* |
| SO-127 | 436,875 | FSK 200/800: texto, voz e imágenes | Activo* |

## Satélites musicales

| Satélite | MHz | Melodía | Estado |
|---|---|---|---|
| OTP-2 | 400,500 | Tema de Kerbal Space Program | Activo |
| Replicator-2 | 400,500 | «Crazy Frog», cada 3 minutos | Activo |
| T.MicroSat-1 | 401,025 | «Oda a la alegría» | Activo |
| OPTISAT | 400,3575 | «Oda a la alegría» | Activo |
| Out of the Box | 402,360 | «Oda a la alegría» | Activo |
| UmKA-1 | 437,625 | Canción de cuna del dibujo animado Umka | Esporádico |
| T.MicroSat-2 | 401,025 | «Oda a la alegría» | Listado |
| BALKAN-1 | 401,360 | «Oda a la alegría» | Listado |
| EMISAR | 401,334 | «Oda a la alegría» | Listado |
| Flamingo-1 | 401,050 | «Oda a la alegría» | Listado |

## Imágenes SSTV

| Satélite | MHz | Modo | Estado |
|---|---|---|---|
| ISS (ARISS) | 145,800 | PD120, en eventos | Activo |
| RS95S | 436,950 | Robot36 | Activo |
| HC1PX | 437,050 | Robot36 | Activo |
| RS40S (UmKA-1) | 437,625 | Robot36 | Activo |
| RS90S (Luča) | 437,180 | Robot36 en campañas | Activo |
| RS38S | 437,825 | Robot36 | Activo |
| RS18S | 437,350 | Robot36 | Activo |
| RS57S | 436,080 | Robot36 | Activo |
| RS58S | 435,290 | Robot36 | Activo |
| JAMX01 | 435,175 | Robot36 | Activo |
| IO-86 | 435,880 | PD50, órbita casi ecuatorial | Listado |
| RS27S | 436,125 | Robot36 | Listado |
| SONATE-2 | 145,880 | Martin M1 | Listado |

## Fichas

| Satélite | Origen y NORAD | Lo curioso |
|---|---|---|
| Luča (RS90S) | Montenegro · 67287 | Mide radiación cósmica y toma imágenes; SSTV en campañas |
| LASARsat | Chequia · 62391 | De estudiantes de secundaria; órbita de 45°, útil en latitudes bajas |
| KOSTKA | Chequia · 69935 | Hecho por estudiantes (YSpace, Brno) |
| OTP-2 | EE. UU. · 63235 | Banco de pruebas con música entre datos |
| T.MicroSat-1 | Taiwán · 66766 | CubeSat 8U de Tron Future Tech |
| Replicator-2 | Polonia · 69927 | Comparte frecuencia con OTP-2 |
| UmKA-1 | Rusia | Proyecto escolar con telescopio |
| SO-127 (HADES-SA) | España · 68446 | De AMSAT-EA: mensajes, voz CODEC2 e imágenes SSDV |
| CO-128 | Canadá | Baliza CW fuerte en 2 m |

> **Actualización de diciembre de 2026:** con una grabación IQ de RTL-SDR, RadioPases lee de SO-127 imagen, telemetría y voz (ver la [base de satélites](23_base_satelites.md)).

## Operar un pase

1. Predice el pase con TLE recientes (Look4Sat, GPredict) y prioriza los de más de 30°.
2. CW y BPSK en USB; lo demás en FM con silenciador abierto.
3. Corrige el Doppler: empieza por encima (unos 3 kHz en 2 m, 9 kHz en 70 cm) y baja.
4. Apunta y gira la antena si la señal se desvanece.
5. Graba siempre.
6. Reporta en AMSAT o Libre Space.

Las fuentes de cada dato están al final del [PDF](anexos/pdf/Satelites-especiales.pdf).
