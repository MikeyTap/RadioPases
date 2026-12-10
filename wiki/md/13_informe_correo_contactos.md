# Informe, correo y contactos

## De una captura a un correo

**La app prepara; tú envías**

```mermaid
sequenceDiagram
  participant A0 as Tú
  participant A1 as Interfaz
  participant A2 as server.py
  participant A3 as informe y correo
  A0->>A1: Redactar correo
  A1->>A2: POST /api/correo
  A2->>A2: leer_captura valida el identificador
  A2->>A3: correo.crear
  A3->>A3: informe.crear: HTML y PDF
  A3->>A3: redactar, empaquetar CSV y KISS
  A3-->>A1: asunto, texto, adjuntos, versión en español
  A0->>A1: revisar y corregir
  Note over A0: El envío lo haces tú con tu programa de correo
```

La aplicación **no tiene código para enviar correo**. Genera `borrador.eml` (con la marca `X-Unsent`, para que Outlook lo abra como borrador), `correo.txt` y, si el idioma es inglés, la versión en español para revisar.

## `informe.hallazgos`

Es la **única fuente** de lo que se afirma en el PDF, en el correo y en parte del resumen. Cada bloque lleva un indicador de si está verificado.

| Bloque | Se presenta como |
|---|---|
| AO-73, T.MicroSat-1, AX.25 de KOSTKA con CRC, SSTV | Resultado |
| CW de KOSTKA, lectura débil de KOSTKA, melodías, CW con deriva | **Tentativo / sin verificar** |

El CW fijo y las tramas de la decodificación digital genérica no generan un bloque.

## Informe PDF

**informe.crear**

```mermaid
flowchart TD
  n_a[/"resultado.json y perfil"/]
  n_b["Construir el HTML con imágenes incrustadas"]
  n_c{"¿Hay Edge o Chrome?"}
  n_d(["Queda el HTML para imprimirlo"])
  n_e[["Navegador oculto con perfil temporal: imprimir a PDF"]]
  n_f{"¿Se creó un PDF de más de 1000 bytes?"}
  n_g(["PDF y HTML en la carpeta informe/"])
  n_a --> n_b
  n_b --> n_c
  n_c -->|"no"| n_d
  n_c -->|"sí"| n_e
  n_e --> n_f
  n_f -->|"no"| n_d
  n_f -->|"sí"| n_g
```

Todo el texto que viene de los datos se escapa antes de ponerlo en el HTML.

**Privacidad del informe y del correo:** usan el locator de **4 caracteres**. La elevación exacta solo aparece si marcas la casilla; si no, se dice «pase alto», «de altura media» o «bajo». La firma incluye el **nombre, indicativo y correo** que tengas en la estación, y el informe incluye la **ciudad**. Incluyen también la hora UTC de la grabación.

En capturas de **T.MicroSat-1**, el PDF lleva además una tabla con los primeros 12 bytes del campo de información de cada trama. Son bytes de la baliza del satélite y algún fragmento podría pertenecer a sus datos de GPS.

## Borrador de correo

- El destinatario se valida con una expresión estricta que no admite saltos de línea, lo que impide insertar cabeceras.
- Adjunta el PDF (o el HTML) y, si lo marcas, un ZIP con los CSV y KISS de AO-73, T.MicroSat-1 o KOSTKA.
- Muestra hasta 8 líneas por bloque; si hay más, muestra 6 y remite al informe.
- Sin datos decodificados, la interfaz recomienda no enviarlo como recepción.
- El enlace `mailto:` no puede llevar adjuntos y recorta los textos largos.

## Contactos (`contactos.py`)

| Fuente | Qué es |
|---|---|
| Directorio incluido | Direcciones y canales revisados, cada uno con su página de origen y fecha |
| Guardados por ti | `datos/contactos_guardados.json` |
| Buscador | Lee páginas de la web del operador que figura en SatNOGS |

Una dirección marcada con `auto: False` **no se rellena sola** como destinatario; hay que pulsar «usar». Es el caso de la de AO-73, publicada por el equipo en 2019 para otro fin y no anunciada para reportes. Los datos del directorio pueden quedar anticuados: revisa siempre la fuente.

### Buscador con límites

**contactos.buscar_en_web**

```mermaid
flowchart TD
  n_a[/"NORAD"/]
  n_b{"¿SatNOGS tiene la web del operador?"}
  n_x(["Usar los enlaces de búsqueda"])
  n_c["Tomar la siguiente página de la cola (máximo 7)"]
  n_d{"¿http(s), puerto normal e IP pública?"}
  n_e(["Se rechaza"])
  n_f["Descargar solo HTML, hasta 2 MB; revisar cada redirección"]
  n_g["Extraer direcciones escritas tal cual, con su contexto"]
  n_h["Encolar enlaces del mismo dominio con palabras de contacto"]
  n_i{"¿Quedan páginas y cupo?"}
  n_j(["Direcciones, páginas revisadas y errores"])
  n_a --> n_b
  n_b -->|"no"| n_x
  n_b -->|"sí"| n_c
  n_c --> n_d
  n_d -->|"no"| n_e
  n_d -->|"sí"| n_f
  n_f --> n_g
  n_g --> n_h
  n_h --> n_i
  n_i -->|"sí"| n_c
  n_i -->|"no"| n_j
  n_e --> n_i
```

Desde v7.2 la conexión se hace a la misma IP que se comprobó (el DNS no puede cambiarla entre medio), el certificado HTTPS se sigue comprobando contra el nombre y **no se usa el proxy del sistema**: si tu red lo exige, el buscador no funcionará.

El buscador **no reconstruye** direcciones ofuscadas ni envía datos del usuario. Que una dirección aparezca en una web no significa que reciban reportes ahí: puede ser de ventas, personal o antigua.
