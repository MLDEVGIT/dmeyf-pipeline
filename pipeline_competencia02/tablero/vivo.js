/* Transporte del tablero en vivo: lo único de la página que pide algo a la red. Solo lo incluye la página en vivo
   (pagina.html() sin datos); el reporte guardado no lo trae, así que no puede conectarse a nada.

   - /api/entornos al abrir (reintenta cada 5 s si falla); el entorno sale del fragmento de la URL (#…&entorno=x); si no,
     es `produccion` y, si no existe, el de la corrida más reciente (L.entornoInicial).
   - /api/estado (E, del registro) al abrir, al reconectar y con cada aviso de la base (Server-Sent Events).
   - /api/reporte (R, el reporte publicado) al abrir y cuando /api/estado informa otra generación del objeto.
   Insignia de la conexión, siempre a la vista con la hora del último dato: en vivo (verde), actualizando cada 2 s
   (ámbar: sondeo) o sin conexión (rojo: falló el último pedido). Pasa a sondeo si los eventos fallan tres veces
   seguidas, si el navegador deja cerrada la conexión de eventos (y reintenta abrirla cada 10 s), si pasa un minuto
   sin nada o si falla un pedido del estado; vuelve a «en vivo» cuando la conexión de eventos se abre de nuevo. Con la
   pestaña oculta, la conexión se cierra. Un error al dibujar no cuenta como «sin conexión»: queda en la consola. */
(function () {
  "use strict";
  var T = window.Tablero, L = window.L;
  var entorno = null, corrida = null, generacion;   // generacion: undefined = todavía no se leyó el reporte
  var fuente = null, fallas = 0, ultimo = Date.now(), sondeo = null, pendiente = null, reconexion = null;
  var conexion = "conectando", ultimoDato = null;

  function marca(estado) {
    conexion = estado;
    var texto = { conectando: "conectando…", vivo: "en vivo", sondeo: "actualizando cada 2 s", sin_conexion: "sin conexión" }[estado];
    T.marca(texto + (ultimoDato ? " · último dato " + ultimoDato.toLocaleTimeString("es-AR") : ""), estado);
  }
  function pedirJSON(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
  }

  // Pide el estado completo. Solo el pedido cuenta como conexión: si falla (red cortada, 429 de Cloud Run, base
  // reiniciándose), marca «sin conexión» y sigue preguntando cada 2 s. Lo de dibujar va fuera del catch.
  function pedir() {
    var e = entorno, q = "entorno=" + encodeURIComponent(e) + (corrida ? "&corrida=" + corrida : "");
    return pedirJSON("/api/estado?" + q).then(function (E) {
      if (e !== entorno) return;   // la respuesta de un entorno que ya se dejó
      ultimoDato = new Date();
      marca(sondeo ? "sondeo" : fuente && fuente.readyState === EventSource.OPEN ? "vivo" : "conectando");
      T.estado(E);
      if (E.reporte_generacion !== generacion) pedirReporte(E.reporte_generacion);
    }, function (err) {
      console.warn("tablero: el pedido de estado falló, se reintenta cada 2 s:", err);
      iniciarSondeo();
      marca("sin_conexion");
    });
  }
  // El reporte de una generación. Si no se pudo leer (bucket que no respondió), la generación no se da por leída: el
  // próximo estado lo vuelve a pedir. Si no hay reporte publicado (generación nula), no se insiste.
  function pedirReporte(gen) {
    var e = entorno;
    pedirJSON("/api/reporte?entorno=" + encodeURIComponent(e)).then(function (r) {
      if (e !== entorno) return;
      if (r.disponible || gen === null) generacion = gen;
      T.reporte(r.disponible ? r.datos : null, r.motivo);
    }, function (err) { console.warn("tablero: el pedido del reporte falló:", err); });
  }

  // ---------- empuje con respaldo por sondeo
  function conectar() {
    clearTimeout(reconexion);   // un reintento pendiente no cierra después una conexión sana
    if (fuente) fuente.close();
    fuente = new EventSource("/api/eventos?entorno=" + encodeURIComponent(entorno));
    fuente.onopen = function () { fallas = 0; ultimo = Date.now(); pararSondeo(); pedir(); };
    fuente.addEventListener("cambio", function () {
      ultimo = Date.now(); clearTimeout(pendiente); pendiente = setTimeout(pedir, 300);
    });
    fuente.onmessage = function () { ultimo = Date.now(); };
    fuente.onerror = function () {
      var f = fuente;
      fallas += 1;
      // tres fallas seguidas, o el navegador dejó la conexión cerrada para siempre (pedido bloqueado, respuesta que
      // no es de eventos): sondeo ya, y un intento nuevo de conexión cada 10 s
      if (fallas >= 3 || f.readyState === EventSource.CLOSED) iniciarSondeo();
      if (f.readyState === EventSource.CLOSED) {
        clearTimeout(reconexion);
        reconexion = setTimeout(function () { if (!document.hidden) conectar(); }, 10000);
      }
    };
  }
  function iniciarSondeo() {
    if (sondeo) return;
    if (conexion !== "sin_conexion") marca("sondeo");
    sondeo = setInterval(pedir, 2000);
  }
  function pararSondeo() {
    clearInterval(sondeo); sondeo = null; marca("vivo");
  }
  // un minuto sin nada (el servidor manda un mensaje cada 20 s): la conexión murió sin avisar. Con la pestaña oculta
  // no hay conexión a propósito, así que no se vigila.
  setInterval(function () { if (fuente && !document.hidden && Date.now() - ultimo > 60000) { iniciarSondeo(); conectar(); } }, 5000);
  // el navegador avisa cuando pierde y recupera la red: rojo enseguida, y al volver se reconecta y pide todo
  window.addEventListener("offline", function () { marca("sin_conexion"); iniciarSondeo(); });
  window.addEventListener("online", function () { if (entorno) { conectar(); pedir(); } });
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
  marca("conectando");
  (function entornos() {   // al abrir; si falla o no hay ninguno todavía, reintenta cada 5 s
    pedirJSON("/api/entornos").then(function (lista) {
      if (!lista.length) { T.marca("sin entornos con registro", "sondeo"); setTimeout(entornos, 5000); return; }
      entorno = L.entornoInicial(lista, pedido);
      T.entornos(lista, entorno);
      pedir(); conectar();
    }, function (err) {
      console.warn("tablero: no se pudo leer la lista de entornos, se reintenta en 5 s:", err);
      marca("sin_conexion"); setTimeout(entornos, 5000);
    });
  })();
})();
