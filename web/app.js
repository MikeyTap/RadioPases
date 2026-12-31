/* RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
   SPDX-License-Identifier: GPL-3.0-or-later
   Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE. */
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const api=async(u,b)=>{const r=await fetch(u,b===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});const j=await r.json();if(!r.ok||j.error)throw new Error(j.error||'error');return j};
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let perfil={},archivoSubido=null,actual=null;

function ver(v){$$('.vista').forEach(e=>e.classList.toggle('act',e.id==='v-'+v));$$('#nav button').forEach(b=>b.classList.toggle('act',b.dataset.v===v));
  if(v==='wiki'){const m=$('#marcoWiki');if(!m.src)m.src=m.dataset.src}
  if(v==='diario')cargarDiario();if(v==='pases'&&!$('#tablaPases tbody').children.length)pases()}
$('#nav').addEventListener('click',e=>{const b=e.target.closest('button');if(b)ver(b.dataset.v)});

/* ---------- estacion ---------- */
const CAMPOS=['indicativo','grid','altitud_m','utc_offset_h','nombre','correo','ciudad','cable_m','preamplificador','grabador'];
function pintarPerfil(){CAMPOS.forEach(c=>$('#p_'+c).value=perfil[c]??'');$('#hdrInd').textContent=perfil.indicativo||'—';$('#hdrGrid').textContent=perfil.grid||'—';
  $('#lampFfmpeg').className=perfil._herramientas?.ffmpeg?'on':'warn';$('#lampGr').className=perfil._herramientas?.gr_satellites?'on':'warn';
  const lista=(id,arr,act,clave)=>{$(id).innerHTML=arr.map((x,i)=>`<div class="fila ${i==perfil[act]?'activa':''}"><span>${esc(x.nombre)}</span><button data-a="usar" data-k="${clave}" data-i="${i}">usar</button><button data-a="borrar" data-k="${clave}" data-i="${i}">✕</button></div>`).join('')};
  lista('#listaRadios',perfil.radios,'radio_activo','radios');lista('#listaAntenas',perfil.antenas,'antena_activa','antenas')}
async function cargarPerfil(){perfil=await api('/api/perfil');pintarPerfil()}
document.addEventListener('click',e=>{const b=e.target.closest('[data-a]');if(!b)return;const k=b.dataset.k,i=+b.dataset.i,act=k==='radios'?'radio_activo':'antena_activa';
  if(b.dataset.a==='usar')perfil[act]=i;else if(perfil[k].length>1){perfil[k].splice(i,1);perfil[act]=0}pintarPerfil()});
$('#addRadio').onclick=()=>{const v=$('#nuevoRadio').value.trim();if(v){perfil.radios.push({nombre:v,notas:''});$('#nuevoRadio').value='';pintarPerfil()}};
$('#addAntena').onclick=()=>{const v=$('#nuevaAntena').value.trim();if(v){perfil.antenas.push({nombre:v});$('#nuevaAntena').value='';pintarPerfil()}};
$('#guardarPerfil').onclick=async()=>{CAMPOS.forEach(c=>perfil[c]=$('#p_'+c).value);['altitud_m','utc_offset_h'].forEach(c=>perfil[c]=parseFloat(perfil[c])||0);
  try{perfil=await api('/api/perfil',perfil);await cargarPerfil();$('#msgPerfil').textContent='✔ Estación guardada'}catch(e){$('#msgPerfil').textContent='✖ '+e.message}};
$('#actSat').onclick=async()=>{$('#msgPerfil').textContent='Descargando de SatNOGS…';try{await api('/api/actualizar',{});$('#msgPerfil').textContent='✔ Datos orbitales actualizados'}catch(e){$('#msgPerfil').textContent='✖ '+e.message}};

/* ---------- nueva captura ---------- */
const soltar=$('#soltar');
['dragover','dragenter'].forEach(ev=>soltar.addEventListener(ev,e=>{e.preventDefault();soltar.classList.add('sobre')}));
['dragleave','drop'].forEach(ev=>soltar.addEventListener(ev,e=>{e.preventDefault();soltar.classList.remove('sobre')}));
soltar.addEventListener('drop',e=>{if(e.dataTransfer.files[0])subirVarios(e.dataTransfer.files)});
$('#archivo').onchange=e=>{if(e.target.files[0])subirVarios(e.target.files)};
async function subirVarios(lista){const fs=[...lista];const zips=fs.filter(f=>/\.zip$/i.test(f.name));
  if(zips.length<2)return subir(fs[0]);
  for(const f of zips.slice(0,-1)){$('#soltarTxt').textContent=`Subiendo ${f.name}…`;try{await enviar(f)}catch(e){return falloCarga(f,e)}}
  return subir(zips[zips.length-1])}
async function enviar(f){if(f.size>4*1024**3)throw new Error('El archivo pesa más de 4 GB.');
  const r=await fetch('/api/subir?nombre='+encodeURIComponent(f.name),{method:'POST',body:f});const j=await r.json();if(!r.ok||j.error)throw new Error(j.error||'error');return j}
function falloCarga(f,e){archivoSubido=null;soltar.classList.remove('listo');$('#soltarTxt').textContent=`✖ No se pudo subir ${f.name}`;$('#infoHora').textContent=e.message}
async function subir(f){$('#soltarTxt').textContent=`Subiendo ${f.name} (${(f.size/1e6).toFixed(1)} MB)…`;
  let j;try{j=await enviar(f)}catch(e){return falloCarga(f,e)}
  archivoSubido=null;$('#infoHora').textContent='Revisando el archivo…';
  try{const i=await api('/api/inspeccionar?archivo='+encodeURIComponent(j.archivo));archivoSubido=i.archivo;
    soltar.classList.add('listo');$('#soltarTxt').textContent='✔ '+i.archivo.split('/').pop()+(i.iq?' + IQ':'')+' · listo para analizar';$('#n_inicio').value='';$('#n_zona').value='local';
    const tz=h=>'UTC'+(h<0?'−':'+')+Math.abs(h);
    $('#infoHora').textContent=!i.inicio_utc?'No encontré la hora en el archivo: escríbela abajo.':i.venia_en_utc?`🕒 La hora venía en UTC: ${i.inicio_utc} → hora local de tu estación: ${i.inicio_local} (${tz(i.utc_offset_h)}). La uso automáticamente; deja la hora en blanco.`:`🕒 Inicio local: ${i.inicio_local} (= ${i.inicio_utc} UTC) · ${i.fuente_hora}. Deja la hora en blanco para usarla.`;
    if(i.norad){$('#n_norad').value=i.norad;$('#n_nombre').value=i.satelite||'';if(i.freq_mhz)$('#n_freq').value=i.freq_mhz}
  }catch(e){$('#soltarTxt').textContent='✖ No se pudo usar el archivo';$('#infoHora').textContent=e.message}}
$$('.chip[data-n]').forEach(c=>c.onclick=()=>{$('#n_nombre').value=c.dataset.nom;$('#n_norad').value=c.dataset.n;$('#n_freq').value=c.dataset.f});
async function buscarSat(){const q=$('#busca').value;$('#resultadosSat').innerHTML='Buscando…';
  const r=await api('/api/satelites?q='+encodeURIComponent(q));$('#resultadosSat').innerHTML=r.map((s,i)=>`<button class="chip" data-i="${i}">${esc(s.nombre)} · ${s.norad}</button>`).join('')||'Sin resultados';
  $$('#resultadosSat .chip').forEach(c=>c.onclick=()=>{const s=r[+c.dataset.i];$('#n_nombre').value=s.nombre;$('#n_norad').value=s.norad;
    $('#txSel').innerHTML='<span>Transmisores:</span>'+s.tx.map(t=>`<button class="chip" data-f="${t.mhz}">${t.mhz} MHz ${esc(t.modo||'')} ${t.baud||''}</button>`).join('');
    $$('#txSel .chip').forEach(t=>t.onclick=()=>{$('#n_freq').value=t.dataset.f;$$('#txSel .chip').forEach(x=>x.classList.remove('sel'));t.classList.add('sel')});
    if(s.tx[0])$('#n_freq').value=s.tx[0].mhz})}
$('#btnBuscar').onclick=buscarSat;$('#busca').onkeydown=e=>{if(e.key==='Enter')buscarSat()};

async function seguir(tid,alFin){$('#panelJob').hidden=false;$('#lampJob').className='warn';
  const t=setInterval(async()=>{try{const j=await api('/api/trabajo/'+tid);$('#barra').style.width=Math.round(j.progreso*100)+'%';$('#jobMsg').textContent=j.mensaje||'';
    const c=$('#consola');c.textContent=j.log.join('\n');c.scrollTop=c.scrollHeight;
    if(j.estado!=='corriendo'){clearInterval(t);$('#lampJob').className=j.estado==='listo'?'on':'';$('#analizar').disabled=false;if(j.estado==='listo')alFin(j.resultado);else $('#msgNueva').textContent='✖ '+j.error}}catch(e){clearInterval(t)}},900)}
$('#analizar').onclick=async()=>{if(!archivoSubido){$('#msgNueva').textContent='Primero elige el audio';return}
  const norad=$('#n_norad').value,freq=$('#n_freq').value;if(!norad||!freq){$('#msgNueva').textContent='Indica satélite (NORAD) y frecuencia';return}
  $('#msgNueva').textContent='';$('#analizar').disabled=true;$('#consola').textContent='';
  try{const j=await api('/api/analizar',{archivo:archivoSubido,norad,freq,nombre:$('#n_nombre').value,inicio:$('#n_inicio').value,zona:$('#n_zona').value,cw_freq:$('#n_cw').value,digital:$('#n_dig').checked});seguir(j.trabajo,r=>mostrar(r))}
  catch(e){$('#msgNueva').textContent='✖ '+e.message;$('#analizar').disabled=false}};

