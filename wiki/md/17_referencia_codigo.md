# Referencia del código

Todas las funciones, clases y métodos de primer nivel. Los nombres, las firmas y los números de línea se **leen del código** al generar este wiki (2026-12-31); las descripciones se escribieron tras revisar el código. Las funciones definidas dentro de otras no se listan.

## `run.py`

Punto de arranque: prepara la consola y abre el servidor. *(12 líneas)*

| Función (línea) | Qué hace |
|---|---|

## `radiopases/acumula.py`

Suma entre pases cercanos los trozos de las imágenes que no caben en un pase. *(54 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_captura(carpeta)` (18) | Captura a la que pertenece una carpeta de resultados. |
| `_dia(cid)` (26) | Fecha de una captura. |
| `sumar(carpeta, clave, trozos)` (30) | Une los trozos de una imagen con los de pases cercanos que coinciden. |

## `radiopases/analyze.py`

Orquesta el análisis de una grabación y guarda los resultados. *(946 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_rel(p)` (18) | Convierte una ruta en relativa a la carpeta de datos, con barras /. |
| `_espectrograma(x, ruta, titulo, tabla, f_sat, f_sint, tle, utc0, perfil, cortes, sstv_t, cw_f)` (22) | Dibuja los cuatro paneles: audio, elevación, desfase y planitud. |
| `analizar(ruta_audio, norad, freq_mhz, nombre=None, inicio_local=None, cw_freq=None, digital_on=False, log=print, progreso=lambda p, m='': None, inicio_zona='local')` (44) | Flujo completo: hora, TLE, órbita, decodificadores, figuras, veredicto y archivos. |
| `_resumen(r, p)` (770) | Arma el resumen en Markdown. |
| `_registrar(r, loc0, utc0)` (925) | Añade o reemplaza la fila de la captura en el registro CSV. |
| `listar()` (937) | Lee todas las capturas para el diario. |

## `radiopases/arica2.py`

Baliza en Morse de ARICA-2 desde la IQ. *(263 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_arica2(norad, nombre)` (33) | Reconoce a ARICA-2. |
| `transmisiones(z)` (38) | Localiza las transmisiones en Morse de la IQ. |
| `_envolvente(z, a, b, desfase, ancho)` (61) | Envolvente filtrada de una transmisión. |
| `_arbol(letras)` (68) | Árbol de prefijos Morse. |
| `morse(e, letras, umbral, punto_ms=72)` (78) | Lectura más probable de una envolvente. |
| `acordar(lecturas)` (141) | Acepta un bloque solo si dos lecturas coinciden. |
| `_bits(texto)` (161) | Pasa el hexadecimal a bits. |
| `_campos(bits, plan)` (165) | Reparte los bits en campos. |
| `interpretar(tipo, texto)` (182) | Campos de CW1, CW2 y CW3 en palabras. |
| `analizar(ruta_iq, carpeta, log=print, progreso=lambda p: None)` (214) | Flujo completo y CSV. |

## `radiopases/audio.py`

Lectura de audio, hora de inicio, niveles y exportación con ffmpeg. *(214 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_run(cmd)` (14) | Ejecuta un programa externo capturando su salida, sin ventana en Windows. |
| `leer(ruta)` (18) | Convierte cualquier audio a mono, 48 kHz, con ffmpeg. |
| `metadatos(ruta)` (28) | Metadatos del archivo con ffprobe. |
| `leer_nombre(ruta)` (41) | Extrae fecha y hora del nombre y dice si está en UTC. |
| `hora_en_nombre(ruta, off_h)` (54) | Hora local según el nombre del archivo. |
| `hora_manual(texto, off_h, zona='local')` (63) | Interpreta la hora escrita en el formulario y la pasa a UTC. |
| `datos_pase(ruta)` (79) | Carga el pass.json que acompaña al audio. |
| `_hora_iso(v)` (96) | Convierte un texto ISO en hora UTC, o nada si no se entiende. |
| `_hora_ms(v)` (105) | Convierte milisegundos desde 1970 en hora UTC, o nada si no sirven. |
| `inicio_de_pase(p)` (115) | Hora UTC de inicio según el pass.json. |
| `hora_inicio(ruta, perfil, manual_local=None, zona='local')` (131) | Elige la fuente de hora por orden de prioridad. |
| `cortes_memoria(x)` (156) | Busca silencios de 250 a 600 ms. |
| `niveles(x)` (171) | Duración, pico, RMS y muestras recortadas. |
| `exportar_filtrado(entrada, salida, hp=250, lp=4500, ss=None, dur=None, ganancia_db=0, banda_f=None, banda_w=None, flac=False)` (176) | Exporta audio filtrado y normalizado. |
| `a_flac(entrada, salida)` (201) | Convierte a FLAC; devuelve si tuvo éxito. |
| `leer_iq(ruta)` (206) | Lee la I/Q de un WAV estéreo. |

## `radiopases/camsat.py`

Baliza CW de telemetría de CAS-2T desde la IQ. *(184 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_camsat(norad, nombre='')` (28) | Reconoce CAS-2T por NORAD o nombre. |
| `_seguir(z, hz)` (35) | Centra la portadora siguiendo su deriva. |
| `_transmisiones(b, ancho, umbral)` (55) | Lee las palabras de cada transmisión con un ajuste. |
| `_grupos(palabras)` (87) | Sitúa los grupos anclando en CAS2T y CAMSAT. |
| `leer(b)` (107) | Vota cada grupo entre ajustes y repeticiones. |
| `numero(grupo)` (137) | Lectura con abreviaturas morse (hipótesis). |
| `analizar(num, ruta_iq, utc0, carpeta, log=print, progreso=lambda p: None)` (142) | Flujo completo de CAS-2T y archivos de salida. |

## `radiopases/canvas.py`

Balizas de CANVAS en GMSK 9600 desde la IQ, con demodulador coherente. *(237 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_canvas(norad, nombre='')` (37) | Reconoce a CANVAS por su NORAD o su nombre. |
| `fletcher32(d)` (41) | Suma Fletcher-32 que lleva cada paquete del satélite. |
| `suma_ok(trama)` (49) | Comprueba el Fletcher-32 de una trama. |
| `rafagas(z, fs=FS)` (53) | Momentos de la grabación con señal en el canal. |
| `_tramas(a, corregida)` (66) | Tramas AX.25 de CANVAS con CRC en una secuencia de símbolos. |
| `_leer(s, buscar=False, fin=None)` (75) | Demodula una ráfaga siguiendo la fase de la portadora. |
| `_corregir(y, v, sg)` (122) | Prueba a cambiar 1 o 2 símbolos dudosos, con doble comprobación. |
| `interpretar(trama)` (140) | Campos de la baliza de estado. |
| `resumen_estado(balizas)` (150) | Datos legibles del satélite, solo los de escala clara. |
| `analizar(ruta_iq, utc0, carpeta, log=print, progreso=lambda p: None, extra_s=420.0)` (172) | Lee las balizas de la grabación IQ y guarda CSV y hex. |

## `radiopases/comun.py`

Piezas que usan varios decodificadores. *(14 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `crc_x25(datos)` (7) | CRC-16/X-25 de las tramas AX.25. |

## `radiopases/config.py`

Carpetas, perfil de la estación y búsqueda de herramientas externas. *(164 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `carpeta_captura(i)` (16) | Valida un identificador y devuelve su carpeta de captura. |
| `leer_captura(i)` (26) | Lee resultado.json de una captura validada. |
| `celda_csv(v)` (33) | Evita que un texto se ejecute como fórmula al abrir un CSV. |
| `cargar_perfil()` (55) | Valores base más lo guardado en perfil.json. |
| `guardar_perfil(nuevo)` (65) | Guarda solo campos conocidos y valida el locator. |
| `grid_a_latlon(g)` (89) | Centro de una cuadrícula Maidenhead. |
| `grid_publico(p)` (103) | Recorta el locator a 4 caracteres para lo que sale hacia fuera. |
| `hashtags(satelite='')` (108) | Los 5 hashtags de los textos de Instagram. |
| `radio_activo(p)` (114) | Nombre del radio en uso. |
| `antena_activa(p)` (119) | Nombre de la antena en uso. |
| `_buscar(nombres, subrutas)` (124) | Busca un ejecutable en el PATH y en las instalaciones de radioconda o miniforge. |
| `_raiz_gr()` (143) | Carpeta de radioconda a partir de la ruta de gr_satellites. |
| `entorno_gr()` (149) | Variables de entorno para ejecutar GNU Radio. |
| `satyaml_dir()` (157) | Carpeta de perfiles de gr-satellites. |

## `radiopases/contactos.py`

Directorio de equipos, contactos guardados y buscador en la web del operador. *(202 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_ruta_guardados()` (46) | Ruta del archivo de contactos guardados. |
| `guardados()` (50) | Lee los contactos guardados. |
| `guardar(norad, correo, uso='', fuente='')` (57) | Valida y guarda un contacto para un satélite. |
| `_ficha_satnogs(norad)` (68) | Datos del satélite en SatNOGS, o vacío. |
| `info(norad, nombre='')` (76) | Reúne directorio, guardados y enlaces de búsqueda. |
| `_publica(url)` (93) | Comprueba que una URL sea http(s), de puerto normal e IP pública. |
| `_direcciones(host, puerto)` (105) | IP de un nombre, solo si todas son públicas. |
| `_conectar(host, puerto, espera, origen=None)` (117) | Conecta a una de las IP recién comprobadas. |
| `class _HTTP` (128) | Conexión HTTP a una IP comprobada. |
| `_HTTP.connect(self)` (129) | Abre esa conexión. |
| `class _HTTPS` (133) | Conexión HTTPS a una IP comprobada, con certificado verificado por nombre. |
| `_HTTPS.connect(self)` (134) | Abre la conexión cifrada. |
| `class _AbrirHTTP` (139) | Hace que urllib use la conexión HTTP comprobada. |
| `_AbrirHTTP.http_open(self, req)` (140) | Abre una petición HTTP. |
| `class _AbrirHTTPS` (144) | Hace que urllib use la conexión HTTPS comprobada. |
| `_AbrirHTTPS.https_open(self, req)` (145) | Abre una petición HTTPS. |
| `class _Redir` (149) | Controlador de redirecciones que revisa cada destino. |
| `_Redir.redirect_request(self, req, fp, code, msg, headers, newurl)` (150) | Rechaza una redirección a una dirección no permitida. |
| `_bajar(url)` (156) | Descarga una página HTML con límites. |
| `extraer(pagina_html, url)` (167) | Extrae direcciones escritas tal cual, con su contexto. |
| `buscar_en_web(norad)` (181) | Recorre pocas páginas del sitio del operador en busca de direcciones. |

## `radiopases/correo.py`

Redacta borradores de correo; no envía nada. *(94 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `redactar(r, perfil, idioma='en', elevacion=False)` (13) | Genera asunto y cuerpo a partir de los hallazgos. |
| `_datos_adjuntos(r, carpeta)` (41) | Empaqueta CSV y KISS en un ZIP. |
| `crear(r, para='', idioma='en', elevacion=False, adjuntar_datos=True, perfil=None)` (60) | Crea informe, borrador .eml, texto y adjuntos; recrea la carpeta correo. |

## `radiopases/cubebel.py`

Balizas de CubeBel-2 (FSK 9600, AX.25 G3RUH) desde la IQ. *(262 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_cubebel2(norad, nombre)` (33) | Reconoce a CubeBel-2 por NORAD o nombre. |
| `_descr(ch)` (38) | Des-mezclado G3RUH y NRZI. |
| `_trama(nz, p)` (45) | Bytes de la trama que empieza tras una bandera, o nada. |
| `_valida(fr)` (61) | Cabecera de CubeBel-2 y CRC correcto. |
| `estructura_ok(d)` (65) | Comprueba que las longitudes internas coincidan con el tamaño. |
| `rafagas(z)` (71) | Inicio y fin de las ráfagas que sobresalen del ruido. |
| `_variantes(x)` (89) | Demodulaciones de una ráfaga con distintos desfases, filtros y fases. |
| `_leer_rafaga(x)` (113) | Trama de una ráfaga, corrigiendo hasta dos bits si varias demodulaciones coinciden. |
| `_campos(datos, formato, nombres)` (159) | Lee un grupo de campos binarios por nombre. |
| `campos(d)` (163) | Campos de la baliza, la placa o el transceptor según cubebel2.ksy. |
| `resumen_telemetria(tramas)` (190) | Resumen legible; marca las unidades deducidas. |
| `analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None)` (221) | Lee las balizas de la grabación IQ y guarda CSV y KISS. |

## `radiopases/cw.py`

Morse de tono fijo. *(144 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `detectar(x, fmin=300, fmax=3200, umbral=16.0, min_seg=15.0)` (16) | Candidatos a tono manipulado en frecuencia fija. |
| `envolvente(x, f0, ancho=18, ms=10)` (45) | Filtro estrecho y envolvente del tono. |
| `_refer(x, f0, desp)` (51) | Envolvente del ruido en una frecuencia vecina. |
| `compuerta(x, f0, k=1.6)` (56) | Resta el ruido y abre el audio solo cuando hay señal. |
| `guardar_wav(audio, ruta)` (68) | Escribe un WAV mono de 16 bits. |
| `marcas(g, d, th, fs_env=FS)` (73) | Convierte la compuerta en marcas con inicio y duración. |
| `leer_morse(ms)` (90) | Lectura tentativa con velocidad y confianza. |
| `analizar(x, f0)` (120) | Limpia y lee un tono dado. |
| `buscar(x, forzar_freq=None)` (128) | Analiza los candidatos y los puntúa. |

## `radiopases/cwglide.py`

Morse cuyo tono se desplaza. *(149 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_stft(x)` (17) | Espectrograma limitado a la banda de interés. |
| `_blanquear(A, f)` (23) | Quita el fondo por frecuencia y por instante. |
| `_rampas(L, f, i0, i1, pend=np.arange(-150, 151, 5))` (30) | Busca la recta con más energía en una ventana. |
| `_cresta_en_banda(L, f, i0, i1, f_ini, pend, ancho=90.0, paso=2, pen=0.2)` (45) | Sigue la cresta cerca de la recta con Viterbi. |
| `_env_db(A, path, i0)` (64) | Envolvente en dB a lo largo de la trayectoria. |
| `_leer(e_db)` (69) | Umbral, marcas y texto morse. |
| `_manipulado(marcas, e_db)` (93) | Decide si la envolvente parece morse. |
| `buscar(x, ventana=10.0, paso_s=5.0, z_min=2.5, mov_min=40.0)` (101) | Encuentra y lee balizas cuyo tono deriva. |
| `bajar_tono(x, traza, t0, t1, f_fijo=700.0, ancho=60.0)` (143) | Desplaza el tono a una frecuencia fija y filtra. |

## `radiopases/digital.py`

Decodificación genérica con gr_satellites y controles de ruido. *(103 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `perfiles_existentes(norads)` (12) | Perfiles de gr-satellites con el NORAD dado. |
| `_framings(tx)` (27) | Elige los formatos de trama según la descripción del transmisor. |
| `generar_perfil(nombre, norad, txs, salida, f_hz)` (37) | Crea un perfil a partir de los transmisores de SatNOGS. |
| `tramas_hexdump(salida)` (56) | Tramas de la salida de gr_satellites. |
| `_correr(perfil, x, tmp)` (66) | Ejecuta gr_satellites sobre un audio y lee las tramas del volcado. |
| `_indicativo_ax25(b)` (73) | Origen y destino AX.25 si son legibles. |
| `decodificar(x, norads, nombre, txs, f_sint_hz, carpeta, controles=2, log=print)` (83) | Decodifica el audio y los controles de fase aleatoria. |

## `radiopases/entrada.py`

Archivos subidos y ZIP de SATCOM Tracker. *(132 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `ruta_entrada(nombre)` (13) | Valida que un nombre quede dentro de la carpeta de entrada. |
| `abrir_zip(ruta)` (23) | Reúne las partes, extrae y elige el audio. |
| `_extraer(ruta, dest)` (43) | Extrae solo WAV y pass.json con nombres saneados y límite de tamaño. |
| `es_iq_estereo(ruta)` (62) | Reconoce un WAV estéreo que es una I/Q de SDR aunque el nombre no lo diga. |
| `iq_a_48k(ruta, carpeta)` (89) | Copia una I/Q a 48 kHz sin tocar el original. |
| `iq_de(ruta)` (103) | Localiza el WAV IQ que acompaña al audio. |
| `inspeccionar(nombre)` (113) | Informa lo reconocido en un archivo subido. |

## `radiopases/ficha.py`

Imagen informativa del satélite y del pase. *(173 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `acreditar(im)` (19) | Escribe sobre una fotografía el crédito de SatNOGS DB y su licencia antes de ponerla en una publicación. |
| `_fnt(s, b=False)` (26) | Carga una fuente tipográfica disponible. |
| `foto(s)` (33) | Fotografía de SatNOGS con caché local. |
| `orbita(tle)` (47) | Tipo de órbita, altura, periodo y época a partir del TLE. |
| `_pie_foto(im, d, caja, ruta, nombre)` (60) | Dibuja el recuadro de la foto o su aviso. |
| `_recibido(r)` (73) | Filas con lo recibido en el audio. |
| `crear(r, destino)` (137) | Compone la ficha PNG. |

## `radiopases/fm_ventanas.py`

Ventana de sintonía y portadoras en audio FM. *(63 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `ventana_sintonia(orbita, ancho_khz=5.0)` (15) | Tramos con el satélite visible y cerca de la frecuencia sintonizada. |
| `episodios(x, min_s=8.0, caida_db=3.0, hueco_s=3.0)` (29) | Tramos donde una portadora apaga el ruido FM. |

## `radiopases/funcube.py`

Telemetría de AO-73 / FUNcube-1. *(351 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_funcube(norad, nombre='')` (21) | Reconoce AO-73 / FUNcube-1. |
| `_rrc(alfa, sps=8, span=10)` (25) | Filtro raíz de coseno alzado. |
| `_a9600(z48, f0)` (35) | Centra, filtra y reduce el IQ a 9600 muestras/s. |
| `_reloj_de(seg)` (41) | Frecuencia y fuerza de la línea del reloj de símbolos. |
| `medir(z48, log=print)` (50) | Mide portadora, deriva, reloj y tramo útil. |
| `_derotar(z48, a, b, t0, t1)` (105) | Elimina la portadora medida. |
| `_remuestrear(y, r0, pend, tc, a_s, z_s)` (113) | Interpola a 8 muestras exactas por símbolo. |
| `_blandos(y, fase, modo, w)` (125) | Símbolos blandos por detección diferencial o coherente. |
| `_fec(soft, umbral=22)` (137) | Pasa símbolos por el corrector AO-40 de gr-satellites. |
| `decodificar_propio(z48, m, log=print, progreso=lambda p: None)` (153) | Recorre las variantes del demodulador y reúne las tramas. |
| `decodificar_grsat(ruta_iq, f_off, carpeta, log=print)` (172) | Ejecuta gr_satellites como referencia. |
| `_tipo(n)` (203) | Nombre del tipo de trama. |
| `telemetria(tramas)` (207) | Interpreta las tramas del modelo de vuelo. |
| `mensajes(filas)` (224) | Extrae los mensajes de texto de las tramas FM. |
| `resumen_campos(filas)` (234) | Rangos de los principales sensores. |
| `historia(filas, tle, utc_rx, carpeta, log=print)` (244) | Reconstruye la historia de la órbita y la compara con la sombra calculada. |
| `analizar(ruta_iq, utc0, tle, carpeta, log=print, progreso=lambda p: None)` (299) | Flujo completo de AO-73 y archivos de salida. |

## `radiopases/geoscan.py`

Paquetes con trama Geoscan (RTU MIREA1). *(372 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_geoscan(norad, nombre='')` (22) | Reconoce un satélite con trama Geoscan por NORAD o nombre. |
| `_doppler(tle, utc0, n, perfil, f_hz)` (31) | Doppler en cada muestra según la órbita. |
| `_fm(z, corte)` (37) | Filtra y demodula FM. |
| `_pn9(n)` (44) | Secuencia PN9 con la que se mezclan los datos de la trama Geoscan. |
| `ubicar(z, tramas_hex, minimo=0.6)` (54) | Localiza en la IQ el segundo en que sonó cada trama, comparándola con la señal que debió producir. |
| `censo(z, tramas, minimo=0.55)` (75) | Cuenta las transmisiones oídas, aunque no pasen el CRC, comparando la cabecera con la de las comprobadas. |
| `_trozo(d)` (125) | Lee un trozo de foto dentro de una trama. |
| `armar_fotos(tramas)` (134) | Arma las fotos con los trozos recibidos. |
| `sumar_fotos(out, unicas, carpeta, base)` (162) | Completa con pases cercanos las fotos de las que este pase trajo trozos. |
| `recuperar_trozos(z, perfil, unicas, tmp, segundos, log=print, max_pruebas=150)` (183) | Busca en la grabación los trozos que faltan. |
| `resumen_telemetria(tele)` (230) | Rango de cada medida de las balizas del pase, para el panel y la publicación. |
| `analizar(num, ruta_iq, audio, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None)` (251) | Flujo completo Geoscan y archivos de salida. |

## `radiopases/geoscan_debil.py`

Lector de señal débil para la trama Geoscan, ráfaga por ráfaga desde la IQ. *(204 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_bits(h)` (23) | Convierte un texto hexadecimal en bits. |
| `pn9(n)` (27) | Secuencia PN9 de mezcla de la trama. |
| `crc(datos)` (44) | CRC-16 de la trama. |
| `hora_coherente(trama, utc)` (51) | Comprueba que la hora de a bordo coincida con la de la grabación. |
| `rafagas(z)` (62) | Localiza las ráfagas cortas en toda la banda. |
| `_plantillas(dev, bt)` (89) | Plantillas GFSK de un bit según sus dos vecinos. |
| `_suaves(cor, modo, ancho)` (104) | Valor suave de cada bit, coherente o no coherente. |
| `_leer_rafaga(z, t, dur, utc, tam, plantillas)` (119) | Demodula una ráfaga y, si la cabecera coincide, corrige los bits dudosos. |
| `buscar(z, utc0, tam=74, log=print)` (191) | Recorre las ráfagas y devuelve las tramas comprobadas. |

## `radiopases/geoscan_foto.py`

Trozos de foto Geoscan con señal débil, por demodulación coherente. *(192 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `tramos(z, minimo=0.4, maximo=2.5)` (28) | Ratos de señal continua donde puede venir una tanda de foto. |
| `demodular(s, ventana)` (53) | Demodulación coherente usando la fase de las dos rayas del FSK. |
| `sincronias(d)` (69) | Localiza cada trama y da sus valores suaves. |
| `_bytes(suave)` (91) | Pasa los valores suaves a bytes y quita la mezcla PN9. |
| `_vale(f)` (95) | Comprueba el CRC-16 de la trama. |
| `_con_campos(f, cabecera, ident, pos)` (99) | Pone en la trama los campos que ya se conocen de un trozo de foto. |
| `comprobar(suave, cabecera, ident, pos, dudosos=10)` (105) | Entrega la trama solo si pasa el CRC, directo o con campos conocidos y un bit. |
| `_mayoria(filas)` (126) | Byte más repetido en cada posición. |
| `buscar(z, log=print)` (130) | Recorre las tandas y devuelve las tramas comprobadas y el resumen de la foto. |

## `radiopases/geoscan_tm.py`

Campos de la baliza de telemetría Geoscan (según geoscan.ksy). *(43 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `leer(trama)` (30) | Campos de una trama de baliza Geoscan, o nada si no lo es. |

## `radiopases/gmsk_coherente.py`

Segundo lector, coherente, de FSK/GMSK AX.25 G3RUH a 4800 y 9600 baudios desde la IQ. *(159 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_destuff(p)` (24) | Quita el relleno de bits HDLC. |
| `_indicativo(b)` (37) | Indicativo legible de un campo de dirección AX.25, o nada. |
| `direccion(trama)` (47) | Origen y destino de una cabecera AX.25 legible. |
| `tramas(bits)` (55) | Des-mezclado G3RUH, NRZI y HDLC: tramas con CRC y cabeceras legibles. |
| `candidatas(z, baud, progreso=lambda p: None)` (74) | Posibles ráfagas, por las dos rayas de la señal al cuadrado. |
| `_portadora(x, baud)` (102) | Desfase de portadora de un trozo. |
| `demodular(x, baud, portadoras)` (111) | Demodulación coherente con varias portadoras, fases de reloj y memorias de fase. |
| `buscar(z, baud, log=print, progreso=lambda p: None, nombre='')` (135) | Recorre las ráfagas de la IQ y devuelve tramas y cabeceras. |

## `radiopases/hades.py`

Telemetría y voz de UNNE-1B y HADES-L (familia HADES de AMSAT EA) desde la IQ. *(81 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_hades(norad, nombre='')` (33) | Reconoce UNNE-1B o HADES-L por NORAD o nombre. |
| `analizar(num, ruta_iq, carpeta, log=print, progreso=lambda p: None)` (40) | Flujo completo de UNNE-1B y HADES-L: telemetría con CRC, voz y archivos. |

## `radiopases/hades_tm.py`

Traduce los campos de la telemetría de UNNE-1B. *(169 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_n(x, dec=0)` (24) | Número con coma decimal. |
| `_v(mv)` (28) | Milivoltios como texto en voltios. |
| `_u16(b, i)` (32) | Entero de 16 bits en orden pequeño primero. |
| `_s12(v)` (36) | Entero de 12 bits con signo. |
| `_temp(raw)` (41) | Grados a partir del byte crudo (255 = sin lectura). |
| `_t(raw)` (45) | Temperatura como texto. |
| `duracion(s)` (50) | Segundos como días y horas. |
| `_energia(b)` (56) | Campos del paquete de energía (tipo 1). |
| `_temperaturas(b)` (75) | Campos del paquete de temperaturas (tipo 2). |
| `_estado(b)` (79) | Campos del paquete de estado (tipo 3). |
| `_energia_estadisticas(b)` (93) | Mínimos y máximos de energía (tipo 4). |
| `_temperatura_estadisticas(b)` (105) | Mínimos y máximos de temperatura (tipo 5). |
| `_juego(b)` (114) | Campos del juego Nebrija (tipo 10). |
| `_serie(b)` (119) | Historial de 90 minutos (tipo 14). |
| `campos(tipo, claro)` (143) | Pares nombre y valor de un paquete descifrado. |
| `destacados(telemetria)` (151) | Datos principales para la tarjeta de publicación. |

## `radiopases/informe.py`

Informe de recepción en HTML y PDF. *(367 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `calidad(r, idioma)` (16) | Describe el pase sin dar la elevación. |
| `_so_txt(t, en)` (36) | Traduce al inglés la telemetría de SO-127. |
| `hallazgos(r, idioma='en')` (45) | Lista lo obtenido y si está verificado. |
| `_img(ruta, ancho='100%')` (242) | Incrusta una imagen en el HTML. |
| `_html(r, perfil, idioma, elevacion)` (249) | Construye el informe. |
| `_edge()` (319) | Localiza Edge o Chrome. |
| `_esperar_archivo(ruta, limite=30.0, paso=0.5)` (327) | Espera a que el PDF exista y deje de crecer. |
| `a_pdf(ruta_html, ruta_pdf)` (340) | Imprime el HTML a PDF con el navegador oculto. |
| `crear(r, idioma='en', elevacion=False, perfil=None)` (357) | Guarda HTML y PDF en la carpeta de la captura. |

## `radiopases/iq_generico.py`

Decodificación desde la IQ para cualquier satélite FSK, GFSK, GMSK o AFSK con perfil de gr_satellites. *(276 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `desfase_rafagas(z, baud, desviacion, fc_max=FC_MAX, con_puntaje=False)` (22) | Desfase de portadora de las ráfagas FSK, con la raya doble de la señal al cuadrado. |
| `audio_fm(z, desfase_hz, corte_hz)` (53) | Demodula la IQ en FM y entrega audio para gr_satellites. |
| `cortes(baud, desviacion)` (62) | Los tres anchos de filtro previos, según baudios y desviación. |
| `transmisores(ruta_perfil)` (68) | Lee de un perfil de gr_satellites cada transmisor: baudios, desviación y entramado. |
| `utiles(rutas, f_hz)` (85) | Transmisores que esta ruta sabe tratar: FSK o AFSK de hasta 9600 baudios cerca de la frecuencia. |
| `_doppler(tle, utc0, n, perfil, f_hz)` (98) | Doppler en cada muestra, interpolado de la órbita. |
| `centrar(z, tle, utc0, perfil, f_sat, sintonia, corregido, baud, dev, avisos, nombre)` (103) | Quita la sintonía y el Doppler; si no se sabe si el SDR lo quitó, elige la versión que puntúa más. |
| `plan(z, pares)` (123) | Lista de pruebas: sin mover y con el desfase estimado, tres filtros cada una. |
| `decodificar(z, pares, tmp, log=print, progreso=lambda p: None, nombre='')` (143) | Corre todas las pruebas y después los controles de ruido; devuelve tramas únicas y controles. |
| `_inicio_rafaga(z)` (168) | Segundo en que empieza la ráfaga más fuerte de un trozo. |
| `ubicar(z, pares, datos, variantes, tmp)` (178) | Segundo de la grabación en que llegó una trama, partiendo en mitades con el mismo decodificador. |
| `admite_coherente(t)` (196) | Dice si un transmisor es de los que lee el segundo lector (gmsk_coherente). |
| `es_dudosa(datos, trama)` (201) | Dice si una trama AX.25 no tiene indicativos legibles. |
| `guardar(filas, carpeta, base)` (206) | Escribe el CSV y el KISS de las tramas. |
| `analizar(nombre, pares, ruta_iq, utc0, tle, perfil, f_sintonia, f_sat, carpeta, rx=None, log=print, progreso=lambda p: None)` (217) | Flujo completo de la ruta genérica desde la IQ y archivos de salida. |

## `radiopases/kostka.py`

Baliza CW, AX.25 G3RUH 9600 y telemetría de KOSTKA. *(463 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_kostka(norad, nombre='')` (22) | Reconoce KOSTKA. |
| `_tonos(x, fs, fmin=250, fmax=3000)` (32) | Tramos con un tono estrecho manipulado. |
| `_envolvente(x, fs, t0, t1, f0, bw=45.0)` (56) | Envolvente de un tono con ancho de filtro dado. |
| `_tramos(on)` (64) | Inicios y finales de los tramos activos. |
| `_marcas(e, k=0.5)` (69) | Marcas con umbral local e histéresis. |
| `_leer_marcas(ms)` (86) | Agrupa marcas en letras y estima la unidad de tiempo. |
| `_texto(letras, unidad)` (105) | Une las letras en un texto con espacios. |
| `interpretar_cw(texto)` (114) | Extrae U, R, T y P del mensaje. |
| `_recuperar_debiles(e, ms_idx, th, ruido, unidad)` (135) | Infiere puntos desvanecidos dentro de los huecos. |
| `_lectura(x, fs, t0, t1, f0, bw, k)` (156) | Una lectura con un filtro y un umbral concretos. |
| `decodificar_cw(x, fs=FS)` (179) | Combina 16 lecturas por votación. |
| `decodificar_cw_completo(x, fs=FS)` (214) | Añade el caso de tono con deriva. |
| `arranque_estimado(utc_msg, uptime_min)` (230) | Resta el tiempo encendido a la hora del mensaje. |
| `crc16_x25(datos)` (245) | CRC usado por AX.25. |
| `_indicativo(c7)` (252) | Decodifica una dirección AX.25 si es legible. |
| `parsear_ax25(b)` (262) | Separa direcciones, control, PID e información. |
| `_tramas_en_bits(bits)` (286) | Busca banderas, quita relleno y filtra por CRC. |
| `_descifrar(niveles)` (312) | Deshace el scrambler G3RUH y la codificación NRZI. |
| `_blanda(disc, fs)` (319) | Quita la componente continua del discriminador. |
| `_muestrear(y, fs, corte)` (327) | Filtra y muestrea con varias fases y relojes. |
| `decodificar_g3ruh(senal, fs, es_iq, bloque_s=20.0, progreso=None)` (340) | Decodificador 9600 completo; devuelve tramas con CRC. |
| `clasificar_tramas(unicas, mi_indicativo='')` (373) | Separa las de KOSTKA, otras y coincidencias sin direcciones. |
| `_c(nombre, etiqueta, unidad='', escala=1.0)` (399) | Define un campo de telemetría. |
| `_num(v)` (416) | Convierte un texto a número si se puede. |
| `parsear_telemetria(texto)` (426) | Interpreta el CSV de una baliza. |

## `radiopases/kostka_debil.py`

Lectura de balizas 9600 de KOSTKA con señal débil. *(370 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_pulso()` (42) | Pulso principal de Laurent de GMSK. |
| `_secuencia()` (55) | Secuencia del scrambler y su FFT, en caché. |
| `_dir(call, byte_final)` (67) | Codifica una dirección AX.25. |
| `bytes_cabecera(src='OK0KST', dst='CQ')` (71) | Cabecera esperada de la baliza. |
| `_bits(datos, banderas)` (75) | Bits con relleno, precedidos de banderas. |
| `_canal(bits)` (85) | Aplica NRZI, scrambler y la conversión MSK a una plantilla. |
| `limpiar(z, fd, umbral=2.0)` (96) | Atenúa interferencias fijas en tierra. |
| `detectar_rafagas(z, ventana=0.16, salto=0.02)` (114) | Busca ráfagas GMSK por las dos líneas de la señal al cuadrado. |
| `_simbolos(z, t0, t1, fo, fase, pulso=None)` (139) | Muestrea símbolos con el filtro adaptado. |
| `buscar_cabecera(z, t0, t1, fo, plantilla, fases=range(0, 20, 5), pols=(1, -1), bloque=32)` (147) | Correlación coherente con la cabecera en todos los estados. |
| `_preparar(z, e, plantilla, ddf=0.0, pulso=None)` (170) | Ajusta frecuencia, fase y amplitud, y fija el estado inicial. |
| `_paso(S, y, s2, g1, g2, bits, mask)` (197) | Avanza un bit en todos los caminos de la búsqueda. |
| `decodificar_secuencia(pre, hdr, g1=0.015, g2=0.0001, ancho=3500, maxlen=130, final=1200)` (225) | Búsqueda en haz del texto. |
| `acordar(textos, total=None)` (263) | Acuerdo campo a campo con nivel de confianza. |
| `coherencia_contadores(rafagas, tolerancia=2.0)` (293) | Compara contadores de balizas U con el tiempo grabado. |
| `_una_rafaga(entradas, inicio, T, punt, fo, pl, pl_falsa, hdr)` (308) | Lee una ráfaga candidata a partir de su propio trozo de IQ. |
| `buscar(z, fd=None, log=print, progreso=lambda p: None)` (337) | Flujo completo de señal débil. |

## `radiopases/kostka_imagen.py`

Imágenes SSDV de KOSTKA (formato propio sobre el lector SSDV común). *(17 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `analizar(z, carpeta, rel, log=print, progreso=lambda p: None)` (12) | Busca, verifica y guarda las imágenes. |

## `radiopases/kostka_pase.py`

Análisis completo de un pase de KOSTKA y su reporte. *(326 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `ancho_iq(fs, z)` (18) | Estima el ancho que conserva el IQ. |
| `doppler_por_muestra(tle, utc0, n, fs, f_hz, perfil)` (32) | Doppler calculado para cada muestra. |
| `iq_centrado(fs, z, utc0, tle, perfil, rx, f_hz)` (42) | I/Q a 48 kS/s centrado en el satélite. |
| `senal_debil(fs, z, utc0, tle, perfil, rx, f_hz, log, progreso)` (55) | Prepara el IQ y lanza la lectura débil. |
| `campos_debil(r)` (61) | Añade nombre, unidad y escala a los campos leídos. |
| `analizar(x, ruta_iq, utc0, tle, perfil, carpeta_res, log=print, progreso=lambda p: None, rx=None, f_hz=436870000.0, debil_on=True, progreso_debil=lambda p: None)` (76) | CW, AX.25 y, si procede, señal débil. |
| `_imagenes(k)` (142) | Imágenes recibidas en el resultado. |
| `veredicto(k)` (146) | Frase de veredicto para KOSTKA, o nada. |
| `resumen_md(k)` (160) | Sección de KOSTKA del resumen. |
| `resumen_debil(k)` (186) | Sección de señal débil del resumen. |
| `_ordenados(m)` (204) | Campos CW en el orden U, R, T, P. |
| `_confianza(m, c)` (208) | Describe el respaldo de un campo CW. |
| `_kiss(tramas)` (218) | Codifica tramas en formato KISS. |
| `crear_reporte(res, destino)` (226) | Carpeta y ZIP del reporte para el equipo. |

## `radiopases/kostka_tm.py`

Telemetría de KOSTKA traducida campo por campo (Instagram e informe). *(373 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_evaluar(etq, val, uni, confianza)` (61) | Marca un valor como ok, dudoso o inválido y dice por qué. |
| `_duracion(s, en)` (90) | Convierte segundos en días, horas y minutos. |
| `_derivado(etq, val, utc_rx, en)` (95) | Traducción adicional de un valor (duración u hora UTC). |
| `_fila(c, utc_rx, tipo)` (110) | Fila traducida de un campo de telemetría. |
| `bloques(r)` (120) | Mensajes de telemetría del pase, ordenados por hora. |
| `cw(r)` (143) | Campos de la baliza CW traducidos. |
| `_n(v, dec=2)` (155) | Número con coma decimal. |
| `resumen_por_tipo(bs)` (162) | Valores creíbles agrupados por subsistema y campo. |
| `_valor(bs, etq, vs)` (176) | Texto de un campo: valor, rango o duración. |
| `_reloj_ok(bs)` (188) | Dice si el reloj del satélite coincide con la hora de recepción. |
| `items_tipo(bs, res, cod, agrupar=False)` (198) | Campos creíbles de un subsistema, listos para mostrar. |
| `escenas(r)` (216) | Una escena por subsistema para el video y el carrusel. |
| `descripcion(campo)` (233) | Qué mide un campo, en español. |
| `descartados(r)` (242) | Motivos y cantidad de los valores que no se muestran. |
| `texto_instagram(r, maximo=1500)` (253) | Líneas de Instagram con la telemetría creíble, sin indicativos ni hex. |
| `markdown(r, idioma='es')` (287) | Informe completo de telemetría en español o inglés. |
| `html_tablas(r, en)` (351) | Tablas de telemetría para el informe HTML y PDF. |

## `radiopases/lrpt.py`

Imágenes LRPT de Meteor-M desde la I/Q ancha. *(629 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_iq(ruta)` (37) | Dice si el WAV es una grabación I/Q ancha (estéreo, 100 kHz o más). |
| `class _Wav` (47) | Lee trozos de la I/Q sin cargar todo el archivo en memoria. |
| `_Wav.__init__(self, ruta)` (48) | Abre el WAV y localiza las muestras. |
| `_Wav.leer(self, i, j)` (57) | Devuelve un tramo como números complejos. |
| `_trozos(wav, rs, seg=8.0)` (62) | Remuestrea la señal a 4 muestras por símbolo, por tramos. |
| `_rrc(alfa=0.6, medio=8)` (76) | Filtro adaptado (raíz de coseno alzado). |
| `_sin_interferencia(y, fs)` (91) | Recorta rayas estrechas, como las que mete el USB. |
| `demodular(ruta, rs=72000, fsuave=None, log=print, progreso=lambda p: None)` (116) | Demodulador OQPSK: portadora, fase y reloj sacados de la propia señal. |
| `_viterbi(suaves)` (213) | Decodificador convolucional de GNU Radio. |
| `_variante(I, Q, v)` (240) | Recompone los bits según la ambigüedad de fase. |
| `_bits_diferenciales(octetos)` (255) | Deshace la codificación diferencial. |
| `_sincronismos(bits, minimo=28)` (260) | Busca la palabra de sincronismo de trama. |
| `_alineados(I, Q, v)` (278) | Cuenta sincronismos alineados de una variante. |
| `_tramos_de_fase(I, Q, log, progreso)` (284) | Resuelve la fase de la señal por tramos. |
| `_tramas_por_tramos(I, Q, tramos, log, progreso)` (306) | Junta las tramas válidas de todos los tramos sin repetirlas. |
| `_pn(n)` (324) | Secuencia del aleatorizador CCSDS. |
| `_tramas(bits, log, progreso)` (332) | Se queda con las tramas que pasan Reed-Solomon. |
| `_paquetes(tramas)` (366) | Reconstruye los paquetes CCSDS de cada canal virtual. |
| `_tablas_jpeg()` (396) | Tablas JPEG estándar. |
| `_decodificar_mcus(datos, q, tablas)` (435) | Convierte un paquete del instrumento en bloques de imagen. |
| `_imagenes(paquetes, carpeta, rotar, log)` (487) | Arma y guarda las imágenes por canal y la compuesta. |
| `decodificar(ruta, carpeta, rotar=False, log=print, progreso=lambda p: None)` (540) | Flujo completo: de la grabación a las imágenes. |
| `es_meteor(norad, nombre='')` (570) | Dice si el satélite es un Meteor. |
| `frecuencia_en_nombre(nombre)` (574) | Lee la sintonía del nombre del archivo. |
| `satelite_en_nombre(nombre)` (580) | Reconoce el Meteor por el nombre del archivo. |
| `veredicto(res)` (588) | Frase de resultado para el diario. |
| `cascada(ruta, png, titulo)` (599) | Dibuja la cascada de toda la I/Q. |

## `radiopases/marina.py`

Baliza en Morse y telemetría AX.25 de MARINA desde la IQ. *(292 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_marina(norad, nombre='')` (36) | Reconoce a MARINA. |
| `portadoras_cw(z)` (42) | Localiza las transmisiones en Morse de la IQ. |
| `_morse(z, desfase, corte, umbral)` (72) | Lee un tramo de Morse por umbral y duraciones. |
| `baliza(z)` (98) | Lee la baliza y acepta solo las que dos demodulaciones leen igual. |
| `_indicativos(trama)` (119) | Indicativos de la cabecera AX.25. |
| `_tramas_de_bits(bits)` (128) | Separa las tramas HDLC con CRC correcto. |
| `_rafagas(z)` (143) | Localiza las ráfagas de datos. |
| `paquetes(z, max_segundos=90, progreso=lambda p: None)` (162) | Demodula 9600 G3RUH con varios filtros, desfases y fases. |
| `_dur(s)` (192) | Escribe una duración en días, horas y minutos. |
| `_n(x, dec)` (198) | Número con coma decimal. |
| `_temp(v)` (202) | Temperatura en centésimas. |
| `_ejes(v)` (206) | Junta los tres ejes de un sensor. |
| `campos(linea)` (210) | Traduce una línea de telemetría. |
| `es_mensaje(texto)` (246) | Distingue un texto para personas de la telemetría. |
| `analizar(ruta_iq, carpeta, log=print, progreso=lambda p: None)` (255) | Análisis completo de MARINA y CSV. |

## `radiopases/marina_cw.py`

Pitidos limpios y cascada de la baliza Morse de MARINA para las publicaciones. *(67 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_sin_portadora(x, desfase, destino=0)` (21) | Desplaza la portadora. |
| `baliza(ruta_iq, dur)` (25) | Pitidos y cascada de la baliza más fuerte. |
| `cascada(esp, t=None, ancho=960, alto=300)` (52) | Recorte fijo o móvil de la cascada. |
| `poner(b, esp, y, alto, t=None)` (62) | Coloca la cascada con su rótulo. |

## `radiopases/marina_imagen.py`

Arma la imagen de MARINA con los fragmentos de uno o varios pases. *(196 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_almacen()` (26) | Ruta del archivo de fragmentos guardados. |
| `leer_fragmento(texto)` (30) | Valida una línea IMG. |
| `guardar(textos)` (46) | Suma los fragmentos a los ya guardados. |
| `_seguidos(partes)` (67) | Une los fragmentos desde el primero hasta el primer hueco. |
| `_filas_png(datos)` (75) | Dibuja las filas legibles de un PNG cortado. |
| `dibujar(partes, total)` (132) | Imagen completa o parcial. |
| `armar(textos, carpeta)` (157) | Flujo completo para un pase. |
| `guardada(carpeta, solo)` (177) | La imagen más leída entre las que este pase trajo, con lo guardado. |

## `radiopases/melodia.py`

Melodías de baliza: detección y limpieza. *(163 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_picos(x)` (20) | Pico más destacado de cada instante. |
| `_artefacto(g)` (29) | Reconoce falsas melodías. |
| `detectar(x, umbral_db=14.0, min_nota=0.1, hueco=2.0, min_notas=4, min_alturas=3, relajar=True)` (47) | Detecta con umbral normal y, si no hay nada, sensible. |
| `_detectar(x, umbral_db, min_nota, hueco, min_notas, min_alturas)` (60) | Forma notas y grupos y aplica los criterios. |
| `detectar_iq(y, min_nota=0.2, hueco=2.0, min_notas=4, min_alturas=3)` (98) | Melodía débil en audio demodulado del IQ. |
| `_limpiar(seg, fmax=2200)` (131) | Paso banda y resta espectral de ruido. |
| `_wav(ruta, y)` (142) | Escribe un WAV mono. |
| `procesar(x, m, res_dir, pref='melodia', margen=6.0)` (147) | Recorta, limpia y dibuja una melodía. |

## `radiopases/mensajes.py`

Mensajes de texto dentro de las tramas comprobadas de cualquier satélite. *(80 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_limpiar(t)` (19) | Quita líneas vacías de los extremos sin tocar el sangrado. |
| `_parece_texto(t)` (29) | Dice si un trozo legible es algo escrito para leer. |
| `extraer(d)` (36) | Texto legible dentro de una trama. |
| `traduccion(texto)` (47) | Traducción revisada de un mensaje conocido. |
| `_tramas(o)` (51) | Recorre el resultado y entrega cada trama. |
| `buscar(res)` (62) | Mensajes distintos de todo el pase. |

## `radiopases/nightjar.py`

Paquetes de NIGHTJAR (FSK 4800, AX.25 G3RUH) desde la IQ. *(181 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_nightjar(norad, nombre)` (26) | Reconoce a NIGHTJAR por NORAD o nombre. |
| `_flujos(z, desfases, cortes=(3000, 3800, 5000), fases=range(0, SPS, 2))` (31) | Bits des-mezclados y des-codificados para cada desfase, filtro y fase de muestreo. |
| `_hdlc(bits)` (48) | Tramas HDLC con CRC correcto e indicativos legibles. |
| `_esperados(trama)` (70) | Bits que debería dar una trama ya comprobada, para reconocerla aunque tenga errores. |
| `censo(z, tramas, desfase)` (80) | Ciclos de cuatro paquetes oídos, comparando con los ya comprobados. |
| `resumen_telemetria(tramas)` (117) | Mensaje, indicativo y contador de segundos: solo lo que se puede afirmar. |
| `analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None)` (135) | Lee los paquetes de la grabación IQ y guarda CSV y KISS. |

## `radiopases/ootb.py`

Paquetes y melodía de Out of the Box desde la IQ. *(251 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_ootb(norad, nombre)` (34) | Reconoce a Out of the Box por NORAD o nombre. |
| `melodias(y)` (39) | Fragmentos de la melodía en el audio demodulado del IQ; exige notas exactas. |
| `rafagas(z)` (79) | Ráfagas MSK y la desviación de su portadora, por las dos líneas de la señal al cuadrado. |
| `_demodular(x, portadora)` (109) | Demodulación coherente de un tramo con varias portadoras, velocidades y fases. |
| `_bytes(blandos, pol)` (140) | Pasa los símbolos blandos a bytes. |
| `_valida(b)` (145) | Trama con longitud y CRC correctos, o nada. |
| `_leer_grupo(grupo)` (153) | Trama de las candidatas de un mismo instante; corrige como mucho un símbolo. |
| `_leer_rafaga(z, a, b, portadora)` (184) | Todos los paquetes de una ráfaga. |
| `analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None)` (204) | Lee la IQ, busca las ráfagas y guarda los paquetes con CRC. |

## `radiopases/optisat.py`

Tramas de OptiSat a 4800 baudios. *(147 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_optisat(norad, nombre='')` (26) | Reconoce OptiSat por NORAD o por nombre. |
| `_pulso(bt, sps=20)` (30) | Forma de pulso GMSK para el BT pedido. |
| `_rafaga(T, fo, trozos, pulsos, plantilla, pols)` (40) | Busca la cabecera y prueba las mejores variantes de una ráfaga. |
| `analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None)` (68) | Flujo completo de OptiSat y archivos de salida. |

## `radiopases/optisat_tm.py`

Separa los registros de telemetría dentro de las tramas de OptiSat. *(95 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_trozos(info)` (24) | Parte la información de una trama en trozos de registro. |
| `estructurar(tramas)` (38) | Junta los trozos de varias tramas en registros y cuenta las tramas perdidas. |
| `guardar_csv(est, ruta)` (89) | Guarda los registros reensamblados en un CSV. |

## `radiopases/origami.py`

Baliza CW con telemetría de FO-126 (OrigamiSat-2) desde la IQ. *(266 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_origami(norad, nombre='')` (34) | Reconoce FO-126 por NORAD o nombre. |
| `_portadoras(z, maximo=3)` (41) | Busca líneas estrechas que se encienden y apagan. |
| `_banda_base(z, hz)` (62) | Centra la portadora siguiendo su deriva y reduce el muestreo. |
| `_tramos(on)` (79) | Parte una señal encendido/apagado en tramos iguales. |
| `_palabras(on)` (84) | Lee las palabras morse de una señal encendido/apagado. |
| `_leer(b)` (108) | Vota entre 16 ajustes y separa las tramas por los silencios. |
| `_parecido(a, b)` (137) | Compara dos palabras tolerando dos letras distintas. |
| `_byte(w)` (141) | Acepta solo dos dígitos hexadecimales; si no, ??. |
| `_alinear(resto)` (145) | Deja 28 posiciones sin inventar las dudosas. |
| `_armar(seg)` (170) | Saca los 28 bytes de un tramo. |
| `_num(by, i)` (185) | Valor de un byte o None. |
| `traducir(by)` (189) | Campos deducidos de los 28 bytes. |
| `tramas_de(segmentos, inicio_utc=None)` (202) | Acepta las tramas con encabezado u hora coherente. |
| `analizar(num, ruta_iq, utc0, carpeta, log=print, progreso=lambda p: None)` (224) | Flujo completo de FO-126 y archivos de salida. |

## `radiopases/paralelo.py`

Reparto de trabajos lentos entre varios núcleos. *(28 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `repartir(funcion, tareas)` (15) | Ejecuta una función sobre muchas tareas en varios procesos y entrega los resultados en orden. |

## `radiopases/patrones.py`

Búsqueda estadística de campos, textos escondidos y fotos en las tramas. *(460 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `tramas_de(res)` (37) | Tramas comprobadas de un resultado. |
| `reunir(res)` (59) | Tramas del pase analizado, en orden y sin repetir. |
| `grupos(tramas)` (69) | Separa las tramas por clase. |
| `_crc16(d, poli, ini, reflejado, final=0)` (79) | CRC de 16 bits. |
| `sumas_finales(datos)` (105) | Comprobaciones que cuadran en todas las tramas. |
| `campos(tramas)` (123) | Deduce qué es cada tramo de bytes. |
| `_modelo()` (218) | Modelo de pares de letras. |
| `evidencia(texto)` (234) | Cuánto se parece a lenguaje. |
| `_cuentas(letras)` (247) | Veces que sale cada letra. |
| `_prbs(n, taps, estado, ancho)` (251) | Secuencia de un aleatorizador. |
| `transformaciones(d)` (265) | Maneras sencillas de esconder texto. |
| `_envueltos(d)` (289) | Textos en Base64, hexadecimal o compresión. |
| `_hallazgos(datos)` (305) | Textos candidatos de unas tramas. |
| `_parecidos(a, b)` (324) | Dice si dos textos son el mismo. |
| `textos_ocultos(datos, controles=CONTROLES)` (331) | Textos que superan lo que da el azar. |
| `archivos_dentro(tramas, carpeta=None)` (355) | Fotos y archivos dentro de los datos. |
| `mapa(tramas, ruta)` (405) | Imagen de los bytes de todas las tramas. |
| `analizar(res, carpeta=None, log=print)` (421) | Toda la búsqueda para un pase. |
| `informe(p, nombre)` (447) | Resultado en Markdown. |

## `radiopases/perfiles.py`

Perfiles de gr_satellites que la versión instalada no trae (Geoscan 1 a 6, CANVAS, ARICA-2, etc.). *(52 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `carpeta_perfiles()` (33) | Carpeta donde se escriben los perfiles propios, dentro de la carpeta de datos. |
| `escribir(norad, carpeta=None)` (37) | Escribe el perfil de un satélite de la tabla y devuelve su ruta. |

## `radiopases/plantilla.py`

Diseño único de las publicaciones de Instagram. *(255 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `fnt(s, b=False)` (28) | Fuente del tamaño pedido. |
| `con_pase(funcion)` (39) | Decorador que deja a mano la captura de cada publicación. |
| `geometria(r=None)` (51) | Altura máxima, distancia mínima, rumbo y dificultad del pase, redondeados. |
| `linea_pase(r=None)` (68) | Línea corta del pase para láminas y tarjetas. |
| `texto_pase(r=None)` (74) | Frase del pase para el texto de Instagram. |
| `texto_ajustado(d, xy, texto, tam, color, ancho=W - 120, negrita=False, anchor='la')` (84) | Escribe una línea y reduce la letra hasta que quepa. |
| `lugar(perfil)` (91) | Ciudad y locator de 4 caracteres. |
| `firma(perfil)` (96) | Indicativo, ciudad y locator de 4 caracteres. |
| `radio(r)` (100) | Radio de la captura, sin el modo. |
| `antena(r)` (104) | Antena de la captura, si está descrita. |
| `equipo(r)` (110) | Radio y antena. |
| `con_que(r)` (114) | Frase según se recibiera con SDR o con radio de mano. |
| `fecha(r, seg=0.0)` (118) | Fecha local, sin hora. |
| `mhz(f)` (122) | Frecuencia con coma decimal. |
| `pantalla(perfil, r, nombre, que, tecnica, explica='', nota='', visual=None, ajuste='estirar', caja=CAJA_VISUAL)` (126) | La pantalla estándar: nombre, qué es, línea técnica, señal, nota y firma. |
| `pon(b, visual, caja=CAJA_VISUAL, ajuste='estirar')` (144) | Coloca una imagen en el recuadro de la señal. |
| `espectrograma(x, fs, fmin=0.0, fmax=2000.0, nperseg=2048, piso=30)` (156) | Espectrograma de un audio como imagen. |
| `ejes(b, fmin, fmax, caja=CAJA_VISUAL)` (163) | Escribe las frecuencias sobre el espectrograma. |
| `revelado(im, parte)` (169) | Imagen en penumbra que se va descubriendo. |
| `pantalla_cw(perfil, r, nombre, clip, fs, tono=None, nota='Señal real: solo filtrada y nivelada.', que='')` (177) | La pantalla estándar de una baliza CW. |
| `cursor(b, parte, caja=CAJA_VISUAL)` (189) | Copia con el cursor en la posición pedida. |
| `video(salida, cuadro, dur, audio, fps=FPS)` (196) | Une los cuadros con el audio en un MP4 sin metadatos. |
| `lamina(perfil, nombre, titulo, sub='', color=ORO, k=None, n=None)` (211) | Base de una lámina de carrusel, con cabecera y firma. |
| `texto(perfil, gancho, parrafos, frecuencia, satelite, extra='')` (227) | Texto de la publicación con frecuencia, firma y 5 etiquetas. |
| `fila(d, y, titulo, detalle)` (239) | Recuadro con título y detalle. |
| `foto(b, y, ruta, alto=330, ancho=900)` (246) | Pega una foto centrada y acreditada. |

## `radiopases/publicar_camsat.py`

Publicación de Instagram de CAS-2T: carrusel, video y texto. *(146 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_legibles(consenso)` (22) | Grupos como texto público. |
| `presentacion(nombre, fecha, ind, lugar, foto)` (27) | Diapositiva que presenta el satélite. |
| `datos(nombre, fecha, n, consenso, ind, lugar)` (37) | Diapositiva con los 13 grupos recibidos. |
| `tarjeta_satelite(nombre, ind, lugar, foto, orbita)` (53) | Tarjeta pública del satélite. |
| `conclusion(nombre, n, repetidos, ind, lugar)` (65) | Diapositiva de conclusión. |
| `texto(nombre, fecha, n, repetidos, consenso, ind, lugar)` (80) | Texto de Instagram. |
| `publicar_camsat(cid)` (89) | Crea el paquete de publicación de CAS-2T. |

## `radiopases/publicar_canvas.py`

Publicación de Instagram de CANVAS: carrusel, video y texto. *(174 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_filas(d, y, filas, color, alto=104)` (22) | Cajas de título y texto. |
| `_curva(d, y, x, series, titulo, unidad, dec)` (31) | Dibuja una curva de los datos del pase. |
| `diapositivas(perfil, cv, foto, orbita, sonido, fecha)` (48) | Arma las diapositivas en orden. |
| `texto(perfil, cv, fecha, freq)` (104) | Texto de Instagram. |
| `_sonido(x, segundos, fs=48000)` (113) | Junta las ráfagas reales para el video. |
| `publicar_canvas(cid)` (128) | Crea el paquete de publicación de CANVAS. |

## `radiopases/publicar_datos.py`

Publicación de Instagram para pases que solo traen datos. *(509 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_num(x, dec=1)` (29) | Número con coma decimal. |
| `_rango(valores, unidad, dec=0)` (33) | Primer y último valor de una serie, con su unidad. |
| `_seg(r, utc)` (38) | Segundo de la grabación que corresponde a una hora UTC. |
| `tiene_datos(r)` (43) | Dice si la captura tiene datos publicables. |
| `resumen(r)` (47) | Reúne lo publicable de los datos de una captura. |
| `_marina(r, ma)` (113) | Valores de la publicación de MARINA. |
| `_kostka_debil(r, raf)` (140) | Resumen de las balizas KOSTKA sin CRC verificado. |
| `_trozos(r)` (167) | Carga la IQ y el audio para dibujar y hacer sonar las ráfagas. |
| `_panel(senal, es_iq, t, ancho, alto)` (178) | Espectrograma de una sola ráfaga. |
| `_centro(d, y, texto, tam, color, negrita=False, x=W // 2, ancho=W - 110)` (190) | Escribe texto centrado que quepa en su espacio. |
| `foto_recibida(r)` (197) | Foto armada de las tramas, aclarada si llegó casi negra. |
| `_tarjeta(r, R, perfil, nombre, tiempos, senal, es_iq, foto, hora, sonido=None)` (212) | Dibuja la tarjeta de 1080 por 1350. |
| `_sonido(sonido, tiempos)` (238) | Une las ráfagas del audio real, filtradas y niveladas. |
| `_txt(d, x, y, texto, tam, color, ancho, negrita=False, anchor='la')` (255) | Escribe un texto reduciendo la letra hasta que quepa. |
| `_escena(R, esc, k, n_esc, filas, omit, panel, nombre, perfil)` (262) | Dibuja la escena del video de un subsistema. |
| `carrusel(r, R, perfil, nombre, foto, hora)` (285) | Genera el informe de telemetría en imágenes para un carrusel. |
| `_video(P, base, wav_burst, y, tarjeta, cajas, tiempos, esc, omit, r, R, perfil, nombre, senal, es_iq, sonido, ini, fichas=())` (351) | Arma el video con las ráfagas, una escena por subsistema y el cierre. |
| `texto_publicacion(r, R, perfil, nombre, hora, con_video)` (410) | Redacta el texto de Instagram. |
| `publicar_datos(cid, n=1, correo_op='')` (446) | Crea la tarjeta, el video y el texto de los datos de un pase. |

## `radiopases/publicar_fm.py`

Publicación de Instagram de un pase por un repetidor FM. *(132 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `hay_voces(r)` (21) | Dice si hay voces suficientes para publicar. |
| `paquete(r, log=print)` (28) | Crea el video, las láminas y el texto. |
| `publicar_fm(cid)` (131) | Crea el paquete de una captura. |

## `radiopases/publicar_geoscan.py`

Carrusel de Instagram de un pase Geoscan. *(89 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `carrusel(r, perfil, nombre, foto, hora, censo, tarjeta, dur)` (21) | Dibuja las láminas: presentación, telemetría, foto, transmisiones, tarjeta y resumen. |

## `radiopases/publicar_marina.py`

Publicaciones de Instagram de la imagen y de los mensajes de MARINA. *(339 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_imagen(r)` (26) | Elige la imagen con más filas. |
| `hay_imagen(r)` (33) | Dice si hay imagen suficiente para publicar. |
| `_wav(destino, y)` (37) | Escribe el audio del video. |
| `_sonido(r, destino, dur=DUR, solo_imagen=True)` (45) | Sonido de los paquetes recibidos. |
| `paquete(r, log=print)` (71) | Crea el video, las láminas y el texto. |
| `_mensajes(r)` (174) | Textos para personas entre los paquetes. |
| `hay_mensaje(r)` (178) | Dice si hay mensaje que publicar. |
| `_renglones(dr, texto, tam, ancho=940)` (182) | Parte el mensaje en renglones. |
| `_escribir(dr, texto, y, tam, color, n=None, negrita=True, cx=540)` (199) | Escribe el mensaje centrado. |
| `paquete_mensaje(r, log=print)` (211) | Video, láminas y texto de un mensaje. |
| `publicar_marina(cid)` (333) | Crea el paquete de una captura. |
| `publicar_marina_mensaje(cid)` (338) | Crea el paquete del mensaje de una captura. |

## `radiopases/publicar_meteor.py`

Publicación de Instagram de una imagen LRPT de Meteor. *(159 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_bloque(im)` (20) | Recorta el tramo continuo de imagen más alto. |
| `_imagen(r)` (31) | Abre la imagen decodificada. |
| `hay_imagen(r)` (39) | Dice si hay imagen suficiente para publicar. |
| `_sonido(r, destino)` (44) | Saca de la IQ un trozo audible de la señal. |
| `paquete(r, log=print)` (67) | Crea el video, las láminas y el texto. |
| `publicar_meteor(cid)` (158) | Crea el paquete de una captura. |

## `radiopases/publicar_origami.py`

Publicaciones de Instagram de FO-126: CW, telemetría y conjunta. *(257 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_num(x, dec=1)` (25) | Número con coma decimal. |
| `valores(tramas)` (29) | Rango leído de cada magnitud. |
| `_base(kicker, titulo, color=OR)` (42) | Fondo común de las imágenes. |
| `_pie(d, ind, lugar, extra)` (46) | Pie con indicativo y aviso. |
| `_filas(d, y, vals, visibles, alto=118)` (50) | Dibuja los valores en cajas. |
| `tarjeta_telemetria(nombre, vals, n, fecha, ind, lugar, foto=None)` (58) | Tarjeta de solo telemetría. |
| `_filas_ficha(d, y, filas)` (70) | Filas de una ficha. |
| `presentacion(nombre, fecha, ind, lugar, foto)` (82) | Diapositiva que presenta el satélite. |
| `tarjeta_satelite(nombre, ind, lugar, foto, orbita)` (92) | Tarjeta pública del satélite, sin datos del pase. |
| `conclusion(nombre, n, vals, ind, lugar)` (104) | Diapositiva de conclusión. |
| `_envolvente(x, fs)` (120) | Envolvente del audio CW para la traza. |
| `_cuadro_cw(fondo, env, t, texto, y0, alto)` (127) | Cuadro de video con la traza de puntos y rayas. |
| `_texto_visto(palabras, t0, t)` (143) | Indicativo y avance según suena, sin mostrar bytes. |
| `_video(salida, wav, dur, cuadro)` (153) | Codifica un video con ffmpeg. |
| `textos(nombre, freq, vals, n, fecha, ind, lugar)` (164) | Los tres textos de Instagram. |
| `publicar_origami(cid)` (178) | Crea las tres publicaciones de FO-126. |

## `radiopases/publicar_so127.py`

Publicación de Instagram de SO-127: carrusel, video y texto. *(343 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_base(k, n, titulo, sub, color)` (29) | Fondo y encabezado de una diapositiva. |
| `_tarjetas(d, y, filas, color, alto=128)` (33) | Cajas de título y texto. |
| `bloques(paquetes)` (41) | Bloques de imagen que traen los paquetes. |
| `_historia(d, y, serie, color)` (50) | Dibuja la curva de una serie de 30 muestras. |
| `_datos_tm(o)` (64) | Filas de estado y series de la telemetría. |
| `_segundos(o)` (77) | Momentos con un paquete comprobado. |
| `_voz_48k(o)` (83) | La voz recuperada, lista para el video. |
| `_recibido(o)` (89) | Lista en orden de todo lo leído, con su comprobación. |
| `diapositivas(o, paquetes, imagen, foto, iq, orbita, ind, lugar, fecha)` (103) | Arma las diapositivas en orden. |
| `texto(o, n_bloques, fecha, freq, ind, lugar, nombre, id0)` (232) | Texto de Instagram. |
| `_video(salida, wav, laminas, paquetes, o, x, total_bloques, gancho=None)` (250) | Video con las diapositivas y el sonido real. |
| `publicar_so127(cid)` (301) | Crea el paquete de publicación de SO-127. |

## `radiopases/publicar_texto.py`

Publicación de Instagram de un mensaje de texto recibido. *(248 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `hay_mensaje(r)` (23) | Dice si el propio satélite envió texto. |
| `_mono(tam)` (28) | Letra de ancho fijo para los dibujos de texto. |
| `_renglones(texto)` (40) | Parte el mensaje en renglones. |
| `_escribir(dr, texto, y0, alto, visibles=None)` (47) | Dibuja el mensaje, entero o a medio escribir. |
| `_rafaga(r, segundo)` (62) | Sonido real del paquete del mensaje. |
| `_baliza(r)` (89) | La baliza Morse real del pase a tono fijo, para que el video no quede mudo. |
| `_dibujo_rafaga(r, segundo)` (102) | Espectrograma de la ráfaga del mensaje. |
| `paquete(r, nota='', log=print)` (118) | Crea el video, las láminas y el texto. |
| `publicar_texto(cid)` (247) | Crea el paquete de una captura. |

## `radiopases/publicar_voz.py`

Paquete de Instagram cuando un análisis recupera voz digital CODEC2. *(266 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `reconocer(grupos)` (38) | Dice si los paquetes son de la grabación conocida del Quijote. |
| `fuente(r)` (51) | Datos de voz de una captura. |
| `hay_voz(r)` (60) | Dice si hay voz suficiente para publicar. |
| `escena_quijote(w, h)` (72) | Ilustración propia de molinos y satélite. |
| `_leer_voz(ruta)` (111) | Filtra y nivela la voz. |
| `_tonos(carpeta_audio, inicio, sep)` (120) | Recorta los dos tonos de la señal desde la IQ. |
| `paquete(r, log=print)` (139) | Crea el video, la portada, el carrusel y el texto. |
| `publicar_voz(cid)` (265) | Crea el paquete de voz de una captura. |

## `radiopases/publish.py`

Paquetes para publicar o reportar. *(373 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_cargar(cid)` (16) | Lee el resultado de una captura. |
| `_sha(carpeta)` (20) | Escribe las sumas SHA-256 del paquete. |
| `_fmt_utc(iso)` (28) | Formatea una hora. |
| `publicar_sstv(cid, n=1, correo_op='')` (33) | Paquete de una imagen SSTV. |
| `_ariss(P, r, s, perfil, loc)` (78) | Texto con los campos del formulario de ARISS. |
| `_comunidad(P, r, s, perfil, loc, correo_op)` (103) | Reporte de recepción para compartir. |
| `publicar_cw(cid, correo_op='')` (123) | Paquete de CW de tono fijo. |
| `publicar_melodia(cid, n=1, correo_op='')` (161) | Paquete de una melodía. |
| `publicar_cw_deriva(cid, n=1, correo_op='')` (198) | Paquete de CW con deriva. |
| `_escenas_pase(r)` (237) | Elige las escenas del video del pase. |
| `publicar_pase(cid, n=1, correo_op='')` (293) | Un solo video con todos los hallazgos publicables. |

## `radiopases/rs_ccsds.py`

Corrección Reed-Solomon (255,223) CCSDS para los paquetes SSDV. *(109 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_mul(a, b)` (24) | Multiplica dos elementos de GF(256). |
| `_raiz(i)` (28) | Raíz i del polinomio generador. |
| `sindromes(bloque)` (32) | Síndromes de un bloque; todos cero si no hay errores. |
| `corregir(bloque, borrados=())` (42) | Corrige errores y borrados de un bloque (2 errores + borrados hasta 32) o devuelve None. |

## `radiopases/sat.py`

Datos de SatNOGS, TLE, órbita y pases. *(231 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_leer(nombre, forzar=False)` (15) | Lee una lista de SatNOGS, renovando la caché si es vieja. |
| `actualizar()` (30) | Fuerza la descarga de las tres listas. |
| `base()` (36) | Satélites, transmisores y TLE indexados. |
| `norads_de(s)` (48) | Números NORAD asociados a un satélite. |
| `tle_de(s, tles)` (52) | TLE de un satélite en las referencias. |
| `epoca_tle(tle)` (59) | Fecha de los elementos orbitales. |
| `numero_catalogo(campo)` (65) | Número de catálogo de un TLE: clásico o alpha-5. |
| `tle_valido(tle, norads)` (73) | Valida un TLE. |
| `tle_de_pase(pj, norads)` (89) | TLE del pass.json si es válido. |
| `elegir_tle(tle_ref, pj, norads, utc0)` (98) | Elige el TLE más cercano a la grabación. |
| `buscar_satelite(norad)` (108) | Satélite, transmisores y TLE por NORAD. |
| `buscar(q, limite=25)` (116) | Búsqueda por nombre o número. |
| `observador(perfil)` (137) | Observador de ephem para la estación. |
| `tabla_orbita(tle, utc0, dur, f_sat_hz, f_sint_hz, perfil, paso_s=30)` (143) | Geometría y Doppler durante la grabación. |
| `en_instante(tle, utc, perfil)` (161) | Elevación, distancia y azimut en un momento. |
| `vecinos(sat, f_sint_hz, utc0, dur, perfil, ancho_hz=30000.0)` (167) | Satélites visibles con frecuencias cercanas. |
| `aviso_orbita(tle)` (199) | Aviso para satélites en órbita muy baja. |
| `proximos_pases(norads, horas, perfil, min_elev=10.0)` (208) | Pases futuros. |

## `radiopases/server.py`

Servidor local y API. *(314 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_json(h, obj, code=200)` (22) | Responde con JSON. |
| `_archivo(h, ruta, rango=None)` (27) | Sirve un archivo, entero o por rango. |
| `_galleta(h)` (48) | Nombre de la cookie de sesión de este puerto. |
| `_igual(a, b)` (52) | Compara dos claves sin revelar por tiempos cuánto coinciden. |
| `_autorizado(h)` (56) | Comprueba que la petición traiga la cookie con la clave. |
| `_nombre_subida(nombre)` (64) | Sanea el nombre y rechaza tipos de archivo no admitidos. |
| `_audio_de(r)` (73) | Audio de una captura, solo si está dentro de datos/. |
| `_inicio_de_reanalisis(r, au)` (80) | Decide qué hora usar al reanalizar sin perder la fracción de segundo. |
| `_abrible(ruta)` (87) | Decide qué se puede abrir: carpetas de datos/ y el borrador de correo. |
| `_leer_notas(i)` (98) | Lee notas.md aunque esté en otra codificación. |
| `_guardar_notas(i, texto)` (110) | Guarda las notas y añade la versión anterior al historial. |
| `_local(h)` (125) | Acepta solo peticiones de la propia app. |
| `_trabajo(fn, **kw)` (132) | Ejecuta una tarea en un hilo y guarda su estado. |
| `class H` (152) | Controlador de peticiones HTTP. |
| `H.log_message(self, *a)` (153) | Silencia el registro de cada petición. |
| `H.handle(self)` (156) | Ignora las conexiones que corta el navegador. |
| `H._cuerpo(self)` (163) | Lee el cuerpo JSON. |
| `H._descartar(self)` (169) | Lee y tira el cuerpo de una petición rechazada. |
| `H._subir(self, nombre)` (180) | Guarda una carga completa; si se corta, no deja nada a medias. |
| `H.do_GET(self)` (203) | Rutas de consulta y archivos. |
| `H.do_POST(self)` (241) | Rutas de acción. |
| `class Servidor` (296) | Servidor HTTP que no comparte puerto con otra copia en Windows. |
| `main(puerto=8765, abrir=True)` (301) | Abre el servidor en el primer puerto libre y el navegador. |

## `radiopases/so127.py`

Imagen, telemetría y voz de SO-127 (HADES-SA) por FSK de 800 y 200 baudios desde la IQ. *(639 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `class Modo` (45) | Cómo transmite un satélite de la familia HADES: baudios, tonos, dirección y largos. |
| `Modo.sps(self)` (57) | Muestras por símbolo. |
| `Modo.ventana_s(self)` (61) | Duración de la ventana de análisis. |
| `es_so127(norad, nombre='')` (72) | Reconoce SO-127 (HADES-SA) por NORAD o nombre. |
| `_tonos(x, sep=SEP, margen=0.0)` (79) | Busca la pareja de tonos separados 1600 Hz de una ventana. |
| `_crc_ok(p)` (96) | Dice si el CRC32 de un paquete SSDV cierra. |
| `_blandos(x, lo, hi, desvios=(0.0,), largos=(720, 1200), mezcla=(), sps=SPS)` (103) | Demodula la FSK de forma no coherente y coherente. |
| `_bits1(v)` (125) | Cuenta los bits en uno de un valor. |
| `_cabeceras(v, modo=SA)` (129) | Busca sincronías seguidas de un largo y tipo conocidos. |
| `_ssdv(v, vistos, borrados=(0, 10, 18, 26))` (154) | Acepta un paquete de imagen si cierra el CRC32, directo o tras Reed-Solomon con borrados. |
| `_ventana(z, a, n)` (175) | Trozo de la IQ normalizado. |
| `rastrear(z, log=print, progreso=lambda p: None, modo=SA, nombre='SO-127')` (180) | Recorre la IQ por ventanas y junta imagen, telemetría y posiciones de voz. |
| `_rejilla(z, r, progreso=lambda p: None)` (227) | Reintenta las posiciones de imagen cada 2,71 s. |
| `_voz(z, posiciones, progreso=lambda p: None, modo=SA)` (262) | Arma los mensajes de voz paquete a paquete. |
| `reloj_de_simbolos(z, fuertes, baud=BAUD, maximo=20)` (308) | Mide el reloj de símbolos en las ventanas con dos tonos, para decir si hubo señal. |
| `_imagen200(z, r, modo, log=print)` (331) | Busca paquetes de imagen a 200 Bd, que duran 10 s; solo con CRC32. |
| `_telemetria200(z, r, modo)` (369) | Segunda pasada a 200 Bd con filtros cortos; solo con CRC. |
| `buscar_200(z, log=print, progreso=lambda p: None, nombre='SO-127')` (395) | Telemetría, voz e imagen en el modo de 200 Bd. |
| `buscar_paquetes(z, log=print, progreso=lambda p: None, modo=SA, nombre='SO-127')` (410) | Junta el rastreo, la rejilla de imagen y la voz. |
| `_tablas_jpeg()` (424) | Tablas Huffman y de cuantización estándar de JPEG. |
| `_construir(cnt, vals)` (442) | Arma la tabla de códigos Huffman. |
| `class _Fin` (451) | Aviso interno: se acabaron los bits del paquete. |
| `class _Bits` (455) | Lector de bits de la carga de un paquete SSDV. |
| `_Bits.__init__(self, data, pos)` (456) | Prepara el lector en una posición de bit. |
| `_Bits.leer(self, k)` (459) | Lee n bits; avisa al llegar al final. |
| `_Bits.huff(self, tab)` (467) | Lee un código Huffman con la tabla dada. |
| `_ext(v, n)` (476) | Extiende el signo de un valor JPEG de n bits. |
| `_mcus_de(p, HT)` (480) | Decodifica los macrobloques de un paquete SSDV. |
| `imagen(paquetes)` (510) | Arma la imagen parcial 320x240 con los paquetes válidos. |
| `sumar_imagen(out, orden, carpeta)` (535) | Completa la imagen SSDV con pases cercanos. |
| `analizar(num, ruta_iq, carpeta, log=print, progreso=lambda p: None)` (549) | Flujo completo de SO-127 y archivos de salida. |

## `radiopases/so127_tm.py`

Telemetría de SO-127: descifrado, comprobación y campos. *(108 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `crc16(d, c=65535)` (23) | CRC-16/CCITT-FALSE. |
| `descifrar(d)` (31) | Deshace el revuelto de AMSAT EA. |
| `abrir(cuerpo)` (44) | Paquete en claro solo si el CRC cierra. |
| `_temp(v)` (51) | Convierte un byte en grados. |
| `_n(v, dec=1)` (55) | Número con coma decimal. |
| `texto_buzon(datos)` (59) | Texto legible de un paquete de mensajes, con las repeticiones contadas. |
| `leer(p)` (67) | Campos de un paquete de telemetría. |

## `radiopases/so127_voz.py`

Voz CODEC2 700C de SO-127. *(56 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `c2dec()` (23) | Localiza el programa c2dec. |
| `tramas(carga)` (31) | Convierte un paquete en las 10 tramas de CODEC2. |
| `a_wav(grupos, ruta)` (37) | Escribe el audio, con silencio donde faltan paquetes. |

## `radiopases/ssdv.py`

Imágenes SSDV con Reed-Solomon y CRC32, para cualquier satélite. *(369 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `class Formato` (22) | Cabecera, largo y relleno de un formato SSDV. |
| `Formato.__init__(self, cab, largo, relleno=True)` (24) | Guarda la cabecera, el largo y el relleno. |
| `indicativo(cab)` (30) | Indicativo escrito en la cabecera SSDV. |
| `_portadora(x)` (42) | Desvío de la portadora de un trozo. |
| `_descifrar(v)` (48) | De símbolos blandos a bits (G3RUH y NRZI). |
| `_simbolos(m, pos)` (56) | Toma un valor por símbolo y deshace el giro MSK. |
| `_fase(r, ventana)` (61) | Sigue la fase de la portadora. |
| `_cabeceras(x, f)` (65) | Busca cabeceras de paquete en un bloque. |
| `_agrupar(hallados)` (83) | Deja una posición por paquete y descarta las aisladas. |
| `_quitar_relleno(bits, conf, f)` (93) | Quita los bits de relleno HDLC. |
| `_leer(v, fijo, f)` (109) | Extrae un paquete y la confianza de cada byte. |
| `_verificar(p)` (131) | Cabecera y CRC32 correctos. |
| `_corregir(p, conf, borrados=(0, 6, 12, 18, 24, 28, 31))` (136) | Reed-Solomon con borrados, validado con CRC32. |
| `_recuperar(z, ini, fijo, f)` (152) | Demodulación a fondo de un paquete. |
| `_de_bloque(x, f)` (207) | Busca cabeceras de paquete en un bloque de señal. |
| `_tarea(z, ini, fijo, f)` (211) | Recorta la señal que necesita un paquete para enviarla a un proceso. |
| `buscar_paquetes(z, f, log=print, progreso=lambda p: None, nombre='SSDV')` (217) | Todos los paquetes de imagen de un pase. |
| `en_tramas(tramas)` (263) | Paquetes SSDV dentro de tramas ya comprobadas. |
| `armar(paquetes)` (278) | Reconstruye la imagen; lo que falta queda gris. |
| `guardar(paquetes, detectados, carpeta, rel, log=print, nombre='SSDV', etiqueta='imagen')` (331) | Guarda las imágenes armadas y su resumen. |

## `radiopases/sstv.py`

SSTV Robot 36. *(213 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `frecuencia_instantanea(x)` (21) | Frecuencia del audio muestra a muestra. |
| `_indicador(fi)` (28) | Marca dónde hay sincronismo. |
| `_plegar(ind, periodos, celdas=600)` (33) | Superpone periodos y mide la altura del pico. |
| `ventanas_z(x, ventana=12.0, paso=3.0, progreso=None)` (44) | Puntuación Robot 36 por ventana. |
| `detectar(x, ventana=12.0, paso=4.0, umbral=4.2, progreso=None)` (60) | Une las ventanas que superan el umbral. |
| `_muestrear(fi, ta, tb, n)` (72) | Promedia la frecuencia en intervalos iguales. |
| `_a_nivel(f)` (79) | Convierte frecuencia en brillo. |
| `_calidad_lineas(fi, t_sync, P)` (83) | Calidad del sincronismo de cada línea. |
| `_cabecera(x, t0, t1, t_linea, P, minimo=0.64)` (94) | Inicio de la imagen según la cabecera VIS. |
| `decodificar_tramo(x, t0, t1, relleno=1.5, inicio=None)` (114) | Reconstruye una imagen. |
| `reparar(rgb, calidad, umbral=0.6, maximo=14)` (160) | Interpola líneas dañadas. |
| `mejorar_color(rgb_rep)` (170) | Filtra la imagen en color. |
| `mejorar_gris(gris)` (181) | Filtra la imagen en blanco y negro. |
| `guardar_imagenes(res, carpeta, prefijo)` (188) | Guarda las versiones de la imagen. |
| `clasificar(pct)` (210) | Clase según la fracción de líneas claras. |

## `radiopases/sstv_debil.py`

SSTV Robot 36 muy débil, desde la I/Q. *(287 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_fases(n)` (26) | Factores de fase que se prueban para el tono. |
| `metrica(z, ta, tb, tonos, fc, dev=3400.0, ventana=0.012, paso=PASO, nphi=24)` (30) | Energía que explica cada tono posible en cada instante de la I/Q. |
| `_plegado(t, q, periodos=(0.14988, 0.14992, 0.149955, 0.149975, 0.15, 0.15004))` (57) | Busca el pulso de sincronismo repetido cada 150 ms. |
| `_q(z, ta, tb, fc)` (70) | Cuánto destaca el tono de sincronismo en un tramo. |
| `detectar(z, progreso=None, umbral=7.0, ventana=18.0, salto=6.0)` (75) | Tramos con el ritmo de Robot 36 y su portadora. |
| `_contraste(z, a, b, fc, dev)` (109) | Cuánto concentra la señal un ajuste de portadora y desviación. |
| `_ajustar(z, a, b, fc)` (114) | Afina la portadora y la desviación FM. |
| `_inicio(z, t0, t1, fc, dev)` (121) | Instante de la primera línea, por los pulsos y la cabecera VIS. |
| `_planos(z, ini, fc, dev)` (152) | Energía de cada tono en cada punto de la imagen. |
| `_valor(E, sv, sh, g)` (173) | Valor más probable de cada punto tras promediar vecinos. |
| `_croma(C, sv, sh, g)` (179) | Color de la imagen, leído tono por tono. |
| `_rgb(y, cr, cb)` (189) | Une brillo y color en RGB. |
| `_componer(Y, C, suave)` (193) | Arma la imagen en color y en gris. |
| `leer(z, t0, t1, fc)` (200) | Ajusta, sincroniza y lee una imagen. |
| `buscar(z, log=print, progreso=None, saltar=())` (218) | Todas las imágenes débiles de una grabación. |
| `mejorar(z, r)` (235) | Mejora una imagen ruidosa: brillo demodulado de la I/Q y color limpio. |
| `guardar_imagenes(res, carpeta, prefijo)` (264) | Guarda los mismos archivos que el lector normal. |
| `audio_limpio(z, t0, t1, fc)` (278) | Audio demodulado siguiendo la portadora, sin sintetizar. |

## `radiopases/telemetria_completa.py`

Reúne todos los datos recibidos para las láminas, el video y el texto de Instagram. *(196 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_n(x, dec=0)` (20) | Número con coma decimal. |
| `_rango(v, unidad='', dec=0)` (24) | Valor o rango con su unidad. |
| `_geoscan(g)` (29) | Todos los campos de las balizas Geoscan. |
| `_usp(d)` (50) | Todos los campos de la telemetría USP. |
| `_funcube(d)` (59) | Todos los campos de AO-73. |
| `_hades(d)` (64) | Paquetes de UNNE-1B y HADES-L por tipo. |
| `_tmicrosat(d)` (83) | Tramas y comprobación GPS de T.MicroSat. |
| `_iqfsk(d)` (92) | Traduce las tramas SputniX que saca la ruta genérica. |
| `_arica2(d)` (99) | Láminas de la telemetría en Morse de ARICA-2. |
| `_marina(d)` (105) | Láminas de la telemetría de MARINA. |
| `bloques(r)` (116) | Reúne los datos publicables de una captura. |
| `basico(r, R)` (128) | Lámina de paquetes recibidos cuando los campos aún no se interpretan. |
| `laminas(perfil, nombre, bs, k0, n_total)` (143) | Dibuja las láminas de datos. |
| `n_laminas(bs)` (162) | Cuántas láminas hacen falta. |
| `texto(bs, tope)` (166) | Líneas de datos para el pie, con tope de caracteres. |
| `carrusel(r, perfil, nombre, foto, hora, tarjeta, bs, titular, estado)` (177) | Carrusel para satélites sin diseño propio. |

## `radiopases/tmicrosat.py`

Tramas de T.MicroSat-1 y T.MicroSat-2. *(272 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `modelo(norad, nombre='')` (27) | Reconoce T.MicroSat-1 o T.MicroSat-2. |
| `detector(z, ventana=0.16, salto=0.02, max_desf=4500)` (38) | Puntaje de ráfaga 9600 y desfase a lo largo del tiempo. |
| `_demodular(pre, g1, g2, nmax=1400)` (53) | Decisiones de símbolo con lazo de fase. |
| `_a_trama(pre, a, hdr=HDR)` (63) | De símbolos a trama; solo si el CRC cuadra. |
| `candidata(T, f, trozos, t_ini, pols=(1, -1), hdr=HDR)` (93) | Prueba las variantes coherentes en una ráfaga. |
| `_registros(tramas)` (113) | Une los fragmentos numerados de las balizas. |
| `gps(tramas, tle)` (133) | Compara los bloques GPS con la órbita. |
| `_dirs(d)` (159) | Origen y destino de una trama. |
| `audio_del_iq(ruta_iq, desf)` (165) | Audio FM demodulado del IQ, centrado en el satélite. |
| `analizar(ruta_iq, utc0, tle, perfil, f_hz, carpeta, rx=None, log=print, progreso=lambda p: None, num=1)` (180) | Flujo completo de T.MicroSat y archivos de salida. |

## `radiopases/universal.py`

Motor general: lo que se intenta con la I/Q de cualquier satélite. *(263 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_perfiles_ciegos(carpeta, f_hz)` (28) | Perfiles para satélites sin perfil propio. |
| `_con_senal(z, pares)` (46) | Deja las velocidades en las que hay ráfagas. |
| `_perfiles_del_satelite(norad)` (64) | Perfiles de gr_satellites que sirven para ese número de catálogo. |
| `_correr_iq(pf, ruta_iq, desfase=0)` (72) | Pasa una I/Q por un perfil de gr_satellites y devuelve sus tramas. |
| `ubicar(ruta_iq, norad, tramas, log=print, rafagas=8, ventana=4, paso=3)` (78) | Averigua en qué segundo de la grabación sonó cada trama. |
| `del_satelite(ruta_iq, norad, log=print)` (117) | Decodifica la I/Q con el perfil del satélite, varias veces. |
| `_con_sentido(segundo, palabras)` (140) | Descarta lecturas Morse que son ruido. |
| `morse(z)` (150) | Baliza Morse leída desde la I/Q. |
| `analizar(res, ruta_iq, utc0, tle, perfil, f_sintonia, f_sat, res_dir, rel, rx=None, log=print, progreso=lambda p: None, propio=False)` (174) | Completa el resultado con lo que encuentre el motor general. |

## `radiopases/usp.py`

Telemetría USP 9600 de Luča-1 (RS90S) desde la IQ. *(239 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_usp(norad, nombre='')` (47) | Reconoce un satélite con trama USP por NORAD o nombre. |
| `telemetria(trama)` (55) | Separa los campos de los bloques conocidos de una trama. |
| `candidatas(z, maximo=MAX_CANDIDATAS, progreso=lambda p: None)` (70) | Busca las posibles ráfagas de 9600 baudios en la IQ. |
| `_portadora_fina(y)` (101) | Afina la portadora de una ráfaga. |
| `variantes(y, fc)` (109) | Demodula un trozo con varias combinaciones de ajustes. |
| `simbolos(z, centro, fc_gruesa)` (126) | Junta todos los símbolos de una ráfaga candidata. |
| `_leer_bloque(rutas)` (142) | Llama al lector USP en un proceso aparte. |
| `buscar_tramas(z, log=print, progreso=lambda p: None, maximo=MAX_CANDIDATAS)` (155) | De una IQ centrada a las tramas distintas. |
| `_doppler(tle, utc0, n, perfil, f_hz)` (175) | Doppler en cada muestra según la órbita. |
| `_centrar(z, tle, utc0, perfil, f_sat, sintonia, corregido, avisos)` (181) | Deja el satélite cerca de 0 Hz en la IQ. |
| `_guardar(filas, tramas, carpeta, base)` (198) | Escribe el CSV y el KISS. |
| `analizar(num, ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None)` (210) | Flujo completo USP y archivos de salida. |

## `radiopases/usp_deframe.py`

Programa auxiliar: lector USP de gr_satellites. *(29 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `main(rutas)` (15) | Lee tramas USP con GNU Radio y las escribe en la salida. |

## `radiopases/uvsq.py`

Paquetes BPSK AX.25 de UVSQ-SAT NG desde la IQ. *(197 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_uvsq(norad, nombre)` (28) | Reconoce a UVSQ-SAT NG. |
| `rafagas(z)` (33) | Localiza las ráfagas en la IQ. |
| `_rrc(a, sps, span=8)` (55) | Filtro adaptado de raíz de coseno alzado. |
| `crc_ok(b)` (72) | Comprueba el CRC-16 de AX.25. |
| `tramas(simbolos)` (79) | Tramas HDLC con CRC en una fila de símbolos. |
| `leer_rafaga(z, t, dur)` (119) | Demodula una ráfaga BPSK. |
| `_indicativo(c)` (148) | Indicativo de un campo AX.25. |
| `analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None)` (152) | Flujo completo y archivos de salida. |

## `radiopases/video_pase.py`

Video del recorrido del satélite (hora, altitud, longitud, latitud) que une las grabaciones de un mismo pase. *(296 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `_iq_de_captura(au)` (26) | Busca la I/Q a 48 kHz de una captura. |
| `_tramo(r)` (40) | Audio, I/Q, pass.json y hora de la primera muestra de una captura. |
| `tramos_del_pase(cid)` (48) | Junta las capturas del mismo satélite que continúan el pase. |
| `posiciones(tle, instantes)` (69) | Latitud, longitud y altitud del satélite en cada instante. |
| `_doppler(tle, perfil, f_hz, desde, hasta)` (78) | Doppler previsto en función del tiempo. |
| `portadora(iq, t0)` (87) | Frecuencia de la portadora cada segundo en la I/Q. |
| `ajustar_hora_tle(ts, fr, previsto, aplicado)` (101) | Cuántos segundos va adelantado el satélite respecto al TLE. |
| `_voces(x)` (119) | Décimas de segundo con señal en un audio FM. |
| `_pista(tramos, inicio, total, es_fm)` (127) | Audio unido, con silencio en los huecos. |
| `_cascada(tramos, inicio, total, ancho, alto)` (147) | Cascada de todo el pase en una sola imagen. |
| `_paso(rango)` (175) | Separación de la cuadrícula del mapa. |
| `_texto(d, x, y, s, tam, color, negrita=False, ancla='mm')` (180) | Escribe texto en la imagen. |
| `_utc(t)` (185) | Hora UTC de un instante. |
| `publicar_video_pase(cid)` (190) | Crea el video del recorrido. |

## `radiopases/voz_fm.py`

Voces de un repetidor FM, sin ruido, desde la IQ. *(180 líneas)*

| Función (línea) | Qué hace |
|---|---|
| `es_repetidor(s, freq_mhz)` (27) | Dice si la señal elegida es un repetidor de voz FM. |
| `_discriminador(z)` (33) | Demodulador FM de la IQ. |
| `transmisiones(z)` (39) | Localiza los tramos con portadora por el silenciamiento del ruido. |
| `demodular(z, t0, t1, portadora_hz)` (60) | Audio de voz de un tramo, sin chasquidos. |
| `reducir_ruido(y, suelo_db=-20)` (76) | Resta el ruido de fondo (Ephraim-Malah). |
| `medir_voz(y)` (95) | Mide si el tramo tiene tono de voz. |
| `nivelar(y, objetivo=0.16)` (116) | Iguala el volumen de cada intervención. |
| `_guardar(ruta, y)` (128) | Escribe el WAV. |
| `analizar(ruta_iq, carpeta, log=print, progreso=lambda p: None)` (136) | Junta las voces limpias y la lista de transmisiones. |

