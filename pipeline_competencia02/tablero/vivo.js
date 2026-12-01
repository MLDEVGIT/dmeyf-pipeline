/* Transporte del tablero en vivo: lo único de la página que pide algo a la red. Solo lo incluye la página en vivo
   (pagina.html() sin datos); el reporte guardado no lo trae, así que no puede conectarse a nada.

   - /api/entornos al abrir; el entorno sale del fragmento de la URL (#…&entorno=x) o es el de la corrida más reciente.
   - /api/estado (E, del registro) al abrir, al reconectar y con cada aviso de la base (Server-Sent Events).
   - /api/reporte (R, el reporte publicado) al abrir y cuando /api/estado informa otra generación del objeto.
   Respaldo por sondeo cada 2 s, con la marca «actualizando cada 2 s», si los eventos fallan tres veces seguidas, si
   pasa un minuto sin nada (ni el mensaje vacío de cada 20 s) o si falla un pedido del estado; vuelve al empuje cuando
   la conexión de eventos se abre de nuevo. Con la pestaña oculta, la conexión se cierra. */
(function () {
  "use strict";
  var T = window.Tablero, L = window.L;
  var entorno = null, corrida = null, generacion;   // generacion: undefined = todavía no se pidió el reporte
  var fuente = null, fallas = 0, ultimo = Date.now(), sondeo = null, pendiente = null;

  function pedirJSON(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }

  // Pide el estado completo. No lanza: si falla (red, 429 de Cloud Run, base reiniciándose), pasa a sondear.
  function pedir() {
    var q = "entorno=" + encodeURIComponent(entorno) + (corrida ? "&corrida=" + corrida : "");
    return pedirJSON("/api/estado?" + q).then(function (E) {
      if (E.entorno !== entorno) return;   // la respuesta de un entorno que ya se dejó
      T.estado(E);
      if (E.reporte_generacion !== generacion) return pedirReporte(E.reporte_generacion);
    }).catch(function () { iniciarSondeo(); });
  }
  function pedirReporte(gen) {
    var e = entorno;
    return pedirJSON("/api/reporte?entorno=" + encodeURIComponent(e)).then(function (r) {
      if (e !== entorno) return;
      generacion = gen;   // recién ahora: si el pedido falla, el próximo estado lo vuelve a intentar
      T.reporte(r.disponible ? r.datos : null, r.motivo);
    });
  }

  // ---------- empuje con respaldo por sondeo
  function conectar() {
    if (fuente) fuente.close();
    fuente = new EventSource("/api/eventos?entorno=" + encodeURIComponent(entorno));
    fuente.onopen = function () { fallas = 0; ultimo = Date.now(); pararSondeo(); pedir(); };
    fuente.addEventListener("cambio", function () {
      ultimo = Date.now(); clearTimeout(pendiente); pendiente = setTimeout(pedir, 300);
    });
    fuente.onmessage = function () { ultimo = Date.now(); };
    fuente.onerror = function () { fallas += 1; if (fallas >= 3) iniciarSondeo(); };
  }
  function iniciarSondeo() {
    if (sondeo) return;
    T.marca("actualizando cada 2 s", "sondeo");
    sondeo = setInterval(pedir, 2000);
  }
  function pararSondeo() {
    clearInterval(sondeo); sondeo = null; T.marca("en vivo", "");
  }
  setInterval(function () { if (fuente && Date.now() - ultimo > 60000) { iniciarSondeo(); conectar(); } }, 5000);
  document.addEventListener("visibilitychange", function () {
    if (document.hidden) { if (fuente) fuente.close(); fuente = null; } else if (entorno) { conectar(); pedir(); }
  });

  // ---------- acciones de la página
  function elegirEntorno(e) {
    entorno = e; corrida = null; generacion = undefined;
    T.reporte(null, null);
    conectar(); pedir();
  }
  function elegirCorrida(id) { corrida = id; pedir(); }

  var pedido = L.leerEstado(location.hash, null).entorno;
  T.iniciar(null, { elegirEntorno: elegirEntorno, elegirCorrida: elegirCorrida });
  pedirJSON("/api/entornos").then(function (lista) {
    entorno = lista.indexOf(pedido) >= 0 ? pedido : lista[0];
    T.entornos(lista, entorno);
    if (!entorno) { T.marca("sin entornos con registro", "sondeo"); return; }
    pedir(); conectar();
  }).catch(function () { T.marca("no se pudo conectar con el tablero", "sondeo"); });
})();