/* ---------- diario / pases ---------- */
function insignia(v){const ok=/IMAGEN LRPT|SSTV RECIBIDA|TRAMA|TELEMETRÍA DECODIFICADA|IMAGEN SSDV|CW DECODIFICADA|TELEMETRÍA CW/.test(v),med=/CW|INDICIOS/.test(v);return `<span class="insignia ${ok?'ins-ok':med?'ins-med':'ins-no'}">${esc(v)}</span>`}
async function cargarDiario(){const r=await api('/api/capturas');$('#tablaDiario tbody').innerHTML=r.map(c=>`<tr class="clic" data-id="${esc(c.id)}"><td>${esc(c.inicio_local.replace('T',' ').slice(0,16))}</td><td>${esc(c.nombre)}</td><td>${c.elev_max}°</td><td>${insignia(c.veredicto)}</td></tr>`).join('')||'<tr><td colspan=4>Aún no hay capturas.</td></tr>';
  $$('#tablaDiario .clic').forEach(t=>t.onclick=async()=>mostrar(await api('/api/captura/'+t.dataset.id)))}
async function pases(){const n=$('#pNorads').value||(perfil.favoritos||[25544]).join(',');$('#tablaPases tbody').innerHTML='<tr><td colspan=5>Calculando…</td></tr>';
  const r=await api(`/api/pases?norads=${encodeURIComponent(n)}&horas=${$('#pHoras').value||24}`),off=perfil.utc_offset_h||0;
  const loc=iso=>{const d=new Date(new Date(iso+'Z').getTime()+off*3600e3);return d.toISOString().replace('T',' ').slice(5,16)};
  $('#avisosPases').innerHTML=[...new Set(r.filter(p=>p.aviso).map(p=>`${p.nombre}: ${p.aviso}`))].map(t=>`<div class="aviso">⚠ ${esc(t)}</div>`).join('');
  $('#tablaPases tbody').innerHTML=r.map(p=>`<tr><td>${esc(p.nombre)}</td><td>${loc(p.aos)} → ${loc(p.los).slice(6)}</td><td>${loc(p.tca).slice(6)}</td><td>${p.elev_max}°</td><td>${p.az_aos}° → ${p.az_los}°</td></tr>`).join('')||'<tr><td colspan=5>Sin pases en ese plazo.</td></tr>'}
$('#btnPases').onclick=pases;

/* ---------- KOSTKA ---------- */
function panelDebil(d){let h=`<div class="panel"><h2>KOSTKA · lectura de señal débil (sin CRC verificado)</h2><div>${d.candidatas} ráfaga(s) candidata(s) · ${d.rafagas.length} leída(s)</div>`;
  if(d.rafagas.length)h+='<div class="aviso">⚠ Lectura por confirmar: no es una trama con CRC correcto y no debe subirse a SatNOGS como paquete válido.</div>';
  for(const c of d.coherencia)h+=`<div class="aviso">${c.coincide?'✔':'✖'} Los contadores avanzan ${c.contador_s} s y en la grabación pasaron ${c.grabacion_s} s.</div>`;
  for(const r of d.rafagas){h+=`<div><b>${r.utc.slice(11,19)} UTC · elevación ${r.elev}°</b> · cabecera ${r.puntaje_cabecera} (indicativo falso ${r.puntaje_indicativo_falso})<br><code>${esc(r.texto)}</code></div><table class="tabla"><tbody>`;
    h+=r.campos.map(c=>`<tr><td>${esc(c.etiqueta)}</td><td><b>${esc(c.mostrado)} ${esc(c.unidad)}</b></td><td>${esc(c.confianza)} · ${c.votos}/${c.de}</td></tr>`).join('')+'</tbody></table>'}
  return h+'</div>'}
const KCAMPOS={uptime_min:['U','Tiempo total encendido','min'],reinicios:['R','Reinicios del radio',''],temp_mcu_c:['T','Temperatura del microcontrolador','°C'],temp_pa_c:['P','Temperatura del amplificador','°C']};
function panelKostka(k){let h='<div class="panel"><h2>KOSTKA · baliza CW</h2>';
  if(!k.cw.length)h+='<div>No se reconoció la baliza CW en este audio.</div>';
  for(const m of k.cw){h+=`<div>${m.utc.slice(11,19)} UTC · elevación ${m.elev}° · ${m.wpm} ppm · ejemplo de lectura: <code>${esc(m.texto_literal)}</code></div><table class="tabla"><tbody>`;
    for(const [c,v] of Object.entries(m.campos)){const d=m.detalle[c],[l,n,u]=KCAMPOS[c];h+=`<tr><td>${l} · ${n}</td><td><b>${v} ${u}</b></td><td>${d.lecturas}/${d.de} lecturas${d.literales?'':' · <b>dudoso</b>: solo al recuperar un punto débil'}${c==='uptime_min'&&m.u_inferida?' · letra U inferida':''}</td></tr>`}
    h+='</tbody></table>';if(m.audio)h+=`<div class="fila-aud">Audio CW filtrado<audio controls src="${U(m.audio)}"></audio></div>`}
  h+='<div class="aviso">La lectura usa el formato conocido de la baliza y decide por mayoría. Compruébala de oído.</div></div>';
  h+=`<div class="panel"><h2>KOSTKA · telemetría 9600 baudios</h2><div>Fuente: ${esc(k.fuente_9k6)}${k.iq_semiancho_hz?` (ancho conservado ±${(k.iq_semiancho_hz/1000).toFixed(1)} kHz)`:''} · ${k.n_balizas} baliza(s) · ${k.n_digi} por digipeater</div>`;
  h+=k.avisos.map(a=>`<div class="aviso">${esc(a)}</div>`).join('');
  for(const f of k.tramas){const t=f.telemetria;h+=`<div><b>${f.utc.slice(11,19)} UTC · ${esc(t?t.tipo:f.tipo)}</b> · ${esc(f.origen)} → ${esc(f.destino)} ${esc((f.via||[]).join(', '))}<br><code>${esc(f.info_texto)}</code></div>`;
    if(t&&t.campos.length)h+=`<table class="tabla"><tbody>${t.campos.map(c=>`<tr><td>${esc(c.etiqueta)}</td><td>${esc(c.valor)} ${esc(c.unidad)}</td></tr>`).join('')}</tbody></table>`;if(t&&t.aviso)h+=`<div class="aviso">${esc(t.aviso)}</div>`}
  h+='</div>';
  if(k.imagen&&k.imagen.imagenes.length){h+='<div class="panel"><h2>KOSTKA · imagen SSDV</h2>';
    for(const i of k.imagen.imagenes)h+=`<div>Imagen n.º ${i.id} · ${i.utc.slice(11,19)} UTC · <b>${i.paquetes}</b> paquete(s) con CRC32 (${i.con_rs} corregidos con Reed-Solomon) · ${i.bloques} de ${i.total} bloques</div><img src="${U(i.archivo)}" style="width:100%;max-width:960px;border-radius:6px"><div>${bajar(i.archivo)}</div>`+(i.sumada?`<div>Sumando ${i.sumada.pases} pases: ${i.sumada.paquetes} paquetes · ${i.sumada.bloques} de ${i.sumada.total} bloques</div><img src="${U(i.sumada.archivo)}" style="width:100%;max-width:960px;border-radius:6px"><div>${bajar(i.sumada.archivo)}</div>`:'');
    h+=`<div class="aviso">Paquetes detectados: ${k.imagen.detectados}. Lo gris no llegó: no se rellena ni se retoca.</div></div>`}
  if(k.debil)h+=panelDebil(k.debil);
  if(k.reporte)h+=`<div class="panel"><h2>Reporte para el equipo KOSTKA</h2><div class="aviso">${k.qsl_paquetes?'✔ Hay paquetes AX.25 verificados: el borrador permite pedir la QSL de paquetes.':(k.debil&&k.debil.rafagas.length)?'Hay lecturas de señal débil sin CRC verificado: el borrador lo dice y pide al equipo que las confirme.':'Todavía no hay paquetes AX.25 ni digipeater: el borrador es solo de CW y no pide esa QSL.'} La app no envía nada.</div><div class="acciones"><button class="boton" id="abrirKostka">Abrir carpeta del reporte</button></div></div>`;
  return h}

/* ---------- AO-73 y T.MicroSat ---------- */
const enlace=(u,t)=>/^https?:\/\//i.test(u||'')?`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t||u)}</a>`:esc(t||u);
const bajar=p=>`<a href="${U(p)}" download>${esc(p.split('/').pop())}</a>`;
function panelAvisos(r){return (r.avisos_datos||[]).length?`<div class="panel"><h2>Avisos de decodificación</h2>${r.avisos_datos.map(a=>`<div class="aviso">⚠ ${esc(a)}</div>`).join('')}</div>`:''}
function archivosDe(a){const l=Object.values(a||{});return l.length?`<div>Archivos: ${l.map(bajar).join(' · ')}</div>`:''}
function panelFuncube(f){let h=`<div class="panel"><h2>AO-73 · telemetría FUNcube</h2><div><b>${f.n_tramas}</b> trama(s) de 256 bytes aceptadas por Reed-Solomon${f.n_grsat==null?'':` · ${f.n_grsat} también con gr-satellites directo`}</div>`;
  for(const m of f.mensajes||[])h+=`<div>Mensaje (${esc(m.trama)}): <code>${esc(m.texto)}</code></div>`;
  if((f.campos||[]).length)h+=`<table class="tabla"><tbody>${f.campos.map(c=>`<tr><td>${esc(c.nombre)}</td><td><b>${esc(c.valor)} ${esc(c.unidad)}</b></td></tr>`).join('')}</tbody></table>`;
  const o=f.historia;if(o){h+=`<div>Historia de la órbita: ${o.registros} minutos seguidos${o.con_sombra&&o.coinciden!=null?` · la sombra coincide con la calculada en ${o.coinciden} de ${o.registros} minutos (alineando la hora, así que las horas son estimadas)`:''}</div>`;
    if(f.archivos.historia_png)h+=`<img src="${U(f.archivos.historia_png)}" style="width:100%;border-radius:6px">`}
  return h+archivosDe(f.archivos)+'</div>'}
