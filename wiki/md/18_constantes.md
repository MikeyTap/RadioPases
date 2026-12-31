# Constantes y umbrales

Constantes definidas en mayúsculas al nivel de cada módulo, copiadas del código al generar el wiki (2026-12-31). Los valores largos se recortan.

> Muchos umbrales **no son constantes con nombre**: están escritos dentro de las funciones. Se explican en las páginas de cada algoritmo. Antes de cambiar uno, vuelve a ejecutar las [pruebas y controles](20_pruebas_limites.md): varios se ajustaron contra ruido y contra grabaciones reales.

## `radiopases/acumula.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `DIAS` | 15 | <code>7</code> |

## `radiopases/analyze.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 15 | <code>audio.FS</code> |

## `radiopases/arica2.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 21 | <code>48000</code> |
| `NORAD` | 22 | <code>68796</code> |
| `PASO` | 23 | <code>240</code> |
| `HEX` | 24 | <code>&quot;0123456789ABCDEF&quot;</code> |
| `MORSE` | 25 | <code>{&quot;A&quot;: &quot;.-&quot;, &quot;B&quot;: &quot;-...&quot;, &quot;C&quot;: &quot;-.-.&quot;, &quot;D&quot;: &quot;-..&quot;, &quot;E&quot;: &quot;.&quot;, &quot;F&quot;: &quot;..-.&quot;, &quot;G&quot;: &quot;--.&quot;, &quot;H&quot;: &quot;....&quot;, &quot;I&quot;: &quot;..&quot;…</code> |
| `LARGOS` | 29 | <code>{16: &quot;CW1&quot;, 12: &quot;CW2&quot;, 14: &quot;CW3&quot;}</code> |
| `VARIANTES` | 30 | <code>[(ancho, umbral) for ancho in (15, 25, 35) for umbral in (0.4, 0.55)]</code> |
| `CW1` | 174 | <code>[(&quot;mando&quot;, 4), (&quot;configurado&quot;, 1), (&quot;antena&quot;, 1)] + [(f&quot;s1_{i}&quot;, 1) for i in (1, 2, 3, 4, 5)] + [(f&quot;s2_{i}&quot;…</code> |
| `CW2` | 178 | <code>[(None, 4), (&quot;miniatura&quot;, 1), (&quot;jpeg&quot;, 1), (&quot;gps_nuevo&quot;, 1), (&quot;hora&quot;, 5), (&quot;minuto&quot;, 6), (&quot;segundo&quot;, 6), (N…</code> |
| `CW3` | 179 | <code>[(&quot;t_bateria&quot;, 9), (&quot;calefactor&quot;, 1), (&quot;flujo&quot;, 1)] + [(None, 8), (&quot;ultimo_mando&quot;, 4), (&quot;t_uhf&quot;, 9), (&quot;subi…</code> |

## `radiopases/audio.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 11 | <code>48000</code> |
| `_NOMBRE` | 38 | <code>re.compile(r&quot;(20\d{2})[-_]?(\d{2})[-_]?(\d{2})[T_ -]?(\d{2})[-_:h]?(\d{2})[-_:m]?(\d{2})(?:\.\d+)?\s?(Z(?![…</code> |

## `radiopases/camsat.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 18 | <code>48000</code> |
| `FS_B` | 19 | <code>2000</code> |
| `FS_E` | 20 | <code>500</code> |
| `SATELITES` | 21 | <code>{41847: {&quot;nombre&quot;: &quot;CAS-2T&quot;, &quot;alias&quot;: (&quot;CAS2T&quot;,)}}</code> |
| `N_GRUPOS` | 22 | <code>13</code> |
| `AJUSTES` | 23 | <code>((25, .50), (35, .45), (30, .50), (20, .55), (45, .50), (25, .40), (30, .35), (35, .38))</code> |
| `CORTE_RAYA` | 24 | <code>0.14</code> |
| `CORTE_LETRA` | 24 | <code>0.14</code> |
| `CORTE_PALABRA` | 24 | <code>0.32</code> |
| `SILENCIO_TRAMA` | 24 | <code>3.0</code> |
| `ABREVIADOS` | 25 | <code>{&quot;T&quot;: &quot;0&quot;, &quot;A&quot;: &quot;1&quot;, &quot;U&quot;: &quot;2&quot;, &quot;V&quot;: &quot;3&quot;, &quot;4&quot;: &quot;4&quot;, &quot;E&quot;: &quot;5&quot;, &quot;6&quot;: &quot;6&quot;, &quot;B&quot;: &quot;7&quot;, &quot;D&quot;: &quot;8&quot;, &quot;N&quot;: &quot;9&quot;}</code> |

## `radiopases/canvas.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 22 | <code>48000</code> |
| `BAUD` | 23 | <code>9600</code> |
| `SPS` | 24 | <code>5</code> |
| `NORAD` | 25 | <code>68635</code> |
| `EPOCA` | 26 | <code>dt.datetime(2000, 1, 1)</code> |
| `CABECERA` | 27 | <code>bytes.fromhex(&quot;86829cac82a6609882a6a04040e103f0&quot;)</code> |
| `SPEC` | 29 | <code>&quot;&quot;&quot;fsw_major B&#124;fsw_minor B&#124;fsw_patch B&#124;fsw_image B&#124;seq_auto B&#124;seq_op B&#124;seq_buf_auto H&#124;seq_buf_op H&#124;fp_resp …</code> |
| `CAMPOS` | 30 | <code>[s.split() for s in SPEC.split(&quot;&#124;&quot;)]</code> |
| `FMT` | 31 | <code>&quot;&gt;&quot; + &quot;&quot;.join(c for _, c in CAMPOS)</code> |
| `MODOS` | 33 | <code>{0: &quot;PHOENIX&quot;, 1: &quot;SEGURO&quot;, 2: &quot;NOMINAL&quot;}</code> |
| `SD` | 34 | <code>{0: &quot;apagada&quot;, 1: &quot;encendida&quot;, 11: &quot;lista&quot;, 15: &quot;fallida&quot;}</code> |

## `radiopases/config.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `RAIZ` | 8 | <code>Path(__file__).resolve().parent.parent</code> |
| `DATOS` | 9 | <code>Path(os.environ.get(&quot;RADIOPASES_DATOS&quot;, RAIZ / &quot;datos&quot;))</code> |
| `CAPTURAS` | 10 | <code>DATOS / &quot;capturas&quot;</code> |
| `PUBLICACIONES` | 10 | <code>DATOS / &quot;publicaciones&quot;</code> |
| `ENTRADA` | 10 | <code>DATOS / &quot;entrada&quot;</code> |
| `REFS` | 11 | <code>DATOS / &quot;referencias&quot; / &quot;satnogs&quot;</code> |
| `REGISTRO` | 11 | <code>DATOS / &quot;registro_capturas.csv&quot;</code> |
| `PERFIL` | 11 | <code>DATOS / &quot;perfil.json&quot;</code> |
| `PERFIL_BASE` | 43 | <code>(perfil de ejemplo de la estación; sus valores se omiten en el wiki)</code> |
| `FFMPEG` | 138 | <code>_buscar([&quot;ffmpeg&quot;], [r&quot;Library\bin\ffmpeg.exe&quot;, &quot;bin/ffmpeg&quot;])</code> |
| `FFPROBE` | 139 | <code>_buscar([&quot;ffprobe&quot;], [r&quot;Library\bin\ffprobe.exe&quot;, &quot;bin/ffprobe&quot;])</code> |
| `GRSAT` | 140 | <code>_buscar([&quot;gr_satellites&quot;], [r&quot;Library\bin\gr_satellites.exe&quot;, &quot;bin/gr_satellites&quot;])</code> |

## `radiopases/contactos.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `REVISADO` | 10 | <code>&quot;2026-11-28&quot;</code> |
| `_TRON` | 11 | <code>&quot;tron_satellite@tronfuture.com&quot;</code> |
| `_TRON_FUENTE` | 12 | <code>&quot;https://community.libre.space/t/seeking-uhf-beacon-observations-for-newly-launched-t-microsat-1-98515/14070&quot;</code> |
| `DIRECTORIO` | 14 | <code>[ {&quot;norads&quot;: [69935, 98395], &quot;equipo&quot;: &quot;KOSTKA · YSpace, Universidad Tecnológica de Brno&quot;, &quot;correos&quot;: [{&quot;co…</code> |
| `CORREO` | 39 | <code>re.compile(r&quot;[A-Za-z0-9][A-Za-z0-9._%+-]{0,63}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}&quot;)</code> |
| `BASURA` | 40 | <code>re.compile(r&quot;(@example\.&#124;@sentry&#124;wixpress&#124;\.(png&#124;jpe?g&#124;gif&#124;svg&#124;webp&#124;css&#124;js)$&#124;^(noreply&#124;no-reply)@)&quot;, re.I)</code> |
| `PISTAS` | 41 | <code>re.compile(r&quot;contact&#124;kontakt&#124;about&#124;ham&#124;amateur&#124;radio&#124;receive&#124;reception&#124;report&#124;beacon&#124;team&quot;, re.I)</code> |
| `MAX_PAGINA` | 42 | <code>2 * 1024 * 1024</code> |
| `MAX_PAGINAS` | 43 | <code>7</code> |

## `radiopases/cubebel.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 24 | <code>48000</code> |
| `NORAD` | 25 | <code>57175</code> |
| `F_HZ` | 25 | <code>436_990_000</code> |
| `CABECERA` | 26 | <code>bytes.fromhex(&quot;8aaa62b0b040608aaa6262a6406103f0&quot;)</code> |
| `BANDERA` | 27 | <code>[0, 1, 1, 1, 1, 1, 1, 0]</code> |
| `MIN_VARIANTES` | 28 | <code>3</code> |
| `MAX_CANDIDATAS` | 29 | <code>160</code> |
| `BITS_1` | 30 | <code>90</code> |
| `BITS_2` | 30 | <code>40</code> |

## `radiopases/cw.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 9 | <code>48000</code> |
| `MORSE` | 10 | <code>{&quot;.-&quot;: &quot;A&quot;, &quot;-...&quot;: &quot;B&quot;, &quot;-.-.&quot;: &quot;C&quot;, &quot;-..&quot;: &quot;D&quot;, &quot;.&quot;: &quot;E&quot;, &quot;..-.&quot;: &quot;F&quot;, &quot;--.&quot;: &quot;G&quot;, &quot;....&quot;: &quot;H&quot;, &quot;..&quot;: &quot;I&quot;…</code> |

## `radiopases/cwglide.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NPERSEG` | 12 | <code>2048</code> |
| `HOP` | 12 | <code>480</code> |
| `DT` | 13 | <code>HOP / FS</code> |
| `FMIN` | 14 | <code>350</code> |
| `FMAX` | 14 | <code>2800</code> |

## `radiopases/digital.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 9 | <code>48000</code> |

## `radiopases/entrada.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `MAX_BYTES` | 10 | <code>2 * 1024 ** 3</code> |
| `PARTE` | 20 | <code>re.compile(r&quot;^(.*?)_\d+_(datos&#124;audio&#124;baseband)(?: ?\(\d+\))?$&quot;, re.I)</code> |

## `radiopases/ficha.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `BG` | 12 | <code>(14, 12, 18)</code> |
| `AC` | 12 | <code>(56, 189, 248)</code> |
| `OR` | 12 | <code>(255, 214, 120)</code> |
| `FG` | 12 | <code>(235, 235, 240)</code> |
| `MU` | 12 | <code>(150, 150, 165)</code> |
| `AM` | 12 | <code>(251, 191, 36)</code> |
| `MEDIA` | 13 | <code>(&quot;https://db-satnogs.freetls.fastly.net/media/&quot;, &quot;https://db.satnogs.org/media/&quot;)</code> |
| `PAISES` | 14 | <code>{&quot;JP&quot;: &quot;Japón&quot;, &quot;CZ&quot;: &quot;Chequia&quot;, &quot;US&quot;: &quot;EE. UU.&quot;, &quot;DE&quot;: &quot;Alemania&quot;, &quot;CO&quot;: &quot;Colombia&quot;, &quot;FR&quot;: &quot;Francia&quot;, &quot;IN&quot;…</code> |

## `radiopases/fm_ventanas.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 12 | <code>48000</code> |

## `radiopases/funcube.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NORAD` | 16 | <code>39444</code> |
| `FS` | 17 | <code>9600</code> |
| `SYMS` | 18 | <code>1200.0</code> |
| `CAMPOS` | 193 | <code>[(&quot;Batería&quot;, &quot;eps.batteryvoltage&quot;, 1000, &quot;V&quot;, 3), (&quot;Temperatura de batería&quot;, &quot;eps.batterytemp&quot;, 1, &quot;°C&quot;, 0)…</code> |
| `EN` | 199 | <code>[&quot;Battery voltage&quot;, &quot;Battery temperature&quot;, &quot;Total solar panel current&quot;, &quot;System current&quot;, &quot;5 V rail&quot;, &quot;3.3 …</code> |

## `radiopases/geoscan.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 15 | <code>48000</code> |
| `SATELITES` | 16 | <code>{61785: {&quot;nombre&quot;: &quot;RTU MIREA1&quot;, &quot;alias&quot;: (&quot;RTUMIREA1&quot;, &quot;RS51S&quot;), &quot;f_hz&quot;: 436_200_000}}</code> |
| `CORTES_HZ` | 19 | <code>(6000, 7500, 10000)</code> |
| `TROZO` | 72 | <code>54</code> |

## `radiopases/geoscan_debil.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS_IQ` | 15 | <code>48000</code> |
| `UP` | 16 | <code>4</code> |
| `FS` | 16 | <code>FS_IQ * UP</code> |
| `T` | 16 | <code>20</code> |
| `MARGEN_HORA_S` | 17 | <code>300</code> |
| `MAX_RAFAGAS` | 18 | <code>40</code> |
| `BALIZA` | 19 | <code>bytes.fromhex(&quot;848a&quot;)</code> |
| `OTRO` | 20 | <code>bytes.fromhex(&quot;0c984605bd42&quot;)</code> |
| `_TABLA` | 36 | <code>[]</code> |
| `UNOS` | 101 | <code>[i for i in range(8) if i &amp; 2]</code> |
| `CEROS` | 101 | <code>[i for i in range(8) if not i &amp; 2]</code> |

## `radiopases/geoscan_foto.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FI` | 15 | <code>48000</code> |
| `UP` | 16 | <code>4</code> |
| `FS` | 17 | <code>FI * UP</code> |
| `RB` | 18 | <code>9600.0</code> |
| `SPB` | 19 | <code>FS / RB</code> |
| `TAM` | 20 | <code>74</code> |
| `TROZO` | 21 | <code>54</code> |
| `PERIODO` | 22 | <code>0.07573</code> |
| `VENTANAS` | 23 | <code>(0.02, 0.012, 0.06)</code> |
| `_SINC` | 24 | <code>np.unpackbits(np.frombuffer(bytes.fromhex(&quot;AAAA930B51DE&quot;), np.uint8)).astype(float) * 2 - 1</code> |
| `_MEZCLA` | 25 | <code>pn9(TAM)</code> |

## `radiopases/geoscan_tm.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FORMATO` | 12 | <code>&quot;&lt;BIBBHHHHHbbHBHHBbbbbBBBBBIBHHbbBBBBBbBH&quot;</code> |
| `CAMPOS` | 13 | <code>(&quot;beacon_id eps_timestamp eps_mode eps_switch_count consumo_ma paneles_ma celda_media_mv celda_total_mv sis…</code> |
| `ETIQUETAS` | 18 | <code>((&quot;eps_mode&quot;, &quot;Modo de energía&quot;, &quot;&quot;), (&quot;consumo_ma&quot;, &quot;Corriente de consumo&quot;, &quot;mA&quot;), (&quot;paneles_ma&quot;, &quot;Corrien…</code> |
| `NOMBRES` | 27 | <code>{&quot;eps_mode&quot;: {0: &quot;inicio&quot;, 2: &quot;seguro&quot;, 3: &quot;normal&quot;}, &quot;adcs_modo&quot;: {0: &quot;apagado&quot;, 1: &quot;B-Dot&quot;, 2: &quot;tres ejes&quot;}}</code> |

## `radiopases/gmsk_coherente.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 17 | <code>48000</code> |
| `U` | 18 | <code>4</code> |
| `FC_MAX` | 19 | <code>8000.0</code> |
| `MAX_CANDIDATAS` | 20 | <code>90</code> |
| `BANDERA` | 21 | <code>bytes([0, 1, 1, 1, 1, 1, 1, 0])</code> |

## `radiopases/hades.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NOMBRES_UNNE` | 16 | <code>{1: &quot;Energía&quot;, 2: &quot;Temperaturas&quot;, 3: &quot;Estado&quot;, 4: &quot;Estadísticas de energía&quot;, 5: &quot;Estadísticas de temperatur…</code> |
| `NOMBRES_L` | 19 | <code>{3: &quot;Estado&quot;, 7: &quot;Experimento Lofith&quot;, 8: &quot;Despliegue de antena&quot;, 9: &quot;Energía detallada&quot;, 12: &quot;Efemérides&quot;,…</code> |
| `NOMBRES_EN` | 20 | <code>{1: &quot;Power&quot;, 2: &quot;Temperatures&quot;, 3: &quot;Status&quot;, 4: &quot;Power statistics&quot;, 5: &quot;Temperature statistics&quot;, 6: &quot;Sun se…</code> |
| `LARGOS_UNNE` | 22 | <code>{1: 31, 2: 17, 3: 29, 4: 35, 5: 27, 6: 135, 8: 31, 9: 123, 10: 17, 12: 64, 14: 38}</code> |
| `LARGOS_L` | 23 | <code>{1: 31, 2: 17, 3: 41, 4: 35, 5: 27, 7: 23, 8: 31, 9: 123, 11: 37, 12: 64, 14: 38, 15: 101}</code> |
| `SATELITES` | 25 | <code>{ 101101: {&quot;nombre&quot;: &quot;UNNE-1B (SO-131)&quot;, &quot;base&quot;: &quot;UNNE-1B&quot;, &quot;alias&quot;: (&quot;UNNE1B&quot;, &quot;HADESE2&quot;, &quot;SO131&quot;), &quot;f_hz&quot;…</code> |

## `radiopases/hades_tm.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `LARGOS` | 12 | <code>{1: 29, 2: 15, 3: 27, 4: 33, 5: 25, 10: 15, 14: 36}</code> |
| `CAUSAS` | 13 | <code>[&quot;desconocida&quot;, &quot;bajo consumo&quot;, &quot;vigilante de ventana&quot;, &quot;vigilante independiente&quot;, &quot;por programa&quot;, &quot;encendi…</code> |
| `BATERIA` | 15 | <code>[&quot;llena (4,2 V)&quot;, &quot;cargada (3,55 a 4,2 V)&quot;, &quot;a medias (3,3 a 3,55 V)&quot;, &quot;baja (3,2 a 3,3 V)&quot;, &quot;muy baja (2,5…</code> |
| `TRANSPONDEDOR` | 17 | <code>[&quot;apagado&quot;, &quot;repetidor FM&quot;, &quot;FSK regenerativo&quot;]</code> |
| `SERIES` | 18 | <code>[(&quot;Pico de señal recibida&quot;, &quot;dB&quot;), (&quot;Ruido más frecuente&quot;, &quot;dB&quot;), (&quot;Voltaje de batería&quot;, &quot;V&quot;), (&quot;Temperatur…</code> |
| `SENSORES` | 20 | <code>[&quot;Panel A&quot;, &quot;Panel B&quot;, &quot;Panel C&quot;, &quot;Panel D&quot;, None, &quot;Fuente de energía&quot;, &quot;Transmisor&quot;, &quot;Transmisor (2.º sens…</code> |
| `FUNCIONES` | 140 | <code>{1: _energia, 2: _temperaturas, 3: _estado, 4: _energia_estadisticas, 5: _temperatura_estadisticas, 10: _ju…</code> |

## `radiopases/informe.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `E` | 13 | <code>html.escape</code> |
| `_SO_EN` | 24 | <code>((&quot;Reloj del satélite&quot;, &quot;Satellite clock&quot;), (&quot;Encendido sin reiniciar&quot;, &quot;Uptime&quot;), (&quot;Arranques&quot;, &quot;Boot coun…</code> |

## `radiopases/iq_generico.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 17 | <code>48000</code> |
| `FC_MAX` | 18 | <code>8000</code> |
| `PUNTAJE_MIN` | 19 | <code>12.0</code> |

## `radiopases/kostka.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NORAD` | 16 | <code>69935</code> |
| `INDICATIVO` | 17 | <code>&quot;OK0KST&quot;</code> |
| `BAUD` | 18 | <code>9600</code> |
| `FS` | 19 | <code>48000</code> |
| `DT` | 29 | <code>0.005</code> |
| `AJUSTES` | 153 | <code>[(bw, k) for bw in (35.0, 45.0, 60.0, 80.0) for k in (0.25, 0.32, 0.4, 0.5)]</code> |
| `_TABLA` | 237 | <code>[]</code> |
| `_T` | 403 | <code>0.01</code> |
| `_MRG` | 404 | <code>[_c(&quot;id&quot;, &quot;Tipo&quot;), _c(&quot;uptime&quot;, &quot;Encendido desde el último arranque&quot;, &quot;s&quot;), _c(&quot;uptime_tot&quot;, &quot;Encendido tot…</code> |
| `_OBC` | 408 | <code>[_c(&quot;sys_stat&quot;, &quot;Estado del sistema&quot;), _c(&quot;opmode&quot;, &quot;Modo de operación&quot;), _c(&quot;cpu&quot;, &quot;Uso de CPU&quot;, &quot;%&quot;), _c(…</code> |
| `_EPS` | 410 | <code>[_c(&quot;uptime&quot;, &quot;Encendido desde el reinicio&quot;, &quot;s&quot;), _c(&quot;uptime_tot&quot;, &quot;Encendido total&quot;, &quot;s&quot;), _c(&quot;reset_cnt&quot;…</code> |
| `_SOL_N` | 413 | <code>[f&quot;temp_{a}&quot; for a in (&quot;xp&quot;, &quot;xn&quot;, &quot;yp&quot;, &quot;yn&quot;, &quot;zp&quot;)] + [f&quot;volt_{a}&quot; for a in (&quot;xp&quot;, &quot;xn&quot;, &quot;yp&quot;, &quot;yn&quot;, &quot;zp&quot;)]</code> |

## `radiopases/kostka_debil.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 24 | <code>48000</code> |
| `BAUD` | 24 | <code>9600</code> |
| `UP` | 24 | <code>4</code> |
| `SPS` | 24 | <code>FS * UP // BAUD</code> |
| `PER` | 25 | <code>2 ** 17 - 1</code> |
| `NFFT` | 25 | <code>1 &lt;&lt; 17</code> |
| `MAX_CANDIDATAS` | 26 | <code>14</code> |
| `UMBRAL_RAFAGA` | 27 | <code>75</code> |
| `UMBRAL_CABECERA` | 28 | <code>35</code> |
| `MARGEN_FALSO` | 29 | <code>1.15</code> |
| `INDICATIVO_FALSO` | 30 | <code>&quot;OK9ZZZ&quot;</code> |
| `VENTANA` | 31 | <code>(0.09, 0.075)</code> |
| `PREFIJOS` | 32 | <code>re.compile(r&quot;^(U,\d{3,},\d{3,},\d&#124;(OBC&#124;EPS&#124;SOL),-?\d+,-?\d+)&quot;)</code> |
| `CONFIGS` | 34 | <code>[(0.015, 0.0001, 0.0, 0), (0.03, 0.0004, 0.0, 0), (0.0, 0.0, 0.0, 0), (0.03, 0.0004, 1.5, 1), (0.015, 0.000…</code> |
| `ALFA` | 36 | <code>&quot;0123456789,ABCDEFGHIJKLMNOPQRSTUVWXYZ- .\r\n&quot;</code> |
| `_PRIOR` | 37 | <code>np.log(np.r_[np.full(10, 0.070), [0.22], np.full(29, 0.08 / 29), 0.0015, 0.0015]).astype(np.float32)</code> |
| `_CODES` | 38 | <code>np.array([ord(c) for c in ALFA], np.int64)</code> |

## `radiopases/kostka_imagen.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FORMATO` | 9 | <code>ssdv.Formato(b&quot;\x55\x66\xce\x63\xfa\x1c&quot;, 196)</code> |

## `radiopases/kostka_pase.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NOMBRES` | 13 | <code>{&quot;uptime_min&quot;: (&quot;U&quot;, &quot;Tiempo total encendido&quot;, &quot;min&quot;), &quot;reinicios&quot;: (&quot;R&quot;, &quot;Reinicios del radio&quot;, &quot;&quot;), &quot;temp…</code> |
| `EN` | 15 | <code>{&quot;uptime_min&quot;: &quot;total uptime (min)&quot;, &quot;reinicios&quot;: &quot;radio resets&quot;, &quot;temp_mcu_c&quot;: &quot;MCU temperature (degC)&quot;, &quot;…</code> |

## `radiopases/kostka_tm.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `CAMPOS` | 17 | <code>{ &quot;Tipo&quot;: (&quot;Type&quot;, &quot;Tipo de mensaje de la baliza&quot;, &quot;Beacon message type&quot;), &quot;Encendido desde el último arran…</code> |
| `TIPOS` | 54 | <code>{&quot;U&quot;: (&quot;Transceptor UHF (U)&quot;, &quot;UHF transceiver (U)&quot;, &quot;📡&quot;), &quot;MRG&quot;: (&quot;Transceptor UHF (MRG)&quot;, &quot;UHF transceive…</code> |
| `ORDEN` | 57 | <code>[&quot;U&quot;, &quot;MRG&quot;, &quot;OBC&quot;, &quot;EPS&quot;, &quot;SOL&quot;]</code> |
| `EN_VALOR` | 58 | <code>{&quot;firme&quot;: &quot;firm&quot;, &quot;probable&quot;: &quot;probable&quot;, &quot;dudoso&quot;: &quot;doubtful&quot;, &quot;verificada&quot;: &quot;CRC-verified&quot;}</code> |
| `OCULTOS` | 173 | <code>(&quot;Último usuario del digipeater&quot;, &quot;Tipo&quot;, &quot;Temporizador de vigilancia de tierra&quot;)</code> |

## `radiopases/lrpt.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `ASM` | 30 | <code>0x1ACFFC1D</code> |
| `SPS` | 31 | <code>4</code> |
| `BLOQUE` | 32 | <code>1024 * SPS</code> |
| `SUAVIZADO` | 33 | <code>17</code> |
| `UMBRAL_RAYA` | 34 | <code>1.6</code> |
| `VARIANTES` | 273 | <code>[(d, c, g, r) for d in (0, 1) for c in (0, 1) for g in (0, 1) for r in (0, 1, -1)]</code> |
| `TRAMO` | 274 | <code>72000 * 4</code> |
| `MARGEN` | 275 | <code>16384</code> |
| `NORADS` | 567 | <code>{59051: &quot;METEOR M2-4&quot;, 57166: &quot;METEOR M2-3&quot;}</code> |

## `radiopases/marina.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NORAD` | 26 | <code>69920</code> |
| `FS` | 27 | <code>48000</code> |
| `INDICATIVO` | 28 | <code>&quot;OM9MAR&quot;</code> |
| `MORSE` | 29 | <code>{&quot;.-&quot;: &quot;A&quot;, &quot;-...&quot;: &quot;B&quot;, &quot;-.-.&quot;: &quot;C&quot;, &quot;-..&quot;: &quot;D&quot;, &quot;.&quot;: &quot;E&quot;, &quot;..-.&quot;: &quot;F&quot;, &quot;--.&quot;: &quot;G&quot;, &quot;....&quot;: &quot;H&quot;, &quot;..&quot;: &quot;I&quot;…</code> |
| `BALIZA` | 33 | <code>re.compile(r&quot;DE OM9MAR = U(\d+)R(\d+)T(\d+)P(\d+) AR&quot;)</code> |

## `radiopases/marina_cw.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 16 | <code>marina.FS</code> |
| `TONO` | 17 | <code>700</code> |
| `PX` | 18 | <code>150</code> |

## `radiopases/marina_imagen.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `PNG` | 21 | <code>b&quot;\x89PNG\r\n\x1a\n&quot;</code> |
| `TROZO` | 22 | <code>128</code> |
| `GRIS` | 23 | <code>((60, 60, 60), (80, 80, 80))</code> |

## `radiopases/melodia.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 15 | <code>48000</code> |
| `FMIN` | 16 | <code>280</code> |
| `FMAX` | 16 | <code>2600</code> |
| `NPERSEG` | 17 | <code>4096</code> |
| `HOP` | 17 | <code>512</code> |
| `IQ_VENTANA` | 95 | <code>12000</code> |
| `IQ_PASO` | 95 | <code>960</code> |
| `IQ_UMBRAL` | 95 | <code>20.0</code> |

## `radiopases/mensajes.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `SECCIONES` | 11 | <code>(&quot;usp&quot;, &quot;geoscan&quot;, &quot;iqfsk&quot;, &quot;tmicrosat&quot;, &quot;nightjar&quot;, &quot;cubebel&quot;, &quot;ootb&quot;, &quot;canvas&quot;, &quot;uvsq&quot;, &quot;funcube&quot;, &quot;optis…</code> |
| `DE_TERCEROS` | 13 | <code>(&quot;kostka&quot;,)</code> |
| `TROZO` | 14 | <code>re.compile(r&quot;[\x20-\x7e\r\n\t¡-ÿЀ-ӿ]{16,}&quot;)</code> |
| `TRADUCCIONES` | 16 | <code>{&quot;HAPPYBIRTHDAYTOME&quot;: &quot;¡Feliz cumpleaños para mí!&quot;, &quot;HELLOTHISISNIGHTJAR&quot;: &quot;Hola, soy Nightjar.&quot;}</code> |

## `radiopases/nightjar.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 19 | <code>48000</code> |
| `SPS` | 20 | <code>10</code> |
| `NORAD` | 21 | <code>60535</code> |
| `F_HZ` | 21 | <code>435_350_000</code> |
| `CICLO_S` | 22 | <code>17.035</code> |
| `BANDERA` | 23 | <code>[0, 1, 1, 1, 1, 1, 1, 0]</code> |

## `radiopases/ootb.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 21 | <code>48000</code> |
| `NORAD` | 22 | <code>68428</code> |
| `F_HZ` | 22 | <code>402_360_000</code> |
| `U` | 23 | <code>4</code> |
| `BAUDIOS` | 24 | <code>9600</code> |
| `DESFASE_TIPICO` | 25 | <code>-2800.0</code> |
| `CABECERA` | 26 | <code>bytes.fromhex(&quot;fef16e90a0bca56afad1c37f&quot;)</code> |
| `SINCRO` | 27 | <code>np.array([int(c) for c in &quot;10101010&quot; * 3 + &quot;01111110&quot;], np.float64) * 2 - 1</code> |
| `MIN_VARIANTES` | 28 | <code>3</code> |
| `DUDOSOS` | 29 | <code>10</code> |
| `MAX_RAFAGAS` | 30 | <code>60</code> |
| `NOTAS` | 31 | <code>(392.0, 440.0, 493.9, 523.3, 587.3)</code> |

## `radiopases/optisat.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NORADS` | 17 | <code>(68418,)</code> |
| `FS` | 18 | <code>48000</code> |
| `F_SAT` | 19 | <code>400_356_000</code> |
| `HDR` | 20 | <code>bytes.fromhex(&quot;8aa68ea66062e0828486888a8ce103f0&quot;)</code> |
| `MARCA` | 21 | <code>b&quot;\x11\x01\x33&quot;</code> |
| `MAX_CANDIDATAS` | 22 | <code>45</code> |
| `UMBRAL_CABECERA` | 23 | <code>45</code> |

## `radiopases/optisat_tm.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `MARCA` | 19 | <code>b&quot;\x11\x01\x33&quot;</code> |
| `ENCABEZADO` | 20 | <code>7</code> |
| `SALTO_RAFAGA_S` | 21 | <code>5.0</code> |

## `radiopases/origami.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 20 | <code>48000</code> |
| `FS_B` | 21 | <code>2000</code> |
| `FS_E` | 22 | <code>500</code> |
| `SATELITES` | 23 | <code>{68795: {&quot;nombre&quot;: &quot;FO-126 (OrigamiSat-2)&quot;, &quot;alias&quot;: (&quot;FO126&quot;, &quot;ORIGAMISAT2&quot;)}}</code> |
| `N_BYTES` | 24 | <code>28</code> |
| `ANCHOS_HZ` | 25 | <code>(18, 25, 35, 50)</code> |
| `UMBRALES` | 25 | <code>(0.40, 0.47, 0.54, 0.62)</code> |
| `BUSCA_HZ` | 26 | <code>1500.0</code> |
| `TOL_HORA_S` | 27 | <code>120</code> |
| `MORSE` | 28 | <code>{&#x27;.-&#x27;: &#x27;A&#x27;, &#x27;-...&#x27;: &#x27;B&#x27;, &#x27;-.-.&#x27;: &#x27;C&#x27;, &#x27;-..&#x27;: &#x27;D&#x27;, &#x27;.&#x27;: &#x27;E&#x27;, &#x27;..-.&#x27;: &#x27;F&#x27;, &#x27;--.&#x27;: &#x27;G&#x27;, &#x27;....&#x27;: &#x27;H&#x27;, &#x27;..&#x27;: &#x27;I&#x27;…</code> |

## `radiopases/paralelo.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NUCLEOS` | 12 | <code>max(1, min(8, (os.cpu_count() or 2) - 2))</code> |

## `radiopases/patrones.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `MIN_TRAMAS` | 27 | <code>6</code> |
| `PISO` | 28 | <code>10.0</code> |
| `CONTROLES` | 29 | <code>3</code> |
| `CANDIDATO` | 30 | <code>re.compile(rb&quot;[A-Za-z][A-Za-z ,.&#x27;!?:-]{8,}[A-Za-z.!?]&quot;)</code> |
| `FIRMAS` | 31 | <code>{&quot;JPEG&quot;: b&quot;\xff\xd8\xff&quot;, &quot;PNG&quot;: b&quot;\x89PNG\r\n\x1a\n&quot;, &quot;GIF&quot;: b&quot;GIF89a&quot;, &quot;WEBP&quot;: b&quot;WEBPVP8&quot;, &quot;GZIP&quot;: b&quot;\x1f…</code> |
| `_ALFA` | 33 | <code>&quot;abcdefghijklmnopqrstuvwxyz &quot;</code> |
| `SUMAS` | 93 | <code>{ &quot;suma de 8 bits&quot;: (1, &quot;big&quot;, lambda d: sum(d) &amp; 255), &quot;XOR de 8 bits&quot;: (1, &quot;big&quot;, lambda d: int(np.bitwis…</code> |

## `radiopases/perfiles.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `G3` | 12 | <code>&quot;AX.25 G3RUH&quot;</code> |
| `_GEOSCAN` | 13 | <code>[(9600, 2400, &quot;GEOSCAN&quot;), (9600, 4800, &quot;GEOSCAN&quot;)]</code> |
| `EXTRA` | 16 | <code>{ 64880: (&quot;Geoscan-1&quot;, 435.970, _GEOSCAN, 74), 64890: (&quot;Geoscan-2&quot;, 436.160, _GEOSCAN, 74), 64893: (&quot;Geosca…</code> |

## `radiopases/plantilla.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `W` | 23 | <code>1080</code> |
| `H` | 23 | <code>1350</code> |
| `FPS` | 23 | <code>25</code> |
| `BG` | 24 | <code>(14, 12, 18)</code> |
| `ORO` | 24 | <code>(255, 214, 120)</code> |
| `TXT` | 24 | <code>(235, 235, 235)</code> |
| `GRIS` | 24 | <code>(180, 180, 190)</code> |
| `CURSOR` | 24 | <code>(120, 255, 160)</code> |
| `CAJA` | 24 | <code>(30, 27, 38)</code> |
| `CAJA_VISUAL` | 25 | <code>(60, 340, 1020, 1000)</code> |
| `_PASE` | 35 | <code>contextvars.ContextVar(&quot;pase&quot;, default=None)</code> |
| `_PUNTOS` | 36 | <code>(&quot;N&quot;, &quot;NE&quot;, &quot;E&quot;, &quot;SE&quot;, &quot;S&quot;, &quot;SO&quot;, &quot;O&quot;, &quot;NO&quot;)</code> |

## `radiopases/publicar_camsat.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `DUR_CW` | 18 | <code>39.0</code> |
| `NOTA` | 19 | <code>&quot;Sin suma de comprobación; no sé qué mide cada grupo.&quot;</code> |

## `radiopases/publicar_canvas.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `VE` | 17 | <code>(74, 222, 128)</code> |
| `AM` | 18 | <code>(251, 191, 36)</code> |
| `RO` | 19 | <code>(251, 113, 133)</code> |

## `radiopases/publicar_datos.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 21 | <code>48000</code> |
| `W` | 22 | <code>1080</code> |
| `H` | 22 | <code>1350</code> |
| `BG` | 23 | <code>(14, 12, 18)</code> |
| `OR` | 23 | <code>(255, 214, 120)</code> |
| `FG` | 23 | <code>(240, 240, 244)</code> |
| `MU` | 23 | <code>(150, 150, 165)</code> |
| `AZ` | 23 | <code>(56, 189, 248)</code> |
| `VE` | 24 | <code>(110, 230, 140)</code> |
| `AM` | 24 | <code>(255, 176, 64)</code> |
| `CAJA` | 24 | <code>(26, 24, 34)</code> |
| `ANTES` | 25 | <code>0.45</code> |
| `DESPUES` | 25 | <code>0.75</code> |
| `MAX_RAFAGAS` | 26 | <code>8</code> |
| `COLOR_SUB` | 249 | <code>{&quot;U&quot;: (56, 189, 248), &quot;MRG&quot;: (56, 189, 248), &quot;OBC&quot;: (167, 139, 250), &quot;EPS&quot;: (250, 204, 21), &quot;SOL&quot;: (251, 14…</code> |
| `FILA` | 250 | <code>(22, 20, 30)</code> |
| `FPS` | 251 | <code>25</code> |
| `T_FILA0` | 252 | <code>0.3</code> |
| `T_FILA` | 252 | <code>0.2</code> |

## `radiopases/publicar_fm.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `MIN_VOCES` | 16 | <code>2</code> |
| `MIN_SEGUNDOS` | 16 | <code>8</code> |
| `MAX_VIDEO` | 17 | <code>90.0</code> |
| `FS` | 18 | <code>48000</code> |

## `radiopases/publicar_geoscan.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `TEXTOS` | 11 | <code>{ &quot;geoscan&quot;: {&quot;quien&quot;: &quot;Un CubeSat de la empresa rusa Geoscan&quot;, &quot;como&quot;: &quot;Transmite telemetría digital a 960…</code> |

## `radiopases/publicar_marina.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `MIN_FILAS` | 18 | <code>24</code> |
| `FS` | 19 | <code>48000</code> |
| `DUR` | 20 | <code>12.0</code> |
| `DUR_MENSAJE` | 21 | <code>22.0</code> |
| `TRADUCCIONES` | 23 | <code>{&quot;If you can hear me, you are not alone. Happy holidays!&quot;: &quot;Si puedes oírme, no estás solo. ¡Felices fiesta…</code> |

## `radiopases/publicar_meteor.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `MIN_FILAS` | 15 | <code>80</code> |
| `FS` | 16 | <code>48000</code> |
| `DUR` | 17 | <code>20.0</code> |

## `radiopases/publicar_origami.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `VE` | 17 | <code>(74, 222, 128)</code> |
| `CAJA` | 18 | <code>(30, 27, 38)</code> |
| `FPS` | 19 | <code>25</code> |
| `DUR_CW` | 20 | <code>45.0</code> |
| `INDICATIVO` | 21 | <code>&quot;JS1YRU ORIGAMI2&quot;</code> |
| `NOTA` | 22 | <code>&quot;Sin suma de comprobación; significado de los datos deducido, no oficial.&quot;</code> |

## `radiopases/publicar_so127.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `VE` | 20 | <code>(74, 222, 128)</code> |
| `AM` | 21 | <code>(251, 191, 36)</code> |
| `LI` | 22 | <code>(167, 139, 250)</code> |
| `RO` | 23 | <code>(251, 113, 133)</code> |
| `CAJA` | 24 | <code>(30, 27, 38)</code> |
| `FPS` | 25 | <code>25</code> |
| `FS` | 26 | <code>48000</code> |

## `radiopases/publicar_texto.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 19 | <code>48000</code> |
| `INTRO` | 20 | <code>4.0</code> |
| `ESCRIBE` | 20 | <code>12.0</code> |
| `QUIETO` | 20 | <code>6.0</code> |
| `LAMINA` | 20 | <code>4.0</code> |

## `radiopases/publicar_voz.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `MIN_PAQUETES` | 18 | <code>8</code> |
| `FS` | 19 | <code>48000</code> |
| `BLANCO` | 20 | <code>T.TXT</code> |
| `GRIS` | 20 | <code>T.GRIS</code> |
| `ORO` | 20 | <code>T.ORO</code> |
| `VERDE` | 20 | <code>T.CURSOR</code> |
| `REF_QUIJOTE` | 23 | <code>tuple(bytes.fromhex(h) for h in ( &quot;758088c90aecfbcefcc3abd91e3530d85e1a274abc76159d6e6e07deaa5a19b55ca40d&quot;,…</code> |
| `SATS` | 66 | <code>{ 101101: ((&quot;Quién&quot;, &quot;Satélite de AMSAT-EA, radioaficionados de España&quot;), (&quot;Tamaño&quot;, &quot;PocketQube 1,5P: unos…</code> |

## `radiopases/publish.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `DEST` | 13 | <code>{&quot;ISS&quot;: 25544}</code> |

## `radiopases/rs_ccsds.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NROOTS` | 10 | <code>32</code> |
| `FCR` | 10 | <code>112</code> |
| `PRIM` | 10 | <code>11</code> |
| `EXP` | 12 | <code>[0] * 512</code> |
| `LOG` | 13 | <code>[0] * 256</code> |

## `radiopases/sat.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `URL` | 10 | <code>{&quot;satellites.json&quot;: &quot;https://db.satnogs.org/api/satellites/?format=json&quot;, &quot;transmitters.json&quot;: &quot;https://db.…</code> |
| `ORBITA_MUY_BAJA` | 196 | <code>16.0</code> |

## `radiopases/server.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `WEB` | 12 | <code>C.RAIZ / &quot;web&quot;</code> |
| `WIKI` | 12 | <code>C.RAIZ / &quot;wiki&quot; / &quot;html&quot;</code> |
| `TRABAJOS` | 12 | <code>{}</code> |
| `CANDADO` | 12 | <code>threading.Lock()</code> |
| `CLAVE` | 13 | <code>secrets.token_urlsafe(32)</code> |
| `MAX_TERMINADOS` | 14 | <code>20</code> |
| `MAX_SUBIDA` | 15 | <code>4 * 1024 ** 3</code> |
| `MAX_JSON` | 15 | <code>2 * 1024 ** 2</code> |
| `EXT_SUBIDA` | 16 | <code>{&quot;.wav&quot;, &quot;.m4a&quot;, &quot;.mp3&quot;, &quot;.mp4&quot;, &quot;.flac&quot;, &quot;.ogg&quot;, &quot;.oga&quot;, &quot;.opus&quot;, &quot;.aac&quot;, &quot;.wma&quot;, &quot;.amr&quot;, &quot;.3gp&quot;, &quot;.webm&quot;,…</code> |
| `RESERVADOS` | 18 | <code>{&quot;CON&quot;, &quot;PRN&quot;, &quot;AUX&quot;, &quot;NUL&quot;} &#124; {f&quot;{p}{n}&quot; for p in (&quot;COM&quot;, &quot;LPT&quot;) for n in range(1, 10)}</code> |
| `SIN_CLAVE` | 19 | <code>&quot;Falta la clave de esta sesión. Cierra esta pestaña y abre el enlace que muestra la ventana negra de RadioP…</code> |

## `radiopases/so127.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 30 | <code>48000</code> |
| `BAUD` | 31 | <code>800</code> |
| `SEP` | 32 | <code>1600.0</code> |
| `SPS` | 33 | <code>FS // BAUD</code> |
| `SATELITES` | 34 | <code>{68446: {&quot;nombre&quot;: &quot;SO-127 (HADES-SA)&quot;, &quot;alias&quot;: (&quot;HADESSA&quot;, &quot;SPINNYONE&quot;, &quot;SO127&quot;, &quot;HADESSASPINNYONE&quot;), &quot;f_…</code> |
| `VENTANA_S` | 35 | <code>4.5</code> |
| `SALTO_S` | 35 | <code>1.5</code> |
| `BUSCA_HZ` | 36 | <code>6000.0</code> |
| `RELOJ_MIN` | 37 | <code>8.0</code> |
| `UMBRAL` | 38 | <code>8.0</code> |
| `PERIODO_SSDV` | 39 | <code>2.71</code> |
| `SYNC` | 40 | <code>&quot;1011111100110101&quot;</code> |
| `ANCHO` | 41 | <code>320</code> |
| `ALTO` | 41 | <code>240</code> |
| `SA` | 65 | <code>Modo(BAUD, SEP, TM.DIRECCION, TM.LARGOS)</code> |
| `SA200` | 68 | <code>(Modo(200, 1600.0, TM.DIRECCION, TM.LARGOS, umbral=3.5), Modo(200, 1160.0, TM.DIRECCION, TM.LARGOS, umbral=…</code> |
| `IMG200_S` | 69 | <code>10.1</code> |
| `SYN` | 100 | <code>np.array([1.0 if c == &quot;1&quot; else -1.0 for c in SYNC])</code> |
| `ZZ` | 420 | <code>[0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, …</code> |

## `radiopases/so127_tm.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `LARGOS` | 14 | <code>{1: 31, 2: 17, 3: 41, 4: 35, 5: 27, 6: 135, 7: 45, 8: 31, 9: 123, 10: 251, 11: 37, 12: 64, 13: 249, 14: 38,…</code> |
| `DIRECCION` | 15 | <code>3</code> |
| `NOMBRES` | 16 | <code>{1: &quot;Energía&quot;, 2: &quot;Temperaturas&quot;, 3: &quot;Estado&quot;, 4: &quot;Máximos y mínimos de energía&quot;, 5: &quot;Máximos y mínimos de …</code> |
| `SENSORES` | 18 | <code>(&quot;panel A&quot;, &quot;panel B&quot;, &quot;panel C&quot;, &quot;panel D&quot;, &quot;panel E&quot;, &quot;fuente&quot;, &quot;transmisor&quot;, &quot;transmisor 2&quot;, &quot;receptor&quot;,…</code> |
| `SERIES` | 19 | <code>{0: (&quot;Señal máxima oída&quot;, &quot;dB&quot;), 1: (&quot;Ruido oído&quot;, &quot;dB&quot;), 2: (&quot;Batería&quot;, &quot;V&quot;), 3: (&quot;Temperatura del procesa…</code> |

## `radiopases/so127_voz.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `CLAVE` | 18 | <code>bytes.fromhex(&quot;ed15d53b3470e0fded8390dbaa2e25d65e814186bd67795d70a113ce500c19cafb440d&quot;)</code> |
| `DUR_PAQUETE` | 19 | <code>0.4</code> |
| `MUESTRAS` | 20 | <code>3200</code> |

## `radiopases/ssdv.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 15 | <code>48000</code> |
| `U` | 15 | <code>4</code> |
| `FU` | 16 | <code>FS * U</code> |
| `SINC` | 17 | <code>b&quot;\x55\x66&quot;</code> |
| `LARGOS` | 18 | <code>(196, 256)</code> |
| `CALIDAD` | 19 | <code>(1, 14, 29, 43, 50, 71, 86, 100)</code> |

## `radiopases/sstv.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 15 | <code>48000</code> |
| `T_SYNC` | 16 | <code>0.009</code> |
| `T_PORCH` | 16 | <code>0.003</code> |
| `T_Y` | 16 | <code>0.088</code> |
| `T_SEP` | 16 | <code>0.0045</code> |
| `T_PORCH2` | 16 | <code>0.0015</code> |
| `T_C` | 16 | <code>0.044</code> |
| `LINEAS` | 17 | <code>240</code> |
| `P_NOM` | 17 | <code>0.150</code> |
| `_SOS` | 18 | <code>butter(6, [1000, 2600], btype=&quot;band&quot;, fs=FS, output=&quot;sos&quot;)</code> |

## `radiopases/sstv_debil.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 18 | <code>48000</code> |
| `P` | 19 | <code>0.150</code> |
| `LINEAS` | 20 | <code>240</code> |
| `PASO` | 21 | <code>24</code> |
| `TONOS` | 22 | <code>np.arange(1475, 2326, 25.0)</code> |
| `K` | 23 | <code>np.arange(-3, 4)</code> |
| `_SONDA` | 54 | <code>np.array([1200, 1500, 1700, 1900, 2100, 2300.0])</code> |

## `radiopases/telemetria_completa.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `POR_LAMINA` | 10 | <code>13</code> |
| `USP` | 12 | <code>((&quot;t_amp&quot;, &quot;Temperatura del amplificador&quot;, &quot;°C&quot;, 1), (&quot;t_uhf&quot;, &quot;Temperatura del radio UHF&quot;, &quot;°C&quot;, 1), (&quot;uuh…</code> |

## `radiopases/tmicrosat.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `NORADS` | 17 | <code>(66766, 98515)</code> |
| `FS` | 18 | <code>48000</code> |
| `HDR` | 19 | <code>bytes.fromhex(&quot;a8a49e9c8ea6e0a8a49e9c4062e103f0&quot;)</code> |
| `HDRS` | 20 | <code>{1: HDR, 2: bytes.fromhex(&quot;a8a49e9c8ea6e0a8a49e9c4064e103f0&quot;)}</code> |
| `NORADS_2` | 21 | <code>(68433,)</code> |
| `MAX_CANDIDATAS` | 22 | <code>60</code> |
| `MAX_CANDIDATAS_2` | 23 | <code>100</code> |
| `UMBRAL` | 24 | <code>70</code> |

## `radiopases/universal.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 20 | <code>48000</code> |
| `MODOS` | 22 | <code>[(9600, 2400, (&quot;AX.25 G3RUH&quot;, &quot;AX.25&quot;, &quot;AX100 ASM+Golay&quot;, &quot;USP&quot;)), (9600, 4800, (&quot;GEOSCAN&quot;,)), (4800, 1200,…</code> |
| `DEDICADOS_CW` | 25 | <code>(&quot;kostka&quot;, &quot;marina&quot;, &quot;arica2&quot;, &quot;camsat&quot;, &quot;origami&quot;)</code> |
| `CON_COMPROBACION` | 58 | <code>(&quot;AX.25&quot;, &quot;AX100&quot;, &quot;CCSDS&quot;, &quot;USP&quot;, &quot;GEOSCAN&quot;, &quot;Mobitex&quot;, &quot;AO-40&quot;, &quot;AALTO&quot;, &quot;NGHam&quot;, &quot;Reed Solomon&quot;)</code> |
| `PASADAS_MIN` | 60 | <code>6</code> |
| `PASADAS_MAX` | 60 | <code>12</code> |
| `DESFASES` | 61 | <code>(0, 3000, -3000, 1500, -1500, 4500)</code> |

## `radiopases/usp.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 25 | <code>48000</code> |
| `FS2` | 26 | <code>96000</code> |
| `SPS` | 27 | <code>10</code> |
| `SATELITES` | 28 | <code>{67287: {&quot;nombre&quot;: &quot;Luca-1 (RS90S)&quot;, &quot;alias&quot;: (&quot;RS90S&quot;, &quot;LUCA1&quot;, &quot;LUČA1&quot;), &quot;f_hz&quot;: 437_180_000, &quot;base&quot;: &quot;RS…</code> |
| `FC_MAX` | 36 | <code>3000</code> |
| `VENTANA_S` | 37 | <code>1.1</code> |
| `MAX_CANDIDATAS` | 38 | <code>40</code> |
| `POR_BLOQUE` | 39 | <code>8</code> |
| `SCRIPT` | 40 | <code>Path(__file__).with_name(&quot;usp_deframe.py&quot;)</code> |
| `BALIZA` | 42 | <code>(&quot;&lt;bbBBbbBBIIIHHB&quot;, &quot;t_amp t_uhf rss_rx rssi_idle pf pb nres_uhf fl_uhf time_uhf uptime_uhf rxbitrate curre…</code> |
| `ENERGIA` | 43 | <code>(&quot;&lt;3H3Hh5H4hBBBBHIIBB&quot;, &quot;usb1 usb2 usb3 isb1 isb2 isb3 iab ich1 ich2 ich3 ich4 ich5 t1 t2 t3 t4 flags1 flag…</code> |
| `BLOQUES` | 44 | <code>{0x4246: BALIZA, 0xED21: ENERGIA}</code> |

## `radiopases/uvsq.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 19 | <code>48000</code> |
| `NORAD` | 20 | <code>63251</code> |
| `F_HZ` | 20 | <code>401_850_000</code> |
| `U` | 21 | <code>4</code> |
| `BAUDIOS` | 22 | <code>(9570, 9573, 9567, 9600)</code> |
| `BANDERA` | 23 | <code>bytes([0, 1, 1, 1, 1, 1, 1, 0])</code> |
| `CABECERA` | 24 | <code>bytes.fromhex(&quot;8286a4924040e2aaaca6a240406103f0&quot;)</code> |
| `MAX_RAFAGAS` | 25 | <code>60</code> |
| `_TABLA` | 64 | <code>[]</code> |

## `radiopases/video_pase.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 18 | <code>48000</code> |
| `FPS` | 19 | <code>5</code> |
| `MAX_HUECO` | 20 | <code>15 * 60</code> |
| `MESES` | 21 | <code>&quot;enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre&quot;.split()</code> |
| `FONDO` | 22 | <code>(9, 14, 28)</code> |
| `PANEL` | 22 | <code>(19, 28, 50)</code> |
| `GRIS` | 22 | <code>(140, 156, 188)</code> |
| `BLANCO` | 22 | <code>(238, 243, 255)</code> |
| `AZUL` | 23 | <code>(70, 190, 255)</code> |
| `AMBAR` | 23 | <code>(255, 196, 60)</code> |
| `ROJO` | 23 | <code>(255, 88, 88)</code> |
| `VERDE` | 23 | <code>(80, 220, 140)</code> |

## `radiopases/voz_fm.py`

| Constante | Línea | Valor en el código |
|---|---|---|
| `FS` | 21 | <code>48000</code> |
| `PASO` | 22 | <code>2400</code> |
| `CAIDA_MIN` | 23 | <code>3.5</code> |
| `CAIDA_BORDE` | 24 | <code>2.0</code> |

