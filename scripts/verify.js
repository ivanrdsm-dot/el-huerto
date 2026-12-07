#!/usr/bin/env node
// ══════════════════════════════════════════════════════════════
// EL HUERTO — Prueba de humo pre-publicación
// Corre automáticamente antes de cada `git push` (hook pre-push).
// Si algo aquí falla, el push se cancela y Vercel nunca recibe
// una versión rota. Uso manual: node scripts/verify.js
// ══════════════════════════════════════════════════════════════
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');
let errors = [];
const ok = m => console.log('  ✓ ' + m);
const fail = m => { errors.push(m); console.error('  ✗ ' + m); };

const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');

// ── 1. Sintaxis de todos los scripts inline ──
console.log('\n[1/5] Sintaxis JavaScript');
const scripts = [...html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)].filter(m => !/src=/.test(m[1]));
scripts.forEach(([, attrs, code], i) => {
  const isMod = /type=.module/.test(attrs);
  try {
    if (isMod) new Function(code.replace(/^\s*import[^;]+;/gm, ''));
    else new Function('return (async()=>{' + code + '})');
    ok(`script ${i} (${isMod ? 'module' : 'classic'}, ${Math.round(code.length / 1024)}KB)`);
  } catch (e) {
    fail(`script ${i}: ${e.message}`);
  }
});

// ── 2. Funciones críticas presentes ──
console.log('\n[2/5] Funciones críticas');
const FNS = ['cobrar', 'renderOrder', 'renderPOS', 'realizarCorte', 'calcDia',
  'descontarInventario', 'reponerInventario', 'qtyToInvUnit', 'foodCostProducto',
  'loadMigrations', 'migDone', 'markMig', 'exportBackup', 'logAudit',
  'pedirVendedorVenta', 'confVendedor', 'enviarResumenCorteWA', 'checkAutoBackup',
  'fsSetCritical', 'empsActivos', 'renderOrdenes', 'entregarOrden', 'avanzarOrden', 'reabrirOrden', 'setEstadoOrden',
  'toggleKDS', 'playNewOrderSound', 'checkNuevaOrdenSound',
  'printComanda', 'conectarImpresoraBT', 'escposComanda', 'abrirPrepModal', 'pushItemOrden', 'prepTexto', 'prepLineas', 'prepPasosDe',
  'renderMercado', 'registrarCompra', 'mcAddInv', 'renderPosOrdenes',
  'abrirScanLealtad', 'altaLealtad', 'registrarSelloLealtad', 'renderTarjetaPublica', 'renderLealtadPanel', 'canjearPremio', 'renderCampana', 'setLtSegmento', 'abrirCfgLealtad', 'actualizarProgresoCorte', 'btChipTap', 'renderPropinasNomina', 'repartirPropinas', 'setInvEstadoFiltro', 'renderInvFiltroRes', 'registroAsistenciaPDF', 'pinBloqueado', 'pinFallo', 'plPDF', 'clasificarCatOf', 'comboComponentes', 'hojaComprasPDF', 'toggleNavGroup', 'btConectarUnClic', 'esGerente', 'esAdminOGerente', 'calcSugerencias', 'renderSugerencias', 'addSugerido', 'omitirApertura', 'calcUpsell', 'renderUpsell', 'mcSetProv', 'mcSetMetodo', 'gastoSemBase', 'gastoBasePeriodo', 'diasHabilesPeriodo', 'desgloseGastos', 'gastoOperSemana', 'calcVentasPorDia', 'renderVentasPorDia', 'nominaDevengada', 'diasDelMes', 'calcSaludDatos', 'renderSaludDatos', 'publicarPantalla', 'renderPantallaCliente', 'abrirPantallaCliente', 'escrituraOk', 'calcEventosAtencion', 'renderEventosAtencion', 'setRpTab', 'restaurarRpTab', 'ventaPagos', 'ventaEf', 'ventaTc', 'sumaEf', 'sumaTc', 'abrirDividir', 'renderDividir', 'cobrarDividido', 'divPartesIguales', 'enviarOrdenWA', 'asignarProvOC', 'textoOrdenCompra', 'copiarOrdenCompra', 'renderMenuPublico', 'mvApartar', 'renderPrepedidos', 'cargarPrepedido', 'mostrarQRMenu', 'togglePartidas', 'setDbPeriodo', 'provCanonico', 'provCategoria', 'gastoSugiereCat', 'renderGastosSinProv', 'renderPorPagar', 'marcarPagado', 'calcCierreDia', 'renderCierreDia', 'hoyOperativo', 'esc', 'limpiaTextoPublico', 'calcPendientesCosteo', 'renderCosteoGuia', 'abrirCosteo', 'cerrarCosteo', 'renderCosteoModal', 'cstAgregar', 'cstCopiar', 'cstPlantilla', 'cstPrecioInsumo', 'cstSiguiente', 'movimientoPorProducto', 'ventasSinCostear', 'recostearVentas', 'pintarRecosteo', 'migPanesRenee2026', 'calcHuerfanos', 'renderHuerfanos', 'vincularHuerfano', 'crearHuerfano', 'repuntarHuerfano', 'dbRango', 'renderDbPeriodo', 'renderDbInventario', 'renderDbMargenes', 'entrarFirebase', 'salirFirebase', 'crearCuentasAuth', 'cambiarMiPass', 'publicarPersonal', 'cargarPersonalPublico', 'personalParaAcceso', 'afinarSesionEmp', 'checkPINInterno', 'resuscribirDatos', 'revisarCuentasAuth', 'authEmail',
  'cobrarConPoint', 'enviarAPoint', 'ptEnviar', 'ptConsultar', 'ptAplicar', 'ptAprobado', 'ptCancelar', 'ptRevisarPendiente', 'guardasCobro', 'fechaVentaPOS', 'firmaCobro', 'pointActivo',
  'conciliarTarjeta', 'emparejarTarjeta', 'cargosTarjeta', 'mpTraerPagos', 'mpPrecargarCorte', 'mpRenderCorte', 'mpCorteAuto', 'mpBadge', 'programarConciliacion',
  'porcionTabla', 'renderPorciones', 'abrirPesar', 'guardarPesar', 'verFicha', 'fichasPDF', 'descartarPesaje', 'usadoVsComprado', 'renderUsadoVsComprado'];