function panelTms(t){let h=`<div class="panel"><h2>${esc(t.nombre||'T.MicroSat-1')} · tramas AX.25 ${t.baud||9600}</h2><div><b>${t.n_tramas}</b> trama(s) distintas con CRC correcto · ${t.n_normal} con decodificador normal · ${t.n_coherente} solo con el coherente</div>`;
  for(const g of t.gps||[])h+=`<div>Bloque GPS ${esc(g.utc.slice(11,19))} UTC: difiere <b>${g.diferencia_km} km</b> de la órbita calculada · rapidez ${g.rapidez_m_s} m/s</div>`;
  if(t.tramas.length){h+=`<table class="tabla"><thead><tr><th>Hora local</th><th>Origen → destino</th><th>Bytes</th><th>Método</th></tr></thead><tbody>${t.tramas.map(x=>`<tr><td>${esc(x.local)}</td><td>${esc(x.origen)} → ${esc(x.destino)}</td><td>${x.bytes}</td><td>${esc(x.metodo)}${x.debil?' · <b>pocas coincidencias</b>':''}</td></tr>`).join('')}</tbody></table>`;
    h+=`<div class="aviso">⚠ Los archivos CSV y KISS ${t.modelo==='optisat'?'llevan datos del satélite que aún no sabemos interpretar, y tu hora local':'llevan los bytes del GPS del satélite (dónde iba al recibirlo)'}. Compártelos solo con el operador, no en redes.</div>`}
  const m=t.telemetria;
  if(m&&m.registros&&m.registros.length){h+=`<h3>Telemetría separada (sin significado confirmado)</h3><div>${m.n_tramas} trama(s) en ${m.rafagas.length} ráfaga(s); ${m.n_completos} de ${m.registros.length} registros completos · ${m.ids.length} tipos de registro. Faltan ${m.rafagas.reduce((a,b)=>a+b.perdidas,0)} trama(s) por contador salteado.</div>
    <div style="overflow-x:auto"><table class="tabla"><thead><tr><th>Ráfaga</th><th>Registro</th><th>Bytes</th><th>Completo</th><th>Datos (hex)</th></tr></thead><tbody>${m.registros.map(r=>`<tr><td>${r.rafaga}</td><td>${esc(r.id_hex)}</td><td>${r.recibido}/${r.tamano}</td><td>${r.completo?'sí':'no'}</td><td style="overflow-wrap:anywhere;font:12px monospace">${esc(r.hex)}</td></tr>`).join('')}</tbody></table></div>
    <div class="aviso">Los dos primeros bytes de cada trama y el quinto son contadores de trama (suben de 1 en 1), no tensión ni corriente. El significado de cada registro no está publicado: pídelo al operador. El CSV de registros es privado.</div>`}
  return h+archivosDe(t.archivos)+'</div>'}

/* ---------- informe y correo al equipo del satelite ---------- */
function panelContacto(){return `<div class="panel"><h2>Informe PDF y correo al equipo del satélite</h2>
  <div id="contactos">Buscando contactos…</div>
  <div class="rejilla"><label class="ancho">Destinatario (revísalo antes de enviar)<input id="mPara" type="email" placeholder="correo del equipo"></label>
  <label>Idioma<select id="mIdioma"><option value="en">Inglés (recomendado)</option><option value="es">Español</option></select></label>
  <label class="chk"><input type="checkbox" id="mElev"> Incluir la elevación exacta (ayuda a ubicar tu estación; mejor no)</label>
  <label class="chk"><input type="checkbox" id="mDatos" checked> Adjuntar datos decodificados (CSV/KISS), si los hay</label></div>
  <div class="acciones"><button class="boton" id="mPdf">Crear informe PDF</button><button class="boton" id="mCorreo">Redactar correo</button></div>
  <div id="mMsg" class="msg"></div><div id="mBorrador"></div></div>`}
function usarCorreo(c){$('#mPara').value=c;$('#mPara').scrollIntoView({block:'center'})}
function filaCorreo(c,extra){return `<div class="fila"><span><b>${esc(c.correo)}</b><br><small>${extra}</small></span><button data-usar="${esc(c.correo)}">usar</button></div>`}
function ponUsar(){$$('[data-usar]').forEach(b=>b.onclick=()=>usarCorreo(b.dataset.usar))}
async function cargarContactos(r){const z=$('#contactos');if(!z)return;
  try{const c=await api(`/api/contactos?norad=${r.norad}&nombre=${encodeURIComponent(r.nombre)}`);if(actual!==r)return;
    let h=c.equipo?`<div><b>${esc(c.equipo)}</b></div>`:'';
    if(c.guardados.length)h+='<div>Guardados por ti:</div><div class="lista">'+c.guardados.map(x=>filaCorreo(x,esc(x.uso||x.fuente))).join('')+'</div>';
    if(c.correos.length)h+=`<div>Publicados (revisados el ${esc(c.revisado)}; pueden cambiar):</div><div class="lista">`+c.correos.map(x=>filaCorreo(x,`${esc(x.uso)} · ${enlace(x.fuente,'ver fuente')}`)).join('')+'</div>';
    if(c.canales.length)h+='<div>Otros canales:</div>'+c.canales.map(x=>`<div>• ${enlace(x.url,x.nombre)} — ${esc(x.nota)}</div>`).join('');
    if(c.consejo)h+=`<div class="aviso">${esc(c.consejo)}</div>`;
    h+=`<div class="chips">${c.enlaces.map(e=>`<span class="chip">${enlace(e.url,e.nombre)}</span>`).join('')}</div>
      <div class="acciones"><button class="boton sec peq" id="mBuscar">Buscar correos en la web del operador</button></div><div id="mHallados"></div>
      <div class="agregar"><input id="mNuevo" type="email" placeholder="Correo que tú encontraste"><input id="mNuevoFuente" placeholder="Dónde lo viste (opcional)"><button class="boton peq" id="mGuardar">Guardar contacto</button></div>`;
    z.innerHTML=h;ponUsar();
    const inicial=c.guardados[0]||c.correos.find(x=>x.auto!==false);if(inicial&&!$('#mPara').value)$('#mPara').value=inicial.correo;
    $('#mBuscar').onclick=async()=>{const o=$('#mHallados');o.textContent='Revisando la web del operador…';
      try{const j=await api('/api/contactos/buscar',{norad:r.norad});
        o.innerHTML=(j.resultados.length?'<div class="aviso">Direcciones escritas en esas páginas. Pueden ser de ventas, personales o antiguas: abre la página y comprueba que sirva para reportes antes de usarla.</div><div class="lista">'+j.resultados.map(x=>filaCorreo(x,`${esc(x.contexto)} · ${enlace(x.pagina,'ver página')}`)).join('')+'</div>':'<div>No encontré direcciones escritas en la web. Prueba los enlaces de búsqueda.</div>')
          +`<div><small>Páginas revisadas: ${j.paginas.length}${j.errores.length?' · fallos: '+esc(j.errores.slice(0,3).join(' | ')):''}</small></div>`;ponUsar()}
      catch(e){o.textContent='✖ '+e.message}};
    $('#mGuardar').onclick=async()=>{try{await api('/api/contactos/guardar',{norad:r.norad,correo:$('#mNuevo').value,fuente:$('#mNuevoFuente').value});$('#mPara').value=$('#mNuevo').value.trim();cargarContactos(r)}catch(e){$('#mMsg').textContent='✖ '+e.message}};
  }catch(e){z.textContent='✖ No pude cargar los contactos: '+e.message}}
const opciones=()=>({id:actual.id,idioma:$('#mIdioma').value,elevacion:$('#mElev').checked});
async function crearInforme(){const m=$('#mMsg');m.textContent='Creando el informe…';
  try{const j=await api('/api/informe',opciones()),f=j.pdf||j.html;
    m.innerHTML=`${j.pdf?'✔ Informe PDF listo':'⚠ No pude crear el PDF con Edge: abre el HTML y usa Imprimir → Guardar como PDF'}: <a href="${U(f)}" target="_blank">ver</a> · <button class="boton peq" id="mAbrirInf">Abrir carpeta</button>`;
    $('#mAbrirInf').onclick=()=>api('/api/abrir',{ruta:j.carpeta})}
  catch(e){m.textContent='✖ '+e.message}}
