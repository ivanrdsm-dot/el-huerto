// ═══════════════════════════════════════════════════════════════
// PRUEBA AUTOMÁTICA: UN DÍA DE LA CAJERA (v16.09 · 28-nov)
// Abre la app de pruebas (http://localhost:5055, emulador) en Chrome sin
// ventana, entra como Claudia y hace su día desde las pantallas:
// apertura → venta → orden a preparación → merma → conteo → salida de
// efectivo → recordatorio de cierre → cierre. Al final revisa en el
// emulador que todo quedó guardado y que el precio del insumo que el
// dueño cambió NO se pisó al vender (fsSetCampos).
// Falla (código 1) si un paso no se cumple o si hubo un error de
// permisos. Nunca habla con El Huerto real.
//
// Uso: node pruebas/dia_cajera.mjs   (o ./pruebas/probar_todo.sh)
// ═══════════════════════════════════════════════════════════════
import { spawn } from 'node:child_process';
import { readFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = dirname(fileURLToPath(import.meta.url));
const CUENTAS = JSON.parse(readFileSync(join(AQUI, 'cuentas.local.json'), 'utf8'));
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PUERTO = 9333, APP = 'http://localhost:5055';
const FS = 'http://127.0.0.1:8080/v1/projects/el-huerto-95801/databases/(default)/documents';
const pausa = ms => new Promise(r => setTimeout(r, ms));
const d = new Date(), HOY = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

// ── Emulador (como dueño, sin reglas) ──
async function fsq(col, campo = 'fecha', valor = HOY) {
  const body = { structuredQuery: { from: [{ collectionId: col }], where: { fieldFilter: { field: { fieldPath: campo }, op: 'EQUAL', value: { stringValue: valor } } } } };
  const r = await fetch(FS + ':runQuery', { method: 'POST', headers: { Authorization: 'Bearer owner', 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  return (await r.json()).filter(x => x.document).map(x => x.document);
}
const val = (doc, k) => { const v = doc.fields?.[k]; return v ? Object.values(v)[0] : undefined; };
async function insumoPorNombre(nombre) {
  const docs = await fsq('inventario', 'nombre', nombre);
  return docs[0];
}
async function fijarPrecio(docName, precio) {
  await fetch(`http://127.0.0.1:8080/v1/${docName}?updateMask.fieldPaths=precio`, { method: 'PATCH', headers: { Authorization: 'Bearer owner', 'Content-Type': 'application/json' }, body: JSON.stringify({ fields: { precio: { doubleValue: precio } } }) });
}

// ── Chrome por el protocolo de depuración ──
const perfil = mkdtempSync(join(tmpdir(), 'huerto-e2e-'));
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${perfil}`, '--window-size=900,900', '--no-first-run', 'about:blank'], { stdio: 'ignore' });
let ws, idMsg = 0; const pend = new Map(), errores = [];
async function conectar() {
  for (let i = 0; i < 50; i++) { try { await fetch(`http://127.0.0.1:${PUERTO}/json/version`); break; } catch { await pausa(200); } }
  const t = await (await fetch(`http://127.0.0.1:${PUERTO}/json/new?about:blank`, { method: 'PUT' })).json();
  ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise(r => ws.addEventListener('open', r, { once: true }));
  ws.addEventListener('message', m => {
    const x = JSON.parse(m.data);
    if (x.id && pend.has(x.id)) { pend.get(x.id)(x); pend.delete(x.id); return; }
    if (x.method === 'Runtime.consoleAPICalled') {
      const txt = x.params.args.map(a => a.value ?? a.description ?? '').join(' ');
      if (/permission|insufficient|denied|FirebaseError/i.test(txt)) errores.push(`${x.params.type}: ${txt.slice(0, 200)}`);
    }
    if (x.method === 'Runtime.exceptionThrown') errores.push('excepción: ' + (x.params.exceptionDetails?.exception?.description || x.params.exceptionDetails?.text || '').slice(0, 200));
  });
  await cdp('Runtime.enable'); await cdp('Page.enable');
}
function cdp(method, params = {}) { const id = ++idMsg; ws.send(JSON.stringify({ id, method, params })); return new Promise(r => pend.set(id, r)); }
async function js(expr) {
  const r = await cdp('Runtime.evaluate', { expression: `(async()=>{${expr}})()`, awaitPromise: true, returnByValue: true });
  if (r.result?.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text);
  return r.result?.result?.value;
}
async function esperar(cond, ms = 15000) {
  const fin = Date.now() + ms;
  while (Date.now() < fin) { if (await js(`return !!(${cond});`).catch(() => false)) return true; await pausa(250); }
  return false;
}

// ── Pasos ──
const resultados = [];
async function paso(nombre, fn) {
  try { const ok = await fn(); resultados.push([ok !== false, nombre]); }
  catch (e) { resultados.push([false, `${nombre}: ${e.message.split('\n')[0]}`]); }
}
const AYUDA = `
  const pausa=ms=>new Promise(r=>setTimeout(r,ms));
  const vis=el=>el&&el.offsetParent!==null;
  const btn=(txt,raiz=document)=>[...raiz.querySelectorAll('button')].find(b=>vis(b)&&b.textContent.trim().includes(txt));
  const modal=txt=>[...document.querySelectorAll('.modal-bg')].find(m=>m.style.display!=='none'&&getComputedStyle(m).display!=='none'&&m.innerText.includes(txt));
  const poner=(el,v,ev='input')=>{el.value=v;el.dispatchEvent(new Event(ev,{bubbles:true}));};`;

async function main() {
  await conectar();
  await cdp('Page.navigate', { url: APP });
  await paso('La app abre en modo prueba', async () => esperar(`document.getElementById('modo-prueba')&&document.getElementById('lock-emp-btns')?.children.length`, 25000));
  await paso('Claudia entra con su contraseña', async () => {
    await js(`openEmpPIN(2002); document.getElementById('pin-input').value=${JSON.stringify(CUENTAS['2002'].clave)}; checkPIN();`);
    return esperar(`document.getElementById('sess-name')?.textContent==='Claudia'`, 20000);
  });
  await js(`window.confirm=()=>true; window.alert=()=>{}; window.prompt=()=>'prueba'; window.__pruebaDiaHabil=true; window.__pruebaMinutos=19*60;`);
  await pausa(3000);
  // Antes de entrar la sesión es anónima y que le nieguen todo es lo correcto:
  // solo cuentan los errores de aquí en adelante, ya con la sesión de Claudia.
  errores.length = 0;
  await paso('Registra la apertura de caja ($1,000)', async () => {
    const r = await js(`${AYUDA}
      if(!modal('Apertura de Caja')){ try{ abrirApertura&&abrirApertura(); }catch(e){} await pausa(600); }
      const m=modal('Apertura de Caja'); if(!m) return 'sin modal';
      const ins=[...m.querySelectorAll('input')].filter(vis); poner(ins[1],'2');
      btn('Registrar apertura',m).click(); await pausa(1500); return 'ok';`);
    return r === 'ok';
  });
  // El dueño acaba de cambiar el precio del jamón (prueba de fsSetCampos)
  const jamon = await insumoPorNombre('Jamón serrano');
  const precioNuevo = 0.5432, qtyAntes = Number(val(jamon, 'qty'));
  await fijarPrecio(jamon.name, precioNuevo);
  await paso('Cobra un Panini Jamón Serrano en efectivo', async () => {
    const r = await js(`${AYUDA}
      go('pos'); await pausa(1200);
      const tile=[...document.querySelectorAll('.pitem')].find(p=>vis(p)&&p.innerText.includes('Panini Jamón Serrano')); if(!tile) return 'sin producto';
      tile.click(); await pausa(700);
      for(let i=0;i<3;i++){ const s=btn('Siguiente'); if(s){ s.click(); await pausa(500); } }
      const chip=btn('Chipotle'); if(chip){ chip.click(); await pausa(200); }
      const ag=btn('Agregar'); if(ag){ ag.click(); await pausa(700); }
      abrirCobro(); await pausa(800);
      const quien=[...document.querySelectorAll('button')].find(b=>vis(b)&&/Claudia/.test(b.innerText)&&b.closest('.modal-bg')); if(quien){ quien.click(); await pausa(800); }
      const m=modal('Cobro en Efectivo'); if(!m) return 'sin cobro';
      const nom=[...m.querySelectorAll('input')].find(i=>vis(i)&&/quién/i.test(i.placeholder||'')); if(nom) poner(nom,'Prueba automática');
      btn('$100',m).click(); await pausa(400);
      btn('Confirmar Cobro',m).click(); await pausa(3500); return 'ok';`);
    return r === 'ok';
  });
  await paso('Mueve la orden a preparación', async () => {
    const r = await js(`${AYUDA}
      go('ordenes'); await pausa(1200);
      const b=[...document.querySelectorAll('#ord-grid button')].find(b=>/'preparando'\\)/.test(b.getAttribute('onclick')||'')); if(!b) return 'sin orden';
      b.click(); await pausa(1500); return 'ok';`);
    return r === 'ok';
  });
  await paso('Ventas: la orden sale en el carrusel, se termina y se vuelve a abrir', async () => {
    const r = await js(`${AYUDA}
      go('pos'); await pausa(1000);
      const card=document.querySelector('.poc:not(.poc-fin)'); if(!card) return 'sin tarjeta';
      const id=Number(card.dataset.oid);
      btn('Terminada',card).click(); await pausa(1800);
      const gris=!!document.querySelector('.poc.poc-fin[data-oid="'+id+'"]');
      btn('Abrir de nuevo',document.querySelector('.poc.poc-fin[data-oid="'+id+'"]')).click(); await pausa(1800);
      const otraVez=!!document.querySelector('.poc:not(.poc-fin)[data-oid="'+id+'"]');
      return gris&&otraVez?'ok':'gris='+gris+' abierta='+otraVez;`);
    return r === 'ok';
  });
  // Lo que se guardó se revisa en el emulador, no en el aviso de la pantalla
  // (otro aviso puede llegar en el mismo segundo).
  const cuenta = async col => (await fsq(col)).length;
  await paso('Registra merma de fresa (caducada)', async () => {
    const antes = await cuenta('kpiCaptura');
    await js(`${AYUDA}
      abrirMermaModal(); await pausa(500);
      const sel=document.getElementById('merma-insumo'); sel.value=[...sel.options].find(o=>/^Fresa/i.test(o.text))?.value; sel.onchange&&sel.onchange();
      document.getElementById('merma-qty').value='50'; document.getElementById('merma-motivo').value='caducado';
      await guardarMerma(); await pausa(1500);`);
    return (await cuenta('kpiCaptura')) === antes + 1;
  });
  await paso('Captura un conteo (de algo que no sea el jamón)', async () => {
    const antes = await cuenta('invDiario');
    const jamonId = Number(String(jamon.name).split('/').pop());
    const r = await js(`${AYUDA}
      go('inventario'); await pausa(1500);
      const inp=[...document.querySelectorAll('#inv-content input')].find(i=>{ const m=(i.getAttribute('onchange')||'').match(/invGuardarCantidad\\((\\d+)/);
        return vis(i)&&m&&Number(m[1])!==${jamonId}; });
      if(!inp) return 'sin campo'; poner(inp,'7','change'); await pausa(2500); return 'ok';`);
    return r === 'ok' && (await cuenta('invDiario')) === antes + 1;
  });
  await paso('Registra una salida de efectivo ($100)', async () => {
    const antes = await cuenta('retiros');
    await js(`${AYUDA}
      go('cierre'); await pausa(1200);
      const mv=[...document.querySelectorAll('#page-cierre input')].filter(e=>vis(e)&&(e.getAttribute('oninput')||'').includes('movSuma'));
      poner(mv[3],'1');
      poner(document.getElementById('mov-sal-motivo'),'Hielo (prueba)');
      btn('Registrar salida').click(); await pausa(2500);`);
    return (await cuenta('retiros')) === antes + 1;
  });
  await paso('Sale el recordatorio de cierre', async () => { await js(`go('pos');`); await pausa(800); return esperar(`document.getElementById('recordar-cierre')`, 5000); });
  await paso('Al cerrar sesión sin cierre, pregunta', async () => {
    const r = await js(`${AYUDA}
      window.lockApp(); await pausa(800);
      const regresar=document.querySelector('.modal-bg [data-r="cancelar"]'); if(!regresar) return 'sin pregunta';
      regresar.click(); await pausa(400); return document.getElementById('sess-name')?.textContent;`);
    return r === 'Claudia';
  });
  await paso('Guarda el cierre ($989, cuadrado)', async () => {
    const r = await js(`${AYUDA}
      go('cierre'); await pausa(1000);
      const ins=[...document.querySelectorAll('#page-cierre input')].filter(e=>vis(e)&&(e.getAttribute('oninput')||'').includes('cierreSuma'));
      ins.forEach(i=>poner(i,'0')); poner(ins[1],'1'); poner(ins[2],'2'); poner(ins[4],'1'); poner(ins[6],'39');
      const mot=document.getElementById('cierre-motivo-conteo'); if(mot) mot.value='prueba automática';
      await window.guardarCierre(); await pausa(2500); return document.getElementById('toast').textContent;`);
    return /Cierre guardado/.test(r || '');
  });
  await paso('Tras el cierre: sin recordatorio y sale sin preguntar', async () => {
    const r = await js(`${AYUDA}
      go('pos'); await pausa(800); const franja=!!document.getElementById('recordar-cierre');
      window.lockApp(); await pausa(1000);
      return {franja, pregunta:!!document.querySelector('.modal-bg [data-r="cierre"]'), acceso:document.getElementById('lock-screen')?.style.display};`);
    return r && !r.franja && !r.pregunta && r.acceso === 'flex';
  });

  await paso('Vuelve a entrar y el botón de mercancía manda la foto', async () => {
    await js(`openEmpPIN(2002); document.getElementById('pin-input').value=${JSON.stringify(CUENTAS['2002'].clave)}; checkPIN();`);
    if (!(await esperar(`document.getElementById('sess-name')?.textContent==='Claudia'&&document.getElementById('lock-screen')?.style.display!=='flex'`, 20000))) return false;
    await pausa(2500);
    const r = await js(`${AYUDA}
      go('inventario'); await pausa(1500);
      const b=btn('Llegó mercancía',document.getElementById('inv-content')); if(!b) return 'sin botón';
      b.click(); await pausa(400);
      const cv=document.createElement('canvas'); cv.width=900; cv.height=1400; const x=cv.getContext('2d'); x.fillStyle='#fff'; x.fillRect(0,0,900,1400); x.fillStyle='#000'; x.font='40px sans-serif'; x.fillText('PRUEBA Fresa 2 kg $120',60,200);
      const blob=await new Promise(r=>cv.toBlob(r,'image/jpeg',0.9));
      await tpFotos([new File([blob],'ticket.jpg',{type:'image/jpeg'})]); await pausa(600);
      const m=document.getElementById('tp-modal');
      poner(m.querySelector('input[list]'),'Reyes Ramiro');
      btn('Mandar',m).click(); await pausa(500);
      const bloqueo=!!document.querySelector('#tp-env');   // sin decir si llegó todo, no se manda
      btn('Sí, todo',m).click(); await pausa(300); btn('Mandar',m).click(); await pausa(3000);
      const fin=/Listo, ya se mandó/.test(m.innerText); if(fin) btn('Listo',m).click();
      return bloqueo&&fin?'ok':'bloqueo='+bloqueo+' fin='+fin+' '+m.innerText.slice(0,120);`);
    if (r !== 'ok') throw new Error(r);
    const t = (await fsq('ticketsPend'));
    return t.length === 1 && val(t[0], 'quien') === 'Claudia' && val(t[0], 'estado') === 'pendiente';
  });
  await paso('Cobra $100 después del cierre: avisa una vez, la marca y pide cerrar otra vez', async () => {
    const r = await js(`${AYUDA}
      window.__avisos=[]; window.confirm=m=>{window.__avisos.push(m);return true;};
      go('pos'); await pausa(1200);
      const franja0=document.getElementById('pos-cerrada'); if(!vis(franja0)) return 'sin franja';
      const tile=[...document.querySelectorAll('.pitem')].find(p=>vis(p)&&p.innerText.includes('Panini Jamón Serrano')); tile.click(); await pausa(700);
      for(let i=0;i<3;i++){ const s=btn('Siguiente'); if(s){ s.click(); await pausa(500); } }
      const chip=btn('Chipotle'); if(chip){ chip.click(); await pausa(200); }
      const ag=btn('Agregar'); if(ag){ ag.click(); await pausa(700); }
      abrirCobro(); await pausa(800);
      const quien=[...document.querySelectorAll('button')].find(b=>vis(b)&&/Claudia/.test(b.innerText)&&b.closest('.modal-bg')); if(quien){ quien.click(); await pausa(800); }
      const m=modal('Cobro en Efectivo'); if(!m) return 'sin cobro';
      const nom=[...m.querySelectorAll('input')].find(i=>vis(i)&&/quién/i.test(i.placeholder||'')); if(nom) poner(nom,'Después del cierre');
      btn('$100',m).click(); await pausa(400); btn('Confirmar Cobro',m).click(); await pausa(3500);
      go('pos'); await pausa(900);
      return {avisos:window.__avisos.filter(x=>/ya se cerró/.test(x)).length, franja:document.getElementById('pos-cerrada').innerText, rec:document.getElementById('recordar-cierre')?.innerText||''};`);
    if (typeof r === 'string') throw new Error(r);
    if (!(r.avisos === 1 && /1 venta después/.test(r.franja) && /después del cierre/.test(r.rec))) throw new Error(JSON.stringify(r));
    const v = (await fsq('ventas')).filter(x => val(x, 'trasCorte'));
    return v.length === 1 && val(v[0], 'cliente') === 'Después del cierre';
  });
  // ── Lo que quedó en el emulador ──
  const ventas = (await fsq('ventas')).filter(v => val(v, 'vendedorNombre') === 'Claudia' && !val(v, 'anulada'));
  const cortes = await fsq('cortes'), retiros = await fsq('retiros'), mermas = await fsq('kpiCaptura'), conteos = await fsq('invDiario');
  const jamonDespues = await insumoPorNombre('Jamón serrano');
  await paso('Emulador: 2 ventas de Claudia, 1 después del cierre', async () => ventas.length === 2 && ventas.filter(v => val(v, 'trasCorte')).length === 1);
  await paso('Emulador: 1 cierre cuadrado de Claudia', async () => cortes.length === 1 && val(cortes[0], 'realizadoPor') === 'Claudia' && Number(val(cortes[0], 'diferencia')) === 0);
  await paso('Emulador: apertura y salida de efectivo', async () => retiros.length === 2);
  await paso('Emulador: merma y conteo guardados', async () => mermas.length === 1 && conteos.length >= 1);
  await paso('Emulador: la venta bajó el jamón y NO pisó el precio nuevo', async () =>
    Number(val(jamonDespues, 'qty')) < qtyAntes && Number(val(jamonDespues, 'precio')) === precioNuevo);
  await paso('Sin errores de permisos en la consola', async () => errores.length === 0);

  let mal = 0;
  for (const [ok, n] of resultados) { if (!ok) mal++; console.log(`${ok ? 'OK ' : 'MAL'} ${n}`); }
  if (errores.length) console.log('Errores vistos:\n  ' + errores.join('\n  '));
  console.log(`fallas: ${mal} de ${resultados.length}`);
  return mal;
}

let codigo = 1;
try { codigo = (await main()) ? 1 : 0; }
catch (e) { console.error('La prueba no pudo correr:', e.message); }
finally { try { ws?.close(); } catch {} chrome.kill(); await pausa(300); try { rmSync(perfil, { recursive: true, force: true }); } catch {} }
process.exit(codigo);