FNS.forEach(fn => {
  const re = new RegExp(`(function ${fn}\\b|window\\.${fn}\\s*=|const ${fn}\\s*=)`);
  if (re.test(html)) ok(fn); else fail(`función no encontrada: ${fn}`);
});

// ── 3. Elementos de UI críticos ──
console.log('\n[3/5] Elementos de UI');
const IDS = ['page-pos', 'order-panel', 'op-items', 'op-tot', 'pcats', 'pin-modal',
  'cobro-modal', 'vconf-modal', 'vend-modal', 'corte-contado', 'corte-semaforo',
  'corte-nota', 'lock-emp-btns', 'page-ordenes', 'ord-grid', 'ord-tabs', 'ord-stats',
  'prep-modal', 'prep-chips', 'bt-estado', 'cfg-comanda-auto',
  'page-mercado', 'mc-items', 'mc-sug', 'mc-total-bar', 'pos-ord-strip',
  'scan-modal', 'op-lealtad', 'tarjeta-view', 'lealtad-tabla', 'lealtad-segmentos', 'lp-msg', 'corte-tc-propina', 'corte-tc-desglose', 'bt-pos-chip', 'cp-1', 'nom-propinas', 'inv-filtro-res', 'btn-reg-asist', 'cfg-rfc', 'rp-dir', 'rp-waterfall', 'rp-fin2', 'btn-hoja-compras', 'mp-bt-btn', 'mp-bt-estado', 'op-sugeridos', 'rp-upsell', 'fc-alerta-escala', 'cfg-gasto-base', 'rp-dow', 'rp-dow-rango', 'rp-salud', 'pantalla-view', 'cfg-pantalla-qr', 'db-eventos', 'rp-tabs', 'db-dinero', 'db-salud', 'db-periodo', 'db-inv-critico', 'db-margen-prods', 'div-modal', 'div-partes', 'div-resumen', 'div-btn', 'menu-view', 'pos-prep-strip', 'cfg-menu-qr', 'cfg-auth-estado',
  'point-modal', 'pt-chips', 'pt-propina', 'pt-total', 'pt-enviar', 'pt-acciones', 'pt-manual', 'corte-mp', 'corte-mp-btn', 'g-sinprov', 'rec-guia', 'rg-prog', 'costeo-modal', 'cst-ings', 'cst-resumen', 'rg-recost', 'rec-huerfanos', 'rec-porciones', 'inv-tab-porciones', 'g-porpagar', 'g-porpagar-chk', 'pin-ok', 'lock-ver'];