async function redactarCorreo(){const m=$('#mMsg'),o=$('#mBorrador');m.textContent='Redactando el correo y creando el PDF…';o.innerHTML='';
  try{const j=await api('/api/correo',{...opciones(),para:$('#mPara').value,adjuntar_datos:$('#mDatos').checked});m.textContent='✔ Borrador listo. La app NO envía nada: revísalo y envíalo tú.';
    let h='';
    if(j.sin_datos)h+='<div class="aviso">⚠ En esta captura no se decodificó nada. No conviene enviar el reporte como si hubiera recepción.</div>';
    if(!j.pdf_ok)h+='<div class="aviso">⚠ No se pudo crear el PDF; se adjunta el informe en HTML.</div>';
    if(!j.para)h+='<div class="aviso">Falta el destinatario. Si no hay correo publicado, copia el texto en el foro o formulario del equipo.</div>';
    h+=`<label>Asunto<input id="mAsunto" value="${esc(j.asunto)}"></label><label>Texto (puedes corregirlo antes de copiarlo o abrirlo)<textarea id="mCuerpo" rows="18"></textarea></label>
      <div>Adjuntos: ${esc(j.adjuntos.join(', '))}</div>
      ${j.revision_es?'<details><summary>Ver en español lo que dice (no se envía)</summary><pre id="mRevision" style="white-space:pre-wrap"></pre></details>':''}
      <div class="acciones"><button class="boton" id="mEml">Abrir borrador con adjuntos (.eml)</button><button class="boton sec" id="mMailto">Abrir en mi correo (sin adjuntos)</button><button class="boton sec" id="mCopiar">Copiar texto</button><button class="boton sec" id="mCarpeta">Abrir carpeta de adjuntos</button></div>
      <div><small>El .eml guarda el texto original: si lo corriges aquí, usa Copiar o corrígelo en tu programa de correo. Si usas Gmail en el navegador: copia el texto y adjunta los archivos de la carpeta.</small></div>`;
    o.innerHTML=h;$('#mCuerpo').value=j.cuerpo;if(j.revision_es)$('#mRevision').textContent=j.revision_es;
    $('#mEml').onclick=()=>api('/api/abrir',{ruta:j.carpeta+'/borrador.eml'});$('#mCarpeta').onclick=()=>api('/api/abrir',{ruta:j.carpeta});
    $('#mMailto').onclick=()=>{let t=$('#mCuerpo').value;if(t.length>1500)t=t.slice(0,1400)+'\n[... pega aquí el texto completo ...]';location.href=`mailto:${encodeURIComponent($('#mPara').value).replace(/%40/g,'@')}?subject=${encodeURIComponent($('#mAsunto').value)}&body=${encodeURIComponent(t)}`};
    $('#mCopiar').onclick=async()=>{try{await navigator.clipboard.writeText($('#mCuerpo').value);m.textContent='✔ Texto copiado'}catch(e){$('#mCuerpo').select();m.textContent='Selecciona y copia con Ctrl+C'}}}
  catch(e){m.textContent='✖ '+e.message}}

/* ---------- Geoscan ---------- */
function panelGeoscan(g){let h=`<div class="panel"><h2>${esc(g.nombre)} · paquetes ${esc(g.modo)}</h2><div>${g.n_tramas} trama(s) con CRC correcto${g.corregidas?' ('+g.corregidas+' tras corregir bits dudosos: menos seguro que un CRC directo)':''}${g.fuente?' · desde '+esc(g.fuente):''}${g.desfase_hz!=null?' · desfase estimado '+g.desfase_hz+' Hz':''}${g.dudosas?' · '+g.dudosas+' dudosa(s) apartada(s)':''}${g.controles!=null?' · controles de ruido: '+g.controles:''}</div>`;
  if(g.foto_en_curso)h+=`<div class="aviso"><b>Foto en camino.</b> ${esc(g.foto_en_curso.texto)}${g.archivos&&g.archivos.trozos_foto?` <a href="${U(g.archivos.trozos_foto)}" download>Trozos (CSV)</a>`:''}</div>`;
  if((g.fotos||[]).length)h+='<div class="galeria">'+g.fotos.map(f=>`<figure><a href="${U(g.archivos[f.archivo])}" target="_blank"><img src="${U(g.archivos[f.archivo])}"></a><figcaption>Foto recibida del satélite: ${f.trozos} de ${f.total} trozos${f.completa?' (completa)':' (incompleta)'}</figcaption></figure>`).join('')+'</div>';
  if((g.fotos_sumadas||[]).length)h+='<div class="galeria">'+g.fotos_sumadas.map(f=>`<figure><a href="${U(g.archivos[f.archivo])}" target="_blank"><img src="${U(g.archivos[f.archivo])}"></a><figcaption>Sumando ${f.pases} pases: ${f.trozos} de ${f.total} trozos${f.completa?' (completa)':' (incompleta)'}</figcaption></figure>`).join('')+'</div>';
  if(g.n_tramas){h+='<table class="tabla"><thead><tr><th>#</th><th>Bytes</th><th>Indicativos</th><th>Datos (hex)</th></tr></thead><tbody>'+g.tramas.map(t=>`<tr><td>${t.n}</td><td>${t.bytes}</td><td>${esc(t.indicativos)}</td><td style="overflow-wrap:anywhere;font:12px monospace">${esc(t.hex)}</td></tr>`).join('')+'</tbody></table>';
    h+=`<div class="fila-aud"><a href="${U(g.archivos.csv)}" download>CSV</a> · <a href="${U(g.archivos.kiss)}" download>KISS</a>${g.archivos.telemetria?` · <a href="${U(g.archivos.telemetria)}" download>Telemetría (CSV)</a>`:''}</div><div class="aviso">No sé qué contienen todos los datos: compártelos solo con el operador del satélite. El archivo KISS sirve para enviarlo a quien reconstruye la misión.</div>`;
    if((g.resumen||[]).length)h+='<h3>Resumen de la telemetría</h3><table class="tabla"><tbody>'+g.resumen.map(f=>`<tr><td>${esc(f[0])}</td><td>${esc(f[1])}</td></tr>`).join('')+'</tbody></table>';
    if(g.censo&&g.censo.series.length){h+='<h3>Transmisiones oídas</h3><table class="tabla"><thead><tr><th>Serie</th><th>Cada</th><th>Oídas</th><th>Con CRC</th></tr></thead><tbody>'+g.censo.series.map(s=>`<tr><td>${esc(s.nombre)}</td><td>${s.cada_s?s.cada_s+' s':'—'}</td><td>${s.oidas}</td><td>${s.leidas}</td></tr>`).join('')+'</tbody></table>';
      if(g.censo.horas_otro.length)h+=`<div class="aviso">El segundo paquete trae una hora a bordo (UTC): ${g.censo.horas_otro.map(esc).join(', ')}. El resto de su contenido no está documentado.</div>`}
    if((g.telemetria||[]).length)h+='<details><summary>Telemetría Geoscan (campos de geoscan.ksy, valores tal como llegan)</summary><div style="overflow-x:auto"><table><tr><th>trama</th><th>campo</th><th>valor</th></tr>'+g.telemetria.map(t=>t.campos.map(c=>`<tr><td>${t.n}</td><td>${esc(c[0])}</td><td>${esc(c[1])}</td></tr>`).join('')).join('')+'</table></div></details>'}
  return h+'</div>'}

function panelOotb(o){let h=`<div class="panel"><h2>${esc(o.nombre)} · paquetes ${esc(o.modo)}</h2><div>${o.n_tramas} paquete(s) con CRC correcto${o.corregidas?' ('+o.corregidas+' tras corregir un símbolo dudoso: menos seguro que un CRC directo)':''}${o.desfase_hz!=null?' · portadora a '+o.desfase_hz+' Hz de la nominal':''}</div>`;
  if(o.n_tramas){h+='<div style="overflow-x:auto"><table class="tabla"><thead><tr><th>segundo</th><th>bytes</th><th>símbolos corregidos</th><th>longitud + datos + CRC (hex)</th></tr></thead><tbody>'+o.tramas.map(t=>`<tr><td>${t.segundo}</td><td>${t.bytes}</td><td>${t.corregidos}</td><td style="overflow-wrap:anywhere;font:12px monospace">${esc(t.hex)}</td></tr>`).join('')+'</tbody></table></div>';
    h+=`<div class="fila-aud"><a href="${U(o.archivos.csv)}" download>CSV</a></div><div class="aviso">No se sabe qué contienen los datos: compártelos solo con el operador del satélite.</div>`}
  return h+'</div>'}

function panelUvsq(o){let h=`<div class="panel"><h2>${esc(o.nombre)} · paquetes ${esc(o.modo)}</h2><div>${o.n_tramas} paquete(s) con CRC correcto · ${o.n_rafagas} ráfaga(s) detectadas</div>`;
  if(o.n_tramas){h+='<div style="overflow-x:auto"><table class="tabla"><thead><tr><th>segundo</th><th>bytes</th><th>indicativos</th><th>reloj de a bordo (UTC)</th><th>datos (hex)</th></tr></thead><tbody>'+o.tramas.map(t=>`<tr><td>${t.segundo}</td><td>${t.bytes}</td><td>${esc(t.indicativos)}</td><td>${esc(t.reloj_utc)}</td><td style="overflow-wrap:anywhere;font:12px monospace">${esc(t.hex)}</td></tr>`).join('')+'</tbody></table></div>';
    h+=`<div class="fila-aud"><a href="${U(o.archivos.csv)}" download>CSV</a> <a href="${U(o.archivos.kiss)}" download>KISS</a></div><div class="aviso">Sus campos aún no se interpretan: comparte los datos solo con el operador del satélite.</div>`}
  return h+'</div>'}

function panelArica2(o){let h=`<div class="panel"><h2>${esc(o.nombre)} · baliza ${esc(o.modo)}</h2>`;
  if(o.indicativo)h+=`<div>Indicativo (segundo ${o.indicativo.segundo}): <b>${esc(o.indicativo.texto)}</b></div>`;
  h+=o.bloques.map(b=>`<h3>${esc(b.tipo)} · segundo ${b.segundo}</h3><div style="font:14px monospace">${esc(b.hex)}</div><table class="tabla"><tbody>`+b.campos.map(c=>`<tr><td>${esc(c[0])}</td><td>${esc(c[1])}</td></tr>`).join('')+'</tbody></table>').join('');
  if(o.parciales.length)h+='<div>Lecturas incompletas (no se interpretan): '+o.parciales.map(p=>`<code>${esc(p.lectura)}</code>`).join(' · ')+'</div>';
  if(o.n_tramas)h+=`<div class="fila-aud"><a href="${U(o.archivos.csv)}" download>CSV</a></div>`;
  return h+'<div class="aviso">El Morse no tiene suma de comprobación: un bloque se acepta si tiene la longitud exacta y dos demodulaciones coinciden.</div></div>'}