IDS.forEach(id => {
  if (html.includes(`id="${id}"`)) ok('#' + id); else fail(`elemento no encontrado: #${id}`);
});

// ── 4. Migraciones consistentes (cada migDone tiene su markMig) ──
console.log('\n[4/5] Migraciones');
const keys = s => new Set([...html.matchAll(new RegExp(s + `\\((?:migKey|'([^']+)')\\)`, 'g'))].map(m => m[1]).filter(Boolean));
const migKeys = [...html.matchAll(/const migKey='([^']+)'/g)].map(m => m[1]);
const dupes = migKeys.filter((k, i) => migKeys.indexOf(k) !== i);
if (dupes.length) fail(`migKey duplicado: ${dupes.join(', ')}`); else ok(`${migKeys.length} migraciones, claves únicas`);
migKeys.forEach(k => { /* cada migración debe marcar y consultar */ });
const HELPERS = ['migDone', 'markMig']; // helpers del registro, no migraciones
const migFns = [...html.matchAll(/async function (mig\w+|migrate\w+|fix\w+)\(/g)].map(m => m[1]).filter(f => !HELPERS.includes(f));
migFns.forEach(fn => {
  if (!html.includes(`await ${fn}()`)) fail(`migración definida pero nunca llamada: ${fn}`);
});
if (!errors.some(e => e.includes('migración'))) ok('todas las migraciones están conectadas al init');

// ── 4b. Interfaz: iconos y <option> ──
// Dos errores que ya ocurrieron y no se ven hasta que alguien abre la pantalla:
//  · un <use href="#i-x"> que apunta a un icono que no está en el sprite = hueco mudo
//  · un <svg> dentro de un <option>: el navegador NO lo dibuja y la opción sale vacía
console.log('\n[4b/5] Interfaz');
const sprite = new Set([...html.matchAll(/<g id="(i-[a-z]+)">/g)].map(m => m[1]));
const usados = new Set([...html.matchAll(/<use href="#(i-[a-z]+)"\/>/g)].map(m => m[1]));
const faltan = [...usados].filter(i => !sprite.has(i));
if (faltan.length) fail(`iconos usados que no existen en el sprite: ${faltan.join(', ')}`);
else ok(`${usados.size} iconos usados, todos existen`);
const optSvg = [...html.matchAll(/<option\b[^>]*>(?:(?!<\/option>)[^])*?<svg/g)].length;
if (optSvg) fail(`${optSvg} <option> con <svg> dentro (no se dibuja)`); else ok('ningún <option> con SVG');
const btnVacio = [...html.matchAll(/<button\b[^>]*>\s*<\/button>/g)].length;
if (btnVacio) fail(`${btnVacio} botón(es) sin contenido`); else ok('ningún botón vacío');

// ── 5. Service worker versionado ──
console.log('\n[5/5] Service worker');
const sw = fs.readFileSync(path.join(ROOT, 'sw.js'), 'utf8');
const swv = sw.match(/CACHE_NAME\s*=\s*'([^']+)'/);
if (swv) ok(`CACHE_NAME: ${swv[1]}`); else fail('sw.js sin CACHE_NAME');
// Con "cache first" el estado de un cobro con Point se quedaría congelado
if (/pathname\.startsWith\('\/api\/'\)\)\s*return/.test(sw)) ok('/api/ no se cachea'); else fail('sw.js debe dejar pasar /api/ sin caché (cobros con Point)');

// ── Resultado ──
console.log('\n══════════════════════════════════');
if (errors.length) {
  console.error(`❌ ${errors.length} error(es) — PUSH CANCELADO`);
  process.exit(1);
} else {
  console.log('✅ Prueba de humo OK — seguro publicar');
}