function panelMarina(o,p){const tabla=c=>'<table class="tabla"><tbody>'+c.map(x=>`<tr><td>${esc(x[0])}</td><td>${esc(x[1])}</td></tr>`).join('')+'</tbody></table>';
  let h=`<div class="panel"><h2>${esc(o.nombre)} · ${esc(o.modo)}</h2>`;
  (o.imagenes||[]).forEach(d=>{h+=`<h3>Imagen ${esc(d.id)} · ${d.tengo.length} de ${d.total} fragmentos</h3>`;
    if(d.archivo)h+=`<div class="galeria"><figure><a href="${U(d.archivo)}" target="_blank"><img src="${U(d.archivo)}" style="image-rendering:pixelated;width:100%;max-width:360px"></a><figcaption>${d.completa?'Imagen completa':d.filas?`Se leen ${d.filas} de ${d.alto} filas`:'Imagen parcial'}</figcaption></figure></div>`;
    if(!d.completa)h+=`<div class="aviso">Faltan los fragmentos ${d.faltan.join(', ')}. Se suman solos en los próximos pases; lo que no llegó no se rellena.</div>`;});
  if((o.imagenes||[]).some(d=>d.archivo))h+=`<div class="aviso">Instagram: video, portada, carrusel y texto. ${p?`Se creó solo al analizar: está en <code>datos/${esc(p)}</code>. `:''}No publica nada.</div><div class="acciones"><button class="boton" data-pub="marina" data-n="1">Generar paquete Instagram de la imagen</button></div>`;
  const msgs=o.paquetes.filter(q=>q.nombre==='Mensaje de texto');
  if(msgs.length){const pm=actual&&actual.paquete_marina_msg;h+=msgs.map(q=>`<h3>Mensaje del satélite · segundo ${q.segundo}</h3><div style="font-size:18px">«${esc(q.texto)}»</div>`).join('')+`<div class="aviso">Instagram: video con el mensaje, pitidos Morse y cascada, portada, carrusel y texto. ${pm?`Se creó solo al analizar: está en <code>datos/${esc(pm)}</code>. `:''}No publica nada.</div><div class="acciones"><button class="boton" data-pub="marina_msg" data-n="1">${pm?'Volver a generar':'Generar'} paquete Instagram del mensaje</button></div>`}
  h+=o.balizas.map(b=>`<h3>Baliza en Morse · segundo ${b.segundo}</h3><div style="font:14px monospace">${esc(b.texto)}</div>`+tabla(b.campos)).join('');
  h+=o.paquetes.map(q=>`<h3>${esc(q.nombre)} · segundo ${q.segundo}</h3><div style="font:12px monospace;overflow-wrap:anywhere">${esc(q.texto)}</div>`+(q.campos.length?tabla(q.campos):'')).join('');
  if(o.parciales.length)h+=`<div>Transmisiones en Morse incompletas (no se interpretan): ${o.parciales.map(p=>'segundo '+p.segundo).join(', ')}</div>`;
  if(o.n_tramas)h+=`<div class="fila-aud"><a href="${U(o.archivos.csv)}" download>CSV</a></div>`;
  return h+'<div class="aviso">Los paquetes pasan la comprobación CRC; el Morse no tiene suma de comprobación. El orden de los campos es el de satnogs-decoders y las unidades no están publicadas.</div></div>'}

function panelVozFm(r){const o=r.voz_fm;let h=`<div class="panel"><h2>Voces del repetidor FM</h2>`;
  if(!o.n_voces)return h+'<div>No se reconoció ninguna voz.</div></div>';
  h+=`<div>${o.n_voces} intervenciones de voz, ${o.segundos_voz} s, sin el ruido entre una y otra</div><div class="fila-aud">Solo las voces<audio controls src="${U(o.archivos.voz)}"></audio><a href="${U(o.archivos.voz)}" download>WAV</a></div>`;
  h+=`<details><summary>En qué segundo del pase habló cada una</summary><table class="tabla"><tbody>`+o.transmisiones.filter(t=>t.es_voz).map(t=>`<tr><td>${t.t0}–${t.t1} s</td><td>${esc(t.calidad)}</td></tr>`).join('')+'</tbody></table></details>';
  h+=`<div class="aviso">Instagram: video con las voces, portada, carrusel y texto. ${r.paquete_fm?`Se creó solo al analizar: está en <code>datos/${esc(r.paquete_fm)}</code>. `:''}Son voces e indicativos de otras personas: escúchalas antes de publicar. No publica nada.</div><div class="acciones"><button class="boton" data-pub="fm" data-n="1">${r.paquete_fm?'Volver a generar':'Generar'} paquete Instagram del repetidor</button></div>`;
  return h+'</div>'}

function pubVoz(v){const p=actual&&actual.paquete_voz;
  return `<div class="aviso">${v.mensaje==='quijote'?'<b>Mensaje reconocido: el comienzo de Don Quijote de la Mancha.</b> ':''}Instagram: video con la voz, portada, carrusel y texto. ${p?`Se creó solo al analizar: está en <code>datos/${esc(p)}</code>. `:''}Escucha la voz antes de publicar. No publica nada.</div><div class="acciones"><button class="boton" data-pub="voz" data-n="1">${p?'Volver a generar':'Generar'} paquete Instagram de la voz</button></div>`}

function panelHades(s){const tm=s.telemetria||[],a=s.archivos||{};
  let h=`<div class="panel"><h2>${esc(s.nombre)} · ${esc(s.modo)}</h2><div>${tm.length} paquete(s) de telemetría con CRC-16${s.voz?` · ${s.voz.n_paquetes} de voz`:''}</div>`;
  if(tm.length){h+=`<div style="overflow-x:auto"><table><tr><th>seg.</th><th>tipo</th><th>paquete</th><th>datos descifrados (hex)</th></tr>`+tm.map(t=>`<tr><td>${t.segundo}</td><td>${t.tipo}</td><td>${esc(t.nombre)}</td><td style="overflow-wrap:anywhere;font:12px monospace">${esc(t.hex)}</td></tr>`).join('')+`</table></div>`;h+=tm.filter(t=>t.campos&&t.campos.length).map(t=>`<h3>${esc(t.nombre)} · segundo ${t.segundo}</h3><div style="overflow-x:auto"><table>`+t.campos.map(c=>`<tr><td>${esc(c[0])}</td><td><b>${esc(c[1])}</b></td></tr>`).join('')+`</table></div>`).join('');
    h+=`<div class="aviso">${tm.some(t=>t.campos&&t.campos.length)?'Campos según el programa publicado por AMSAT EA.':'Los campos de este satélite todavía no se interpretan: se muestran el tipo y los bytes.'} El CSV es privado: compártelo solo con el operador del satélite.</div>`;
    if(a.csv)h+=`<div class="fila-aud"><a href="${U(a.csv)}" download>CSV</a></div>`}
  if(a.voz)h+=`<div class="fila-aud">Voz CODEC2<audio controls src="${U(a.voz)}"></audio></div><div class="aviso">La voz no tiene suma de comprobación: puede oírse deformada. Puede llevar indicativos de otras personas.</div>`;if(a.voz&&s.voz&&s.voz.n_paquetes>=8)h+=pubVoz(s.voz);
  return h+'</div>'}

function panelMensajes(r){const p=r.paquete_texto,propios=(r.mensajes||[]).some(m=>!m.terceros);
  return `<div class="panel"><h2>Mensaje de texto recibido</h2>`+r.mensajes.map(m=>`<div>${m.segundo==null?'':'Segundo '+esc(String(m.segundo))}${m.terceros?' · de otra estación, vía repetidor':''}${m.veces>1?' · llegó '+m.veces+' veces':''}</div><pre style="overflow-x:auto;font:600 16px/1.3 monospace">${esc(m.texto)}</pre>${m.traduccion?`<div>«${esc(m.traduccion)}»</div>`:''}`).join('')+`<div class="aviso">Instagram: video con el mensaje, portada, carrusel y texto. ${p?`Se creó solo al analizar: está en <code>datos/${esc(p)}</code>. `:''}${propios?'':'Son textos de otras personas: revísalos antes de publicar. '}No publica nada.</div><div class="acciones"><button class="boton" data-pub="texto" data-n="1">${p?'Volver a generar':'Generar'} paquete Instagram del mensaje</button></div></div>`}
function panelPatrones(p){const U=x=>'/datos/'+x;
  let h=`<div class="panel"><h2>Patrones en las tramas</h2><div>${p.n_tramas} trama(s) comprobadas de este pase.</div>`;
  h+=p.textos.length?p.textos.map(t=>`<div>${t.oculto?'<b>Texto escondido</b> ('+esc(t.como)+')':'Texto a la vista'}</div><pre style="overflow-x:auto;font:600 14px/1.3 monospace">${esc(t.texto)}</pre>`).join(''):'<div>Ningún texto supera lo que da el azar.</div>';
  h+=p.archivos.map(a=>`<div>${esc(a.clase)} · ${esc(a.donde)}${a.tamano?' · '+esc(a.tamano):''}</div>`+(a.archivo?`<div class="galeria"><figure><img src="${U(a.archivo)}"><figcaption>Hallada en las tramas</figcaption></figure></div>`:'')).join('');
  h+=p.grupos.map(g=>`<details><summary>Tramas de ${g.bytes} bytes (${g.tramas}): qué parece cada byte</summary><div style="overflow-x:auto"><table class="tabla"><thead><tr><th>byte</th><th>largo</th><th>qué parece</th><th>detalle</th></tr></thead><tbody>${g.campos.map(c=>`<tr><td>${c.desde}</td><td>${c.largo}</td><td>${esc(c.clase)}</td><td>${esc(c.detalle)}</td></tr>`).join('')}</tbody></table></div>${g.mapa?`<img src="${U(g.mapa)}" style="max-width:100%;image-rendering:pixelated">`:''}</details>`).join('');
  return h+`<div class="aviso">Lo que dice «parece» es una deducción estadística. <a href="${U(p.informe)}" target="_blank">Informe completo</a></div></div>`}
function panelUsp(u){let h=`<div class="panel"><h2>${esc(u.nombre)} · telemetría ${esc(u.modo)}</h2><div>${u.n_tramas} trama(s) con corrección de errores Viterbi y Reed-Solomon</div>`;
  if(u.n_tramas){const v=(m,k,f)=>m[k]===undefined?'—':esc(String(f?f(m[k]):m[k])),volt=x=>(x/1000).toFixed(2)+' V';
    h+='<div style="overflow-x:auto"><table class="tabla"><thead><tr><th>Hora local</th><th>Indicativos</th><th>Batería</th><th>Voltaje del transmisor</th><th>Amplificador</th><th>Potencia directa / reflejada</th><th>Radio encendida</th><th>Reloj del satélite atrasado</th></tr></thead><tbody>'+u.tramas.map(t=>{const m=t.telemetria;return `<tr><td>${esc(t.hora_local)}</td><td>${esc(t.indicativos)}</td><td>${v(m,'uab_mv',volt)}</td><td>${v(m,'uuhf_mv',volt)}</td><td>${v(m,'t_amp',x=>x+' °C')}</td><td>${v(m,'pf')} / ${v(m,'pb')} dBm</td><td>${v(m,'uptime_uhf',x=>Math.floor(x/3600)+' h '+Math.floor(x%3600/60)+' min')}</td><td>${t.atraso_reloj_s===''?'—':esc(String(t.atraso_reloj_s))+' s'}</td></tr>`}).join('')+'</tbody></table></div>';
    h+=`<div class="aviso">Nombres de los campos según la estructura general de la plataforma (sputnixusp.ksy, de satnogs-decoders); no hay un documento propio del satélite. El CSV trae todos los valores tal como llegan.</div>`;
    h+='<details><summary>Datos de cada trama (hex)</summary>'+u.tramas.map(t=>`<div style="overflow-wrap:anywhere;font:12px monospace;margin:6px 0">${esc(t.hora_local)} · ${esc(t.hex)}</div>`).join('')+'</details>';
    h+=`<div class="fila-aud"><a href="${U(u.archivos.csv)}" download>CSV</a> · <a href="${U(u.archivos.kiss)}" download>KISS</a></div><div class="aviso">El CSV y los datos en hex son privados: compártelos solo con el operador del satélite.</div>`}
  return h+'</div>'}

function panelCanvas(c){let h=`<div class="panel"><h2>CANVAS · ${esc(c.modo)}</h2><div>${c.n_tramas} paquete(s) con CRC · ${c.n_balizas} baliza(s) de estado · ${c.n_corregidas} con bits corregidos (doble comprobación)</div>`;
  if((c.estado||[]).length)h+=`<div style="overflow-x:auto"><table class="tabla"><tbody>`+c.estado.map(f=>`<tr><th>${esc(f[0])}</th><td>${esc(String(f[1]))}</td></tr>`).join('')+`</tbody></table></div>`;
  const a=c.archivos||{};
  if(a.csv)h+=`<div class="fila-aud"><a href="${U(a.csv)}" download>CSV con todos los campos</a> · <a href="${U(a.hex)}" download>Tramas en hex</a></div><div class="aviso">Temperaturas, corrientes y ruedas van en crudo en el CSV: sus unidades no están publicadas. Los datos en hex son privados: compártelos solo con el operador.</div>`;
  if(c.n_balizas)h+=`<div class="aviso">Instagram: carrusel, video y texto en este orden: presentación del satélite, datos, tarjeta del satélite y conclusión. Dice la dificultad del pase (altura, distancia y rumbo redondeados); no muestra horas ni datos en hex. No publica nada.</div><div class="acciones"><button class="boton" data-pub="canvas" data-n="1">Generar paquete Instagram de CANVAS</button></div>`;
  return h+'</div>'}

function panelSo127(s){const tm=s.telemetria||[],a=s.archivos||{},hay=s.n_paquetes||tm.length||s.voz;
  let h=`<div class="panel"><h2>${esc(s.nombre)} · ${esc(s.modo)}</h2><div>${tm.length} paquete(s) de telemetría con CRC · ${s.n_paquetes} de imagen con CRC32 (${s.n_mcus} de ${s.mcus_total} bloques)${s.voz?` · ${s.voz.n_paquetes} de voz`:''}</div>`;
  if(tm.length){h+=`<div style="overflow-x:auto"><table><tr><th>seg.</th><th>paquete</th><th>datos</th></tr>`+tm.map(t=>`<tr><td>${t.segundo}</td><td>${esc(t.nombre)}</td><td>${t.campos.map(c=>esc(c[0])+': '+esc(c[1])).join('<br>')}</td></tr>`).join('')+`</table></div>`;
    if(a.csv)h+=`<div class="fila-aud"><a href="${U(a.csv)}" download>CSV</a></div><div class="aviso">El CSV incluye los datos en hex: compártelo solo con el operador del satélite.</div>`}
  if(a.voz)h+=`<div class="fila-aud">Voz CODEC2<audio controls src="${U(a.voz)}"></audio></div><div class="aviso">La voz no tiene suma de comprobación: puede oírse deformada. Puede llevar indicativos de otras personas.</div>`;if(a.voz&&s.voz&&s.voz.n_paquetes>=8)h+=pubVoz(s.voz);
  if(s.n_paquetes)h+=`<div class="galeria"><figure><img src="${U(a.imagen)}"><figcaption>Imagen parcial (lo que falta queda gris)</figcaption></figure>${s.sumada?`<figure><img src="${U(a.imagen_sumada)}"><figcaption>Sumando ${s.sumada.pases} pases: ${s.sumada.paquetes} paquetes, ${s.sumada.bloques} de ${s.mcus_total} bloques</figcaption></figure>`:''}</div><div class="aviso">${s.n_con_rs||0} paquete(s) recuperados con Reed-Solomon. La calidad de cuantización se supuso máxima, así que brillo y color pueden variar.</div>`;
  if(hay)h+=`<div class="aviso">Instagram: carrusel, video y texto en este orden: presentación del satélite, datos, tarjeta del satélite y conclusión. Dice la dificultad del pase (altura, distancia y rumbo redondeados); no muestra horas ni datos en hex. Si hay voz, la incluye: escúchala antes de publicar. No publica nada.</div><div class="acciones"><button class="boton" data-pub="so127" data-n="1">Generar paquete Instagram de SO-127</button></div>`;
  return h+'</div>'}

function panelOrigami(s){const v=x=>x===null?'—':x;
  let h=`<div class="panel"><h2>${esc(s.nombre)} · ${esc(s.modo)}</h2><div>${s.n_tramas} trama(s) de telemetría${s.n_tramas?` · ${s.n_hora_ok} con hora que coincide`:''}</div>`;
  if(s.n_tramas){h+=`<div class="fila-aud">Baliza CW limpia<audio controls src="${U(s.archivos.audio_cw)}"></audio></div><div style="overflow-x:auto"><table><tr><th>seg.</th><th>batería V</th><th>temp. batería °C</th><th>transc. / banda C °C</th><th>giro X / Y / Z °/s</th></tr>`;
    h+=s.tramas.map(t=>{const m=t.campos;return `<tr><td>${t.segundo}</td><td>${v(m.bateria_v)}</td><td>${v(m.temp_bateria_c)}</td><td>${v(m.temp_transceptor_c)} / ${v(m.temp_banda_c_c)}</td><td>${v(m.giro_x)} / ${v(m.giro_y)} / ${v(m.giro_z)}</td></tr>`}).join('');
    h+=`</table></div><details><summary>Bytes leídos (?? = no fiable)</summary>`+s.tramas.map(t=>`<div style="overflow-wrap:anywhere;font:12px monospace;margin:6px 0">${esc(t.bytes)}</div>`).join('')+`</details><div class="fila-aud"><a href="${U(s.archivos.csv)}" download>CSV</a></div><div class="aviso">Sin suma de comprobación. El significado de los bytes es deducido, no oficial.</div><div class="aviso">Instagram: crea por separado la baliza CW (video), la telemetría (tarjeta) y un video con las dos, cada una con su texto. No publica nada.</div><div class="acciones"><button class="boton" data-pub="origami" data-n="1">Generar publicaciones CW + telemetría</button></div>`}
  return h+'</div>'}

function panelCamsat(s){let h=`<div class="panel"><h2>${esc(s.nombre)} · ${esc(s.modo)}</h2><div>${s.n_tramas} transmisión(es) de la baliza${s.n_tramas?` · ${s.n_grupos_repetidos} de 13 grupos repetidos`:''}</div>`;
  if(s.n_tramas){h+=`<div class="fila-aud">Baliza CW limpia<audio controls src="${U(s.archivos.audio_cw)}"></audio></div><div style="overflow-wrap:anywhere;font:14px monospace;margin:6px 0">${esc(s.consenso.map(c=>c.valor).join(' '))}</div>`;
    h+=`<details><summary>Texto leído en cada transmisión</summary>`+s.transmisiones.map(t=>`<div style="overflow-wrap:anywhere;font:12px monospace;margin:6px 0">${t.segundo} s · ${esc(t.texto)}</div>`).join('')+`</details><div class="fila-aud"><a href="${U(s.archivos.csv)}" download>CSV</a></div><div class="aviso">Sin suma de comprobación. No se conoce qué mide cada grupo.</div><div class="aviso">Instagram: carrusel, video y texto en este orden: presentación del satélite, datos, tarjeta del satélite y conclusión. No publica nada.</div><div class="acciones"><button class="boton" data-pub="camsat" data-n="1">Generar paquete Instagram de CAS-2T</button></div>`}
  return h+'</div>'}

function panelMeteor(m,p){const nom=p=>/color/.test(p)?'Color compuesto':'Canal APID '+(p.match(/apid(\d+)/)||[])[1];
  let h=`<div class="panel"><h2>Meteor · imagen LRPT</h2><div>${esc(m.modulacion||'modulación no detectada')} · ${m.tramas} trama(s) con Reed-Solomon correcto${Object.entries(m.cobertura||{}).map(([a,c])=>` · APID ${a}: ${c} %`).join('')}</div>`;
  if((m.imagenes||[]).length)h+='<div class="galeria">'+m.imagenes.map(p=>`<figure><a href="${U(p)}" target="_blank"><img src="${U(p)}"></a><figcaption>${nom(p)}</figcaption></figure>`).join('')+'</div><div class="aviso">Las zonas negras no llegaron: no se rellena ni se inventa nada. Los colores son una composición de canales, no una foto en color real.</div>';
  if((m.imagenes||[]).length)h+=`<div class="aviso">Instagram: video que recorre la imagen, portada, carrusel y texto. ${p?`Se creó solo al analizar: está en <code>datos/${esc(p)}</code>. `:''}No publica nada.</div><div class="acciones"><button class="boton" data-pub="meteor" data-n="1">Generar paquete Instagram de la imagen</button></div>`;
  return h+'</div>'}

/* ---------- resultado ---------- */
const U=p=>'/datos/'+p;
function mostrar(r){actual=r;$('#tabRes').hidden=false;ver('resultado');const ok=/IMAGEN LRPT|SSTV RECIBIDA|TRAMA|TELEMETRÍA DECODIFICADA|IMAGEN SSDV|CW DECODIFICADA|TELEMETRÍA CW|VOZ CODEC2/.test(r.veredicto);
  let h=`<div class="panel"><div class="veredicto ${ok?'ok':'no'}">${esc(r.veredicto)}</div>
  <div>${esc(r.nombre)} · NORAD ${r.norad} · ${esc(r.inicio_local.replace('T',' ').slice(0,19))} local · ${r.freq_mhz.toFixed(4)} MHz</div>
  <div class="nixie"><div class="disco"><b>${r.elev_max}°</b><small>elevación máx</small></div><div class="disco"><b>${Math.round(r.niveles.duracion_s)}s</b><small>duración</small></div>
  <div class="disco"><b>${r.sstv.length}</b><small>imágenes SSTV</small></div><div class="disco"><b>${r.cortes_memoria.length}</b><small>cambios de memoria</small></div></div>
  ${r.visible?'':'<div class="aviso">El satélite estaba BAJO EL HORIZONTE en esta grabación: no pudo recibirse. Revisa el satélite y la hora.</div>'}
  <div class="fila-aud">Audio original<audio controls src="${U(r.audio)}"></audio></div>
  ${r.archivos.mejorado_completo?`<div class="fila-aud">Audio mejorado (filtrado y normalizado)<audio controls src="${U(r.archivos.mejorado_completo)}"></audio></div>`:''}</div>`;
  h+=panelAvisos(r);
  if(r.meteor)h+=panelMeteor(r.meteor,r.paquete_meteor);
  if(r.funcube)h+=panelFuncube(r.funcube);
  if(r.tmicrosat)h+=panelTms(r.tmicrosat);
  if(r.geoscan)h+=panelGeoscan(r.geoscan);
  if(r.nightjar)h+=panelGeoscan(r.nightjar);
  if(r.cubebel)h+=panelGeoscan(r.cubebel);
  if(r.iqfsk)h+=panelGeoscan(r.iqfsk);
  if(((r.ssdv||{}).imagenes||[]).length)h+=`<div class="panel"><h2>Imágenes SSDV (comprobadas con CRC32)</h2>`+r.ssdv.imagenes.map(i=>`<figure><img src="/datos/${esc(i.archivo)}" style="max-width:100%;image-rendering:pixelated"><figcaption>${esc(i.indicativo)} · imagen ${i.id}: ${i.paquetes} paquetes, ${i.bloques} de ${i.total} bloques. Lo que no llegó queda gris.</figcaption></figure>`+(i.sumada?`<figure><img src="/datos/${esc(i.sumada.archivo)}" style="max-width:100%;image-rendering:pixelated"><figcaption>Sumando ${i.sumada.pases} pases: ${i.sumada.paquetes} paquetes, ${i.sumada.bloques} de ${i.sumada.total} bloques.</figcaption></figure>`:'')).join('')+`</div>`;
  if(r.grsat)h+=`<div class="panel"><h2>Tramas de datos (${r.grsat.n_tramas})</h2><div class="aviso">Leídas de la I/Q con el perfil del satélite en gr_satellites, comprobadas con CRC o Reed-Solomon. Los campos se muestran en crudo.</div>`+r.grsat.tramas.map(f=>`<div>${esc(f.modo)} · ${f.bytes} bytes<br><code style="word-break:break-all">${f.hex.slice(0,128)}…</code></div>`).join('')+`</div>`;
  if(r.cw_iq)h+=`<div class="panel"><h2>Baliza Morse (lectura tentativa)</h2><div class="aviso">Leída desde la I/Q, sin suma de comprobación.</div>`+r.cw_iq.lecturas.map(g=>`<div>Segundo ${g.segundo}: <code>${esc(g.texto)}</code></div>`).join('')+`</div>`;
  if(r.ootb)h+=panelOotb(r.ootb);
  if(r.uvsq)h+=panelUvsq(r.uvsq);
  if(r.arica2)h+=panelArica2(r.arica2);
  if(r.marina)h+=panelMarina(r.marina,r.paquete_marina);
  if(r.voz_fm)h+=panelVozFm(r);
  if(r.hades)h+=panelHades(r.hades);
  if((r.mensajes||[]).length)h+=panelMensajes(r);
  if(r.patrones)h+=panelPatrones(r.patrones);
  if(r.usp)h+=panelUsp(r.usp);
  if(r.canvas)h+=panelCanvas(r.canvas);
  if(r.so127)h+=panelSo127(r.so127);
  if(r.origami)h+=panelOrigami(r.origami);
  if(r.camsat)h+=panelCamsat(r.camsat);
  if(r.kostka)h+=panelKostka(r.kostka);
  h+=`<div class="panel"><h2>Video del recorrido del satélite</h2><div class="aviso">Un solo video con la hora, la altitud, la longitud y la latitud del satélite, la cascada y el audio. Si el SDR se desconectó, analiza cada grabación y la app las une y marca el hueco. No muestra elevación ni tu ubicación. Tarda uno o dos minutos.</div><div class="acciones"><button class="boton" data-pub="recorrido" data-n="1">Generar video del recorrido</button></div></div>`;
  h+=panelContacto();
  r.sstv.forEach(s=>{h+=`<div class="panel"><h2>Imagen SSTV #${s.n} · ${esc(s.clase)} · ${s.lineas_ok}/240 líneas</h2>
  <div>${s.utc_ini.slice(11,19)}–${s.utc_fin.slice(11,19)} UTC · elevación ${s.elev_ini}°→${s.elev_fin}° · ${s.dist_fin_km}–${s.dist_ini_km} km</div>
  ${s.metodo==='iq'?'<div class="aviso"><b>Señal muy débil.</b> Reconstruida desde la grabación I/Q: fíate de las formas grandes, no de los detalles.</div>':''}
  <div class="galeria"><figure><img src="${U(s.archivos.publicar)}"><figcaption>Mejorada (para publicar)</figcaption></figure><figure><img src="${U(s.archivos.original_640)}"><figcaption>Original sin retoques${r.norad==25544?' (la que se sube a ARISS)':''}</figcaption></figure></div>
  <div class="fila-aud">Tramo SSTV filtrado<audio controls src="${U(s.audio_mejorado)}"></audio></div>
  <div class="acciones"><button class="boton" data-pub="sstv" data-n="${s.n}">Generar paquete Instagram${r.norad==25544?' + ARISS':''}</button></div></div>`});
  (r.melodias||[]).forEach(m=>{h+=`<div class="panel"><h2>Melodía de baliza #${m.n} · ${m.n_notas} notas · elevación ${m.elev}°${(m.sensibilidad||"").startsWith("alta")?" · señal débil":""}</h2>
  <div class="aviso">Secuencia de notas detectada entre ${m.t0.toFixed(0)} y ${m.t1.toFixed(0)} s${m.origen==='iq'?' en el audio demodulado del IQ':''}. El audio está filtrado y sin ruido de fondo (no se sintetizó nada).</div>
  <div class="galeria"><figure><img src="${U(m.archivos.espectrograma)}"><figcaption>Espectrograma: filtrada vs. limpia</figcaption></figure></div>
  <div class="fila-aud">Melodía limpia<audio controls src="${U(m.archivos.limpia_mp3)}"></audio></div><div class="fila-aud">Solo filtrada<audio controls src="${U(m.archivos.filtrada_wav)}"></audio></div>
  <div class="acciones"><button class="boton" data-pub="melodia" data-n="${m.n}">Generar paquete Instagram (video + texto)</button></div></div>`});
  if((r.usp&&r.usp.n_tramas)||(r.funcube&&r.funcube.n_tramas)||(r.tmicrosat&&r.tmicrosat.n_tramas)||(r.geoscan&&r.geoscan.n_tramas)||(r.nightjar&&r.nightjar.n_tramas)||(r.cubebel&&r.cubebel.n_tramas)||(r.iqfsk&&r.iqfsk.n_tramas)||(r.ootb&&r.ootb.n_tramas)||(r.uvsq&&r.uvsq.n_tramas)||(r.arica2&&r.arica2.n_tramas)||(r.marina&&r.marina.n_tramas)||(r.hades&&r.hades.n_tm)||(r.kostka&&((r.kostka.tramas||[]).length||(((r.kostka.debil||{}).rafagas)||[]).length)))
    h+=`<div class="panel"><h2>Publicación de los datos</h2><div class="aviso">Crea la tarjeta, el video y el texto para Instagram con los datos de este pase. Dice la dificultad del pase (altura, distancia y rumbo redondeados); no muestra datos en hex. Si las lecturas no tienen CRC verificado, la publicación lo dice. No publica nada: solo deja los archivos en tu computador.</div><div class="acciones"><button class="boton" data-pub="datos" data-n="1">Generar paquete Instagram de los datos</button></div></div>`;
  {const nd=(r.sstv||[]).length+(r.melodias||[]).length+(r.cw_deriva||[]).length+((r.cw&&r.cw.analisis)?1:0);
   if(r.archivos&&r.archivos.ficha){h+=`<div class="panel"><h2>Ficha del satélite</h2><img src="${U(r.archivos.ficha)}" style="max-width:360px;width:100%;border-radius:8px"></div>`;}
   if(nd>=2){h+=`<div class="panel"><h2>Varios datos en este audio</h2><div class="aviso">Se hallaron ${nd} elementos (SSTV, melodías o CW). Puedes publicarlos en <b>un solo video</b> para Instagram, con la imagen informativa del satélite (con su foto) y el texto.</div><div class="acciones"><button class="boton" data-pub="pase" data-n="1">Generar video único + ficha del satélite</button></div></div>`;}
   else if(nd===1){h+=`<div class="panel"><div class="acciones"><button class="boton peq" data-pub="pase" data-n="1">Generar video + ficha del satélite (todo el pase)</button></div></div>`;}}
  for(const g of (r.cw_deriva||[])){h+=`<div class="panel"><h2>Baliza CW con deriva #${g.n}</h2><div class="aviso">${g.t0.toFixed(0)}–${g.t1.toFixed(0)} s · elevación ${g.elev}° · el tono se desplaza de ${g.f_ini} a ${g.f_fin} Hz (la sintonía no seguía el Doppler) · ~${g.wpm} ppm · lectura automática: <b>${esc(g.texto||'—')}</b>. Es tentativa: verifícala de oído con el audio a tono fijo.</div><div class="fila-aud">Audio a tono fijo<audio controls src="${U(g.archivos.tono_fijo_mp3)}"></audio></div><div class="acciones"><button class="boton" data-pub="cw_deriva" data-n="${g.n}">Generar paquete Instagram (video + texto)</button></div></div>`;}
  const cwA=r.cw.analisis;h+=`<div class="panel"><h2>Baliza CW (morse)</h2>`;
  if(cwA)h+=`<div class="aviso">Tono ${cwA.freq.toFixed(0)} Hz · ${cwA.marcas} marcas · ~${cwA.wpm} ppm · lectura: <b>${cwA.confianza>=0.5?esc(cwA.texto||'—'):'no concluyente'}</b> (confianza ${cwA.confianza}). ${cwA.confianza>=0.5?'Es una lectura automática: verifícala de oído.':'La señal es demasiado débil o fragmentada para leer letras; usa el audio limpio y tu oído.'}</div>
   <div class="fila-aud">Audio CW limpio<audio controls src="${U(r.archivos.cw_limpio)}"></audio></div><div class="acciones"><button class="boton" data-pub="cw">Generar paquete Instagram + correo al operador</button></div>`;
  else if(r.cw.candidatos.length)h+=`<div>Tonos intermitentes detectados (pueden ser del equipo, revísalos en el espectrograma):</div><div class="chips">${r.cw.candidatos.map(c=>`<button class="chip" data-cw="${c.freq}">${c.freq.toFixed(0)} Hz · ${c.marcas} marcas</button>`).join('')}</div>`;
  else h+='<div>No se detectaron tonos intermitentes.</div>';
  h+=`<div class="agregar"><input id="cwManual" type="number" placeholder="Frecuencia del tono en Hz (la ves en el espectrograma)"><button class="boton peq" id="btnCw">Analizar CW</button></div></div>`;
  h+=`<div class="panel"><h2>Espectrograma y órbita</h2><img src="${U(r.archivos.espectrograma)}" style="width:100%;border-radius:6px"></div>`;
  if(r.fm){const vs=(r.fm.ventana_sintonia||[]).map(v=>`<div>El satélite estuvo dentro de ±5 kHz de tu sintonía solo entre <b>${v[0].toFixed(0)} y ${v[1].toFixed(0)} s</b> (elevación hasta ${v[2]}°). Fuera de ese tramo el filtro del radio no lo captaba si no resintonizabas a mano.</div>`).join('')||'<div>El satélite no llegó a estar dentro de ±5 kHz de tu sintonía (si seguiste el Doppler a mano, ignora esto).</div>';
    const ep=(r.fm.episodios||[]).map(e=>`<div>Portadora FM presente ${e.t0.toFixed(0)}–${e.t1.toFixed(0)} s (ruido −${e.caida_db} dB)${e.tono_hz?` · tono fijo ${e.tono_hz} Hz`:''}${e.armonicos?` con ${e.armonicos} armónico(s)`:''}. Es una señal en el audio, no necesariamente del satélite.</div>`).join('');
    h+=`<div class="panel"><h2>Tu sintonía frente al Doppler</h2>${vs}${ep}</div>`;}
  h+=`<div class="panel"><h2>Otros satélites cerca de la sintonía</h2>${r.vecinos.map(v=>`<div>${esc(v.nombre)} (${v.norad}) ${v.mhz} MHz ${esc(v.modo||'')} · máx ${v.elev_max}° · desfase ${v.desfase_khz} kHz</div>`).join('')||'Ninguno'}</div>`;
  h+=`<div class="panel"><h2>Notas</h2><textarea id="notas" rows="8" disabled placeholder="Cargando tus notas…"></textarea><div class="acciones"><button class="boton sec peq" id="gNotas" disabled>Guardar notas</button><label style="flex:1">Correo del operador del satélite (para el reporte)<input id="correoOp" placeholder="opcional"></label></div><div id="msgPub" class="msg"></div></div>`;
  $('#resultado').innerHTML=h;
  $('#mPdf').onclick=crearInforme;$('#mCorreo').onclick=redactarCorreo;cargarContactos(r);
  $$('[data-pub]').forEach(b=>b.onclick=()=>publicar(b.dataset.pub,+b.dataset.n||1));
  const bk=$('#abrirKostka');if(bk)bk.onclick=()=>api('/api/abrir',{ruta:r.kostka.reporte});
  $$('[data-cw]').forEach(b=>b.onclick=()=>reCw(b.dataset.cw));$('#btnCw').onclick=()=>reCw($('#cwManual').value);
  cargarNotas(r)}
async function cargarNotas(r){const t=$('#notas'),b=$('#gNotas'),m=$('#msgPub');
  try{const j=await api('/api/notas?id='+encodeURIComponent(r.id));if(actual!==r)return;t.value=j.texto;t.disabled=b.disabled=false;t.placeholder='Qué radio, memorias, qué oíste…'}
  catch(e){t.placeholder='No pude cargar las notas. Para no borrarlas, guardar está desactivado.';m.textContent='✖ '+e.message;return}
  b.onclick=async()=>{try{const j=await api('/api/notas',{id:r.id,texto:t.value});m.textContent=j.copia?'✔ Notas guardadas (la versión anterior quedó en notas_historial.md)':'✔ Notas guardadas'}catch(e){m.textContent='✖ '+e.message}}}
async function publicar(tipo,n){$('#msgPub').textContent='Generando paquete (tarjeta, video, textos)…';
  try{const j=await api('/api/publicar',{id:actual.id,tipo,n,correo_op:$('#correoOp').value});
    $('#msgPub').innerHTML=`✔ Paquete listo en <code>datos/${esc(j.carpeta)}</code> <button class="boton peq" id="abrirP">Abrir carpeta</button>`;$('#abrirP').onclick=()=>api('/api/abrir',{ruta:j.carpeta})}
  catch(e){$('#msgPub').textContent='✖ '+e.message}}
async function reCw(f){if(!f)return;$('#msgPub').textContent='Analizando CW…';try{const j=await api('/api/reanalizar_cw',{id:actual.id,cw_freq:f});
  const t=setInterval(async()=>{const s=await api('/api/trabajo/'+j.trabajo);if(s.estado==='listo'){clearInterval(t);mostrar(s.resultado)}else if(s.estado==='error'){clearInterval(t);$('#msgPub').textContent='✖ '+s.error}},1200)}catch(e){$('#msgPub').textContent='✖ '+e.message}}
cargarPerfil().catch(e=>$('main').insertAdjacentHTML('afterbegin',`<div class="panel"><div class="aviso">⚠ ${esc(e.message)}</div></div>`));
