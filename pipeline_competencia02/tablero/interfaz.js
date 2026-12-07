/* Interfaz del tablero: la misma página para el tablero en vivo y el reporte guardado (tablero/pagina.py).
   Pestañas, filtros compartidos, tarjetas y gráficos SVG. Depende de logica.js (window.L). Sin pedidos de red: en
   vivo, el transporte (vivo.js) le pasa los datos con window.Tablero; el reporte guardado los trae incrustados.
   Todo se vuelve a dibujar desde los datos (D: reporte por mes; E: en vivo, del registro), el estado S (en el
   fragmento de la URL) y U (selecciones locales de cada gráfico). */
(function () {
  "use strict";
  var L = window.L, REC = L.REC, ALT = L.ALT;
  var app = document.getElementById("app");
  // VIVO: null en el reporte guardado; en vivo, las acciones del transporte (elegirCorrida, elegirEntorno).
  var D = null, E = null, VIVO = null, MOTIVO = null, ENTORNOS = [], MARCA = { texto: "conectando…", clase: "" };
  var EST = {}, TODOS = [];
  var COLOR = {}; COLOR[REC] = "s1"; COLOR[ALT] = "s2";
  var ETQ_T = { completa: "✓ completa", parcial: "◐ parcial", pendiente: "○ pendiente", no_disponible: "— no disponible" };
  var S = L.leerEstado(location.hash, null);
  var U0 = { metNeg: "ganancia", metScore: "0.5", escala: "log", mesDist: null, variable: null, metVar: "ceros",
             metCli: "nuevos", metCoinc: "jaccard", ocultas: {}, metMem: null, soloSenales: true, mesPsi: null, aviso: { mes: "", etapa: "", nivel: "", regla: "" } };
  var U = JSON.parse(JSON.stringify(U0));
  function ponerReporte(R) {
    D = R; EST = {}; TODOS = [];
    if (!D) return;
    // clave de cada estrategia (L.claves) y su color en el orden del catálogo: con dos, s1 y s2 como siempre
    D.catalogo.estrategias.forEach(function (e, i) { var k = e.clave || e.rol; EST[k] = e; COLOR[k] = color(i); });
    TODOS = D.meses.map(function (m) { return m.mes; });
    U0.metMem = memInicial();
    if (U.metMem === null) U.metMem = U0.metMem;
  }
  function color(i) { return "s" + (i % 7 + 1); }   // tablero.css define --s1 … --s7
  function memInicial() {
    var ks = ["pico_working_set_mb", "pico_commit_privado_mb", "rss_mb"];
    for (var i = 0; i < ks.length; i++) {
      if (D.meses.some(function (m) { return m.memoria && m.memoria[ks[i]] !== null && m.memoria[ks[i]] !== undefined; })) return ks[i];
    }
    return ks[0];
  }
  // modelo-de-respaldo: en un mes degradado, qué habría enviado el respaldo sin historia (la salida no cambia)
  function respaldo(m) {
    var r = m.respaldo;
    return r ? " Respaldo sin historia (<code>" + esc(r.id) + "</code>): habría enviado " + r.envios + " clientes; coincide con la recomendada en " + r.interseccion + " (Jaccard " + (r.jaccard === null ? "—" : r.jaccard.toFixed(3)) + "). La salida es la de la recomendada." : "";
  }
  // Tratamiento de variables rotas (etapa calidad, catálogo con `tratamiento`). Meses sin etapa calidad (ejecuciones
  // anteriores, con el detector de E06) o con tratamiento «ninguno»: se conserva el dato recibido.
  function tratadas(m) { return m.tratamiento && m.tratamiento.metodo !== "ninguno" ? m.tratamiento.rotas : []; }
  function textoDato(m) {
    var r = tratadas(m);
    return r.length ? r.length + " variables rotas tratadas con «" + esc(D.catalogo.tratamiento_nombre || m.tratamiento.metodo) + "»" : "se conserva el dato recibido";
  }

  function esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function ayuda(t) { return '<details class="ayuda" data-k="' + esc(t.slice(0, 60)) + '"><summary aria-label="Ayuda">?</summary><div>' + t + "</div></details>"; }
  function seg(s) { return s === null || s === undefined ? "" : s < 60 ? L.nd(s, 1) + " s" : Math.floor(s / 60) + " min " + Math.round(s % 60) + " s"; }
  function hora(t) { return t ? new Date(t).toLocaleTimeString("es-AR") : ""; }
  function chipT(m) {
    var t = m.target.estado;
    var falta = m.target.falta && m.target.falta.length ? " (falta " + m.target.falta.map(L.mesTxt).join(", ") + ")" : "";
    return '<span class="chip ' + esc(t) + '" title="' + esc((ETQ_T[t] || t) + falta) + '">' + L.mesTxt(m.mes) + " " + (ETQ_T[t] || t).split(" ")[0] + "</span>";
  }
  function fmtv(v, dec, unidad) { return v === null || v === undefined ? "—" : L.nd(v, dec) + (unidad || ""); }
  function pendTxt(p) { return p.estado === "parcial" ? "parcial" : p.estado === "pendiente" ? "pendiente" : p.estado === "fuera" ? "no está entre las importantes de ese catálogo" : "no disponible"; }
  function opciones(obj, sel) {
    return Object.keys(obj).map(function (k) {
      return '<option value="' + k + '"' + (k === sel ? " selected" : "") + ">" + esc(obj[k].nombre) + "</option>";
    }).join("");
  }
  function sel(ctl, obj, valor, etiqueta) {
    return '<label class="ctl"><span class="sub">' + etiqueta + '</span><select data-ctl="' + ctl + '">' + opciones(obj, valor) + "</select></label>";
  }
  function tabla(cab, filas) {
    return '<div class="tabla"><table><thead><tr>' + cab.map(function (c) { return "<th>" + c + "</th>"; }).join("") +
      "</tr></thead><tbody>" + filas.map(function (f) { return "<tr>" + f.join("") + "</tr>"; }).join("") + "</tbody></table></div>";
  }
  function td(v, n) { return n ? '<td class="n">' + v + "</td>" : "<td>" + v + "</td>"; }
  function tdp(t) { return '<td class="n p">' + esc(t) + "</td>"; }
  function vacio(t) { return '<div class="vacio">' + t + "</div>"; }

  // ---------------------------------------------------------------- gráficos
  function ticks(lo, hi, n) {
    if (!(hi > lo)) { hi = lo + 1; }
    var paso = Math.pow(10, Math.floor(Math.log10((hi - lo) / n)));
    [1, 2, 2.5, 5, 10].some(function (f) { if ((hi - lo) / (paso * f) <= n) { paso *= f; return true; } return false; });
    var out = [], v = Math.floor(lo / paso) * paso;
    for (var i = 0; i < 50; i++) { out.push(+v.toFixed(10)); if (v >= hi - 1e-12) break; v += paso; }
    return out;
  }
  function escala(v, d0, d1, r0, r1) { return d1 === d0 ? r0 : r0 + (v - d0) * (r1 - r0) / (d1 - d0); }
  function leyenda(items) {
    return '<div class="leyenda">' + items.map(function (i) { return '<span><i class="' + (i.cls || "") + '" style="' + (i.color ? "background:var(--" + i.color + ")" : "") + '"></i>' + esc(i.nombre) + "</span>"; }).join("") + "</div>";
  }
  // series por mes; los puntos sin valor se marcan huecos sobre la base con su estado (pendiente, parcial, no disponible)
  function lineas(c) {
    var W = 600, H = c.alto || 220, ml = 56, mr = 78, mt = 12, mb = 28;
    var vals = [];
    c.series.forEach(function (s) { s.pts.forEach(function (p) { if (p.valor !== null && (!c.log || p.valor > 0)) vals.push(p.valor); }); });
    var refs = c.refs || [];   // líneas horizontales de referencia (umbrales), que entran en la escala si hay valores
    // «fuera»: la serie no corresponde a ese mes (deriva de las importantes); se corta la línea sin marcar hueco
    var hayHuecos = c.series.some(function (s) { return s.pts.some(function (p) { return p.valor === null && p.estado !== "fuera"; }); });
    if (!vals.length) {
      var motivos = {};
      c.series.forEach(function (s) { s.pts.forEach(function (p) { motivos[pendTxt(p)] = 1; }); });
      return vacio("Sin valores para la selección: " + (Object.keys(motivos).join(", ") || "no hay meses") + ".");
    }
    var tr, yt, d0, d1;
    if (c.log) {
      var lo = Math.floor(Math.log10(Math.min.apply(null, vals))), hi = Math.ceil(Math.log10(Math.max.apply(null, vals)));
      if (hi === lo) hi = lo + 1;
      yt = []; for (var k = lo; k <= hi; k++) yt.push(Math.pow(10, k));
      tr = function (v) { return Math.log10(v); }; d0 = lo; d1 = hi;
    } else {
      yt = ticks(Math.min(0, Math.min.apply(null, vals)), Math.max.apply(null, vals.concat(refs.map(function (r) { return r.valor; }))) * 1.05, 5);
      tr = function (v) { return v; }; d0 = yt[0]; d1 = yt[yt.length - 1];
    }
    var n = c.x.length;
    var X = function (i) { return ml + (i + 0.5) * (W - ml - mr) / n; };
    var Y = function (v) { return escala(tr(v), d0, d1, H - mb, mt); };
    var o = ['<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(c.titulo) + '">'];
    yt.forEach(function (v) {
      o.push('<line class="grid" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '"/>' +
             '<text x="' + (ml - 6) + '" y="' + (Y(v) + 4).toFixed(1) + '" text-anchor="end">' + esc(c.fmtEje ? c.fmtEje(v) : L.nd(v, c.decEje === undefined ? 0 : c.decEje)) + "</text>");
    });
    c.x.forEach(function (m, i) { if (n <= 12 || i % 2 === 0) o.push('<text x="' + X(i).toFixed(1) + '" y="' + (H - 9) + '" text-anchor="middle">' + L.mesTxt(m) + "</text>"); });   // con más de 12 meses, una sí y una no
    refs.forEach(function (r) {
      o.push('<line class="ref" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(r.valor).toFixed(1) + '" y2="' + Y(r.valor).toFixed(1) + '"/>' +
             '<text class="ref-t" x="' + (W - mr + 6) + '" y="' + (Y(r.valor) + 4).toFixed(1) + '">' + esc(r.nombre) + "</text>");
    });
    var base = Y(c.log ? Math.pow(10, d0) : Math.max(d0, 0));
    c.series.forEach(function (s, si) {
      var tramo = [];
      var cerrar = function () { if (tramo.length > 1) o.push('<polyline fill="none" stroke="var(--' + s.color + ')" stroke-width="2" points="' + tramo.join(" ") + '"/>'); tramo = []; };
      s.pts.forEach(function (p, i) {
        if (p.valor === null || (c.log && !(p.valor > 0))) { cerrar(); return; }
        tramo.push(X(i).toFixed(1) + "," + Y(p.valor).toFixed(1));
      });
      cerrar();
      s.pts.forEach(function (p, i) {
        var tip;
        if (p.estado === "fuera") return;
        if (p.valor === null || (c.log && !(p.valor > 0))) {
          tip = L.mesTxt(p.mes) + " · " + s.nombre + ": " + pendTxt(p);
          o.push('<g data-tip="' + esc(tip) + '"><circle class="hueco" cx="' + (X(i) + si * 7 - 3).toFixed(1) + '" cy="' + (base - 6).toFixed(1) + '" r="4"/>' +
                 '<circle cx="' + X(i).toFixed(1) + '" cy="' + (base - 6).toFixed(1) + '" r="11" fill="transparent"/></g>');
          return;
        }
        tip = L.mesTxt(p.mes) + " · " + s.nombre + ": " + fmtv(p.valor, c.dec, c.unidad) + (p.sustituta ? " (salida de la sustituta)" : "");
        if (p.sustituta) o.push('<circle class="sustituta" cx="' + X(i).toFixed(1) + '" cy="' + Y(p.valor).toFixed(1) + '" r="7"/>');
        o.push('<g data-tip="' + esc(tip) + '"><circle class="pt" cx="' + X(i).toFixed(1) + '" cy="' + Y(p.valor).toFixed(1) + '" r="4" fill="var(--' + s.color + ')"/>' +
               '<circle cx="' + X(i).toFixed(1) + '" cy="' + Y(p.valor).toFixed(1) + '" r="12" fill="transparent"/></g>');
      });
    });
    if (c.series.length <= 3) {  // rótulos directos cortos, separados
      var etq = [];
      c.series.forEach(function (s) {
        for (var i = s.pts.length - 1; i >= 0; i--) {
          var p = s.pts[i];
          if (p.valor !== null && (!c.log || p.valor > 0)) { if (s.corto) etq.push([Y(p.valor) + 4, X(i) + 9, s.corto]); break; }
        }
      });
      etq.sort(function (a, b) { return a[0] - b[0]; });
      for (var j = 1; j < etq.length; j++) etq[j][0] = Math.max(etq[j][0], etq[j - 1][0] + 13);
      etq.forEach(function (e) { o.push('<text class="etq" x="' + e[1].toFixed(1) + '" y="' + e[0].toFixed(1) + '">' + esc(e[2]) + "</text>"); });
    }
    o.push('<line class="base" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + (H - mb) + '" y2="' + (H - mb) + '"/></svg>');
    var ley = c.series.length > 1 ? c.series.map(function (s) { return { nombre: s.nombre, color: s.color }; }) : [];
    if (hayHuecos) ley.push({ nombre: "sin valor (pendiente / no disponible)", cls: "hueco-ley" });
    return (ley.length ? leyenda(ley) : "") + o.join("");
  }

  function barrasTiempo(meses) {
    var W = 720, H = 270, ml = 52, mr = 132, mt = 12, mb = 28;
    var etapas = D.etapas.filter(function (e) { return !U.ocultas[e.clave]; });
    var colores = {}; D.etapas.forEach(function (e, i) { colores[e.clave] = color(i); });
    var tot = meses.map(function (m) { return etapas.reduce(function (a, e) { return a + (m.etapas[e.clave] || 0); }, 0); });
    var top = Math.max.apply(null, tot.concat([D.limites.limite_s * 1.05]));
    var yt = ticks(0, top, 5); top = yt[yt.length - 1];
    var Y = function (v) { return escala(v, 0, top, H - mb, mt); };
    var n = meses.length, bw = Math.min(54, (W - ml - mr) / n * 0.6);
    var o = ['<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Tiempo por mes y por etapa">'];
    yt.forEach(function (v) { o.push('<line class="grid" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '"/><text x="' + (ml - 6) + '" y="' + (Y(v) + 4).toFixed(1) + '" text-anchor="end">' + L.n0(v) + "</text>"); });
    meses.forEach(function (m, i) {
      var cx = ml + (i + 0.5) * (W - ml - mr) / n, acc = 0;
      etapas.forEach(function (e) {
        var v = m.etapas[e.clave];
        if (!v) return;
        o.push('<rect class="seg" data-tip="' + esc(L.mesTxt(m.mes) + " · " + e.nombre + ": " + L.nd(v, 1) + " s") + '" x="' + (cx - bw / 2).toFixed(1) + '" y="' + Y(acc + v).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + Math.max(0.5, Y(acc) - Y(acc + v)).toFixed(1) + '" fill="var(--' + colores[e.clave] + ')"/>');
        acc += v;
      });
      var lbl = m.total_s === null || m.total_s === undefined ? L.n0(acc) + (m.recuperado ? " ↻" : " *") : L.n0(acc);
      o.push('<text class="valor" x="' + cx.toFixed(1) + '" y="' + (Y(acc) - 5).toFixed(1) + '" text-anchor="middle">' + lbl + "</text>" +
             '<text x="' + cx.toFixed(1) + '" y="' + (H - 9) + '" text-anchor="middle">' + L.mesTxt(m.mes) + "</text>");
    });
    o.push('<line class="lim" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(D.limites.limite_s).toFixed(1) + '" y2="' + Y(D.limites.limite_s).toFixed(1) + '"/>' +
           '<text class="lim-t" x="' + (W - mr + 6) + '" y="' + (Y(D.limites.limite_s) + 4).toFixed(1) + '">límite ' + D.limites.limite_s + " s</text>" +
           '<line class="base" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + (H - mb) + '" y2="' + (H - mb) + '"/></svg>');
    return o.join("");
  }

  // PSI por variable de un mes: barras horizontales de mayor a menor, con las líneas de los umbrales (refs, el último
  // es el que pinta la barra)
  function barrasPsi(lista, refs, mes) {
    var W = 600, fila = 16, ml = 190, mr = 50, mt = 18, mb = 18, H = mt + mb + fila * lista.length;
    var top = Math.max.apply(null, lista.map(function (x) { return x.psi; }).concat(refs.map(function (r) { return r.valor; }))) * 1.05;
    var X = function (v) { return escala(v, 0, top, ml, W - mr); };
    var o = ['<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="PSI por variable ' + L.mesTxt(mes) + '">'];
    lista.forEach(function (x, i) {
      var y = mt + i * fila, sobre = x.psi > refs[refs.length - 1].valor;
      o.push('<g data-tip="' + esc(L.mesTxt(mes) + " · " + x.variable + ": PSI " + L.nd(x.psi, 3)) + '">' +
             '<text x="' + (ml - 6) + '" y="' + (y + 12) + '" text-anchor="end">' + esc(x.variable) + "</text>" +
             '<rect x="' + ml + '" y="' + (y + 3) + '" width="' + Math.max(0.5, X(x.psi) - ml).toFixed(1) + '" height="' + (fila - 5) + '" fill="var(--' + (sobre ? "warning" : "s1") + ')"/>' +
             '<text x="' + (X(x.psi) + 4).toFixed(1) + '" y="' + (y + 12) + '">' + L.nd(x.psi, 2) + "</text></g>");
    });
    refs.forEach(function (r, i) {   // rótulos alternados arriba y abajo, para que no se pisen si quedan cerca
      o.push('<line class="ref" x1="' + X(r.valor).toFixed(1) + '" x2="' + X(r.valor).toFixed(1) + '" y1="' + (mt - 4) + '" y2="' + (H - mb + 4) + '"/>' +
             '<text class="ref-t" x="' + X(r.valor).toFixed(1) + '" y="' + (i % 2 ? H - 2 : mt - 6) + '" text-anchor="middle">' + esc(r.nombre) + "</text>");
    });
    o.push('<line class="base" x1="' + ml + '" x2="' + ml + '" y1="' + mt + '" y2="' + (H - mb) + '"/></svg>');
    return o.join("");
  }

  function curva(m, roles) {
    var W = 720, H = 260, ml = 56, mr = 16, mt = 12, mb = 36;
    var ss = roles.map(function (r) { return { r: r, e: m.estr[r] }; }).filter(function (x) { return x.e && x.e.retro && x.e.retro.curva; });
    if (!ss.length) return vacio("La curva no está disponible para este mes.");
    var xs = [], ys = [];
    ss.forEach(function (x) { xs = xs.concat(x.e.retro.curva.envios); ys = ys.concat(x.e.retro.curva.ganancia.map(function (g) { return g / 1e6; })); });
    var x1 = Math.max.apply(null, xs);
    var xt = ticks(0, x1, 5).filter(function (t) { return t <= x1; });
    var yt = ticks(Math.min(0, Math.min.apply(null, ys)), Math.max.apply(null, ys) * 1.05, 5);
    var X = function (v) { return escala(v, 0, x1, ml, W - mr); };
    var Y = function (v) { return escala(v, yt[0], yt[yt.length - 1], H - mb, mt); };
    var o = ['<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Curva de ganancia ' + L.mesTxt(m.mes) + '">'];
    yt.forEach(function (v) { o.push('<line class="grid" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '"/><text x="' + (ml - 6) + '" y="' + (Y(v) + 4).toFixed(1) + '" text-anchor="end">' + L.n0(v) + "</text>"); });
    xt.forEach(function (v) { o.push('<text x="' + X(v).toFixed(1) + '" y="' + (H - 20) + '" text-anchor="middle">' + L.n0(v) + "</text>"); });
    o.push('<text x="' + ((ml + W - mr) / 2) + '" y="' + (H - 4) + '" text-anchor="middle">envíos</text>');
    if (yt[0] < 0) o.push('<line class="base" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(0).toFixed(1) + '" y2="' + Y(0).toFixed(1) + '"/>');
    ss.forEach(function (x) {
      var c = COLOR[x.r], cv = x.e.retro.curva, rt = x.e.retro;
      o.push('<polyline fill="none" stroke="var(--' + c + ')" stroke-width="2" points="' + cv.envios.map(function (k, i) { return X(k).toFixed(1) + "," + Y(cv.ganancia[i] / 1e6).toFixed(1); }).join(" ") + '"/>');
      o.push('<g data-tip="' + esc(EST[x.r].corto + ": corte en " + L.n0(x.e.envios) + " envíos, " + L.mill(rt.ganancia)) + '"><circle class="pt" cx="' + X(x.e.envios).toFixed(1) + '" cy="' + Y(rt.ganancia / 1e6).toFixed(1) + '" r="5" fill="var(--' + c + ')"/><circle cx="' + X(x.e.envios).toFixed(1) + '" cy="' + Y(rt.ganancia / 1e6).toFixed(1) + '" r="12" fill="transparent"/></g>');
      o.push('<g data-tip="' + esc(EST[x.r].corto + ": máximo ex post " + L.mill(rt.max_ex_post) + " en " + L.n0(rt.k_max) + " envíos (referencia)") + '"><circle cx="' + X(rt.k_max).toFixed(1) + '" cy="' + Y(rt.max_ex_post / 1e6).toFixed(1) + '" r="5" fill="none" stroke="var(--' + c + ')" stroke-width="2"/><circle cx="' + X(rt.k_max).toFixed(1) + '" cy="' + Y(rt.max_ex_post / 1e6).toFixed(1) + '" r="12" fill="transparent"/></g>');
    });
    o.push('<line class="base" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + (H - mb) + '" y2="' + (H - mb) + '"/></svg>');
    return leyenda(ss.map(function (x) { return { nombre: EST[x.r].corto, color: COLOR[x.r] }; })) + o.join("");
  }

  function perfil(m, roles) {
    var Q = ["0.01", "0.1", "0.25", "0.5", "0.75", "0.9", "0.99", "0.999"];
    var W = 720, H = 220, ml = 62, mr = 84, mt = 12, mb = 28;
    var vals = [];
    roles.forEach(function (r) { var e = m.estr[r]; if (e) Q.forEach(function (q) { if (e.q[q] > 0) vals.push(e.q[q]); }); });
    if (!vals.length) return vacio("Distribución no disponible.");
    var lo = Math.floor(Math.log10(Math.min.apply(null, vals))), hi = Math.ceil(Math.log10(Math.max.apply(null, vals)));
    var X = function (i) { return ml + (i + 0.5) * (W - ml - mr) / Q.length; };
    var Y = function (v) { return escala(Math.log10(v), lo, hi, H - mb, mt); };
    var o = ['<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Cuantiles del score">'];
    for (var k = lo; k <= hi; k++) o.push('<line class="grid" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(Math.pow(10, k)).toFixed(1) + '" y2="' + Y(Math.pow(10, k)).toFixed(1) + '"/><text x="' + (ml - 6) + '" y="' + (Y(Math.pow(10, k)) + 4).toFixed(1) + '" text-anchor="end">' + L.nd(Math.pow(10, k), Math.max(0, -k)) + "</text>");
    Q.forEach(function (q, i) { o.push('<text x="' + X(i).toFixed(1) + '" y="' + (H - 9) + '" text-anchor="middle">p' + L.nd(100 * q, q === "0.999" ? 1 : 0) + "</text>"); });
    roles.forEach(function (r) {
      var e = m.estr[r]; if (!e) return;
      o.push('<polyline fill="none" stroke="var(--' + COLOR[r] + ')" stroke-width="2" points="' + Q.map(function (q, i) { return X(i).toFixed(1) + "," + Y(e.q[q]).toFixed(1); }).join(" ") + '"/>');
      Q.forEach(function (q, i) { o.push('<g data-tip="' + esc(EST[r].corto + " · p" + L.nd(100 * q, q === "0.999" ? 1 : 0) + ": " + L.nd(e.q[q], 4)) + '"><circle class="pt" cx="' + X(i).toFixed(1) + '" cy="' + Y(e.q[q]).toFixed(1) + '" r="4" fill="var(--' + COLOR[r] + ')"/><circle cx="' + X(i).toFixed(1) + '" cy="' + Y(e.q[q]).toFixed(1) + '" r="11" fill="transparent"/></g>'); });
    });
    o.push('<line class="base" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + (H - mb) + '" y2="' + (H - mb) + '"/></svg>');
    return leyenda(roles.filter(function (r) { return m.estr[r]; }).map(function (r) { return { nombre: EST[r].corto + " · " + EST[r].score, color: COLOR[r] }; })) + o.join("");
  }

  // ---------------------------------------------------------------- piezas comunes
  function cabecera() {
    var cat = D ? D.catalogo : null;
    var enlace = document.body.getAttribute("data-tablero");
    var sub = D ? "Ejecución <code>" + esc(D.ejecucion) + "</code> · " + (VIVO ? "reporte generado " : "copia del ") + esc(D.generado) +
                  (!VIVO && enlace ? ' · <a href="' + esc(enlace) + '">tablero en vivo</a>' : "")
                : MOTIVO ? "reporte no disponible" : "cargando el reporte…";
    var lado = VIVO ? '<span class="ctl"><label class="ctl"><span class="sub">Entorno</span><select data-ctl="entorno">' +
        ENTORNOS.map(function (e) { return "<option" + (e === S.entorno ? " selected" : "") + ">" + esc(e) + "</option>"; }).join("") +
        '</select></label><span id="marca" class="marca ' + MARCA.clase + '">' + esc(MARCA.texto) + "</span></span>"
      : '<span class="chip" title="El archivo trae sus datos: no se conecta a ningún servidor">copia guardada, sin conexión</span>';
    var cab = '<header class="cab"><div><h1>Seguimiento del pipeline · competencia 02</h1><div class="sub">' + sub + "</div></div>" + lado + "</header>" + (VIVO ? franja() : "");
    if (!cat) return cab;
    var filas = cat.estrategias.map(function (e) {
      return [td(esc(e.nombre)), td("<code>" + esc(e.id || "—") + "</code>"), td('<span title="' + esc(e.score_largo || e.score) + '">' + esc(e.score) + "</span>"), td(e.fraccion ? L.nd(100 * e.fraccion, 3) + " %" : "—", true), td(String(e.modelos.length), true),
              td('<details class="mas"><summary>sha256</summary>' + e.modelos.map(function (x) { return "<code>" + esc(x.semilla) + "·" + esc(x.sha12) + "</code>"; }).join(" ") + "</details>")];
    });
    return cab + '<div class="chips-cat"><span class="chip" title="Catálogo de modelos y cortes de esta ejecución">catálogo <b>' + esc(cat.nombre || "—") + "</b> · " + esc(cat.sha12 || "") + '</span><span class="chip" title="Tratamiento de variables rotas con el que se entrenaron los modelos del catálogo">variables rotas: <b>' + esc(cat.tratamiento_nombre || "ninguno") + "</b></span></div>" +
      '<details class="mas"><summary>Estrategias y modelos del catálogo</summary>' + tabla(["Estrategia", "Id", "Score", "Corte", "Modelos", ""], filas) + "</details>" +
      ((cat.cambios_score || []).length ? '<div class="banda"><b>Cambió el significado del score</b> (otro catálogo): ' + cat.cambios_score.map(function (c) { return esc(String(c.mes)) + " · " + esc(EST[c.rol] ? EST[c.rol].corto : c.rol) + ": " + esc(c.antes) + " → " + esc(c.despues); }).join("; ") + ". La columna <code>probabilidad</code> de la salida es el score de la recomendación de cada mes.</div>" : "") +
      '<div class="banda"><b>⚠ Importes de ganancia:</b> ' + L.n0(D.importes.premio) + " por BAJA+2 enviado y " + L.n0(D.importes.costo) + " por envío (" + esc(D.importes.fuente) + "). Confirmación para C02 pendiente.</div>";
  }
  // Franja de estado del tablero en vivo: último mes publicado, corrida en curso contra 15 min y último respaldo.
  function franja() {
    if (!E) return "";
    var c = L.corridaEnCurso(E.corridas), r = L.ultimoRespaldo(E.respaldos);
    var pct = c ? Math.min(100, 100 * c.duracion_s / E.limite_s) : 0;
    return '<div class="franja"><span>Último mes publicado: <b>' + (E.publicado ? L.mesTxt(E.publicado) : "—") + "</b></span>" +
      "<span>Corrida en curso: " + (c ? "<b>" + L.mesTxt(c.mes) + "</b> · " + seg(c.duracion_s) + ' de 15 min <span class="barra mini"><span class="' + (c.duracion_s > E.limite_s ? "mal" : "") + '" style="width:' + pct.toFixed(1) + '%"></span></span>' : "<b>ninguna</b>") + "</span>" +
      "<span" + (r && r.fallo ? ' class="mal"' : "") + ">Último respaldo: <b>" + (r ? L.mesTxt(r.mes) + " · " + (r.fallo ? "FALLÓ" : esc(r.estado)) : "—") + "</b></span></div>";
  }
  function pestañas() {
    var t = { corridas: "Corridas", negocio: "Negocio", modelo: "Modelo y datos", operacion: "Operación", avisos: "Avisos" };
    return '<nav class="tabs" role="tablist">' + L.VISTAS.filter(function (v) { return VIVO || L.VISTAS_EN_VIVO.indexOf(v) < 0; }).map(function (v) {
      return '<button role="tab" data-accion="vista" data-valor="' + v + '" aria-selected="' + (S.v === v) + '">' + t[v] + "</button>";
    }).join("") + "</nav>";
  }
  function filtros(meses) {
    var chips = D.meses.map(function (m) {
      var on = S.meses === null || S.meses.indexOf(m.mes) >= 0;
      return '<button class="toggle" data-accion="mes" data-valor="' + m.mes + '" aria-pressed="' + on + '" title="target ' + esc(ETQ_T[m.target.estado] || m.target.estado) + '">' + L.mesTxt(m.mes) + " " + (ETQ_T[m.target.estado] || "").split(" ")[0] + "</button>";
    }).join("");
    var cortos = D.catalogo.estrategias.map(function (e) { return e.corto; });
    var estr = ["ambas"].concat(cortos).map(function (e) { return '<button class="toggle" data-accion="estrategia" data-valor="' + esc(e) + '" aria-pressed="' + (S.e === e) + '">' + esc(e === "ambas" && cortos.length > 2 ? "todas" : e) + "</button>"; }).join("");
    var tg = ["todos", "completa", "parcial", "pendiente"].map(function (t) { return '<option value="' + t + '"' + (S.t === t ? " selected" : "") + ">" + (t === "todos" ? "todos" : ETQ_T[t]) + "</option>"; }).join("");
    return '<div class="filtros"><div class="grupo"><span class="et">Meses</span>' + chips +
      '<button class="boton" data-accion="todos">todos</button><button class="boton" data-accion="ninguno">ninguno</button></div>' +
      '<div class="grupo"><span class="et">Estrategia</span>' + estr + "</div>" +
      '<div class="grupo"><span class="et">Target</span><select data-ctl="target">' + tg + "</select>" + ayuda("Estado de las etiquetas del mes <i>t</i>: completa con <i>t</i>+1 y <i>t</i>+2 recibidos; parcial con sólo <i>t</i>+1; pendiente sin ninguno. Ganancia y BAJA+2 sólo existen con target completo.") + "</div>" +
      '<button class="boton" data-accion="reset">↺ Restablecer filtros</button><span class="resumen-sel">' + meses.length + " de " + D.meses.length + " meses</span></div>";
  }
  // Coincidencia de la recomendada con cada alternativa: la primera en m.coincidencia (una sola serie, sin leyenda, con
  // dos estrategias) y las extra en m.coincidencias_extra, por clave (n-estrategias).
  function seriesCoincidencia(meses, dK) {
    return L.claves(D).slice(1).map(function (k, i) {
      var c = function (m) { return i === 0 ? m.coincidencia : (m.coincidencias_extra || {})[k]; };
      var sola = L.claves(D).length === 2;
      return { nombre: sola ? dK.nombre : EST[REC].corto + " – " + EST[k].corto, corto: "", color: sola ? "s1" : COLOR[k],
               pts: L.serieSimple(meses, function (m) { return c(m) ? dK.f(c(m)) : null; }) };
    });
  }
  function rolesDeVista() { return L.rolesDe(S.e, D); }
  function chipsAlertas(meses) {
    var con = meses.filter(function (m) { return m.calidad === "con_alertas"; });
    if (!con.length) return "";
    return '<div class="banda">⚠ <b>Alertas de datos:</b> ' + con.map(function (m) {
      var det = m.deteccion ? m.deteccion.detectadas.length : null;
      var cero = (m.alertas.filter(function (a) { return a.regla === "observados_en_cero"; })[0] || { variables: [] }).variables.length;
      return '<span class="chip">' + L.mesTxt(m.mes) + " · " + cero + " columnas en 0" + (det === null ? "" : " (" + det + " inesperadas)") + "</span>";
    }).join(" ") + ' <span class="sub">' + (meses.some(function (m) { return tratadas(m).length; }) ? "Variables rotas: último valor sano del cliente antes de lags y deltas (la historia guarda el dato crudo); el resto de las alertas conserva el dato." : "Se conserva el dato recibido.") + "</span> " + (S.v !== "modelo" ? '<button class="boton" data-accion="vista" data-valor="modelo">ver detalle</button>' : "") + "</div>";
  }

  // Estrategias que se entrenan en la corrida (reajuste-mensual). `bandaNoDisponibles`: los meses en que no estuvieron,
  // con el motivo. `panelEntrenadas`: la tabla completa (ventana, semillas y tiempo cuando estuvieron).
  function bandaNoDisponibles(meses) {
    var no = L.entrenadasEnLaCorrida(meses).filter(function (x) { return !x.disponible && !x.sustituta; });   // el recomendado: bandaSustituta
    if (!no.length) return "";
    return '<div class="banda"><b>Estrategia no disponible:</b> ' + no.map(function (x) {
      return '<span class="chip">' + L.mesTxt(x.mes) + " · " + esc(EST[x.clave] ? EST[x.clave].corto : x.clave) + "</span> " + esc(x.motivo);
    }).join("; ") + ' <span class="sub">Se entrena en la corrida y ese mes no terminó: sin puntajes ni envíos (no cuenta como 0). La salida, que es la de la recomendada, no cambia.</span></div>';
  }
  // Reajuste recomendado (todos-los-meses): los meses en que la salida salió de la sustituta, con el motivo. En las
  // series de la recomendada, esos meses llevan un anillo (lineas, `p.sustituta`).
  function bandaSustituta(meses) {
    var s = L.salidaDeSustituta(meses);
    if (!s.length) return "";
    return '<div class="banda"><b>Salida de la sustituta:</b> ' + s.map(function (x) {
      return '<span class="chip">' + L.mesTxt(x.mes) + " · <code>" + esc(x.sustituta) + "</code></span> " + esc(x.motivo);
    }).join("; ") + ' <span class="sub">La recomendación es el reentrenamiento; esos meses no terminó dentro del plazo o falló, y la salida fue la del binario estático (la sustituta). En las series de la recomendada, el anillo marca esos meses.</span></div>';
  }
  function panelEntrenadas(meses) {
    var filas = L.entrenadasEnLaCorrida(meses);
    if (!filas.length) return "";
    return '<div class="panel" style="margin-top:12px"><div class="t"><h2>Estrategias que se entrenan en la corrida</h2>' +
      ayuda("El reajuste reentrena cada mes el binario del catálogo con los últimos meses que ya tienen clase (hasta dos meses antes del que se procesa), dentro de un plazo. Si no termina o falla, ese mes no está disponible; la salida es siempre la de la recomendada.") + "</div>" +
      tabla(["Mes", "Estrategia", "Estado", "Meses de entrenamiento", "Semillas", "Tiempo", "Salida", "Motivo"], filas.map(function (x) {
        var nombre = td(esc(EST[x.clave] ? EST[x.clave].corto : x.clave));
        var salida = x.salida ? td("del reajuste" + (x.jaccard === null || x.jaccard === undefined ? "" : " (Jaccard con la sustituta " + L.nd(x.jaccard, 3) + ")")) :
          x.sustituta ? td("de la sustituta <code>" + esc(x.sustituta) + "</code>") : tdp("—");
        return x.disponible ?
          [td(L.mesTxt(x.mes)), nombre, td("disponible"), td(L.mesTxt(x.ventana[0]) + " a " + L.mesTxt(x.ventana[x.ventana.length - 1]) + " (" + x.ventana.length + ")"), td(L.n0(x.semillas), true), td(seg(x.segundos), true), salida, td("")] :
          [td(L.mesTxt(x.mes)), nombre, td('<span class="chip pendiente">no disponible</span>'), tdp("—"), tdp("—"), tdp("—"), salida, td(esc(x.motivo))];
      })) + "</div>";
  }

  // ---------------------------------------------------------------- Negocio
  function vistaNegocio(meses, roles) {
    var sinT = meses.filter(function (m) { return !L.conTarget(m); });
    var o = [chipsAlertas(meses), bandaNoDisponibles(meses), bandaSustituta(meses)];
    // meses que suma cada estrategia: todos, salvo aquellos en que no estuvo disponible
    var nM = function (a) {
      var sust = a.noDisponible.filter(function (m) { return a.motivos[m]; }).length;   // todos-los-meses
      return (meses.length - a.noDisponible.length) + " meses" + (a.noDisponible.length ? ", no disponible en " + a.noDisponible.length : "") +
        (sust ? " (" + sust + ": " + L.SUSTITUYE + ")" : "");
    };
    if (sinT.length) o.push('<div class="banda">Sin target completo: ' + sinT.map(chipT).join(" ") + ' <span class="sub">ganancia y BAJA+2 pendientes en esos meses; no se cuentan como 0</span></div>');
    var ag = {}; roles.forEach(function (r) { ag[r] = L.agregarNegocio(meses, r, D.importes); });
    function card(titulo, ayudaTxt, fn) {
      return '<div class="card"><div class="t"><span>' + titulo + "</span>" + ayuda(ayudaTxt) + '</div><div class="kpi">' + roles.map(function (r) {
        var x = fn(ag[r]);
        return '<div><b class="' + (x.p ? "p" : "") + '">' + x.v + '</b><small><i style="background:var(--' + COLOR[r] + ')"></i>' + esc(EST[r].corto) + (x.s ? " · " + x.s : "") + "</small></div>";
      }).join("") + "</div></div>";
    }
    var nC = function (a) { return a.completos.length; };
    o.push('<div class="tarjetas">' +
      card("Envíos", "Suma de los envíos de los meses seleccionados (métrica aditiva).", function (a) { return { v: L.n0(a.envios), s: nM(a) }; }) +
      card("BAJA+2 capturadas", "Suma de BAJA+2 enviados en los meses con target completo. Los meses sin target no suman.", function (a) { return a.baja2 === null ? { v: "pendiente", p: 1, s: "sin meses con target" } : { v: L.n0(a.baja2), s: nC(a) + " de " + meses.length + " meses" }; }) +
      card("Ganancia acumulada", "Suma de las ganancias de cada campaña mensual con target completo: 1.100.000 × BAJA+2 − 27.500 × envíos. Importes de C01, pendientes de confirmación para C02.", function (a) { return a.ganancia === null ? { v: "pendiente", p: 1, s: "sin meses con target" } : { v: L.mill(a.ganancia), s: "suma de " + nC(a) + (nC(a) === 1 ? " campaña" : " campañas") }; }) +
      card("Costo de los envíos", "27.500 × envíos de los meses seleccionados (no requiere target).", function (a) { return { v: L.mill(a.costo), s: nM(a) }; }) + "</div>");
    // evolución
    var def = L.MET_NEGOCIO[U.metNeg];
    var series = roles.map(function (r) { return { nombre: EST[r].nombre, corto: EST[r].corto, color: COLOR[r], pts: L.serie(meses, r, def, D.importes) }; });
    var ayEv = U.metNeg === "auc" ? "AUC de BAJA+2 de cada mes, con la etiqueta reconstruida. No se promedia entre meses." :
      def.target ? "Requiere target completo; los meses sin target se marcan como huecos." : "No requiere target.";
    var dif = roles.length === 2 ? esc(EST[roles[0]].corto + " − " + EST[roles[1]].corto) : "";
    var filas = meses.map(function (m) {
      var f = [td(L.mesTxt(m.mes))];
      var vs = roles.map(function (r) { var p = L.serie([m], r, def, D.importes)[0]; f.push(p.valor === null ? tdp(pendTxt(p)) : td(fmtv(p.valor, def.dec, def.unidad), true)); return p.valor; });
      if (roles.length === 2) f.push(vs[0] === null || vs[1] === null ? tdp("—") : td(fmtv(vs[0] - vs[1], def.dec, def.unidad), true));
      return f;
    });
    o.push('<div class="grid g2"><div class="panel"><div class="t"><h2>Evolución mensual</h2><div class="ctl">' + sel("metNeg", L.MET_NEGOCIO, U.metNeg, "Métrica") + ayuda(ayEv) + "</div></div>" +
      lineas({ titulo: def.nombre, x: meses.map(function (m) { return m.mes; }), series: series, dec: def.dec, unidad: def.unidad, decEje: def.dec > 2 ? 2 : def.dec === 2 ? 1 : 0 }) +
      '<details class="mas"><summary>Tabla' + (dif ? " y diferencia " + dif : "") + "</summary>" + tabla(["Mes"].concat(roles.map(function (r) { return esc(EST[r].corto); })).concat(dif ? [dif] : []), filas) + "</details></div>");
    // curva
    var comp = meses.filter(L.conTarget);
    var mc = comp.filter(function (m) { return m.mes === S.c; })[0] || comp[comp.length - 1];
    o.push('<div class="panel"><div class="t"><h2>Curva de ganancia</h2><div class="ctl">' +
      (comp.length ? '<label class="ctl"><span class="sub">Mes</span><select data-ctl="curva">' + comp.map(function (m) { return '<option value="' + m.mes + '"' + (m === mc ? " selected" : "") + ">" + L.mesTxt(m.mes) + "</option>"; }).join("") + "</select></label>" : "") +
      ayuda("Ganancia (M) según la cantidad de envíos, ordenando por score. Punto lleno: corte aplicado. Círculo: máximo ex post, que usa la etiqueta conocida: es referencia, no criterio.") + "</div></div>" +
      (mc ? curva(mc, roles) : vacio("No hay meses con target completo en la selección.")) + "</div></div>");
    // etiquetas
    o.push('<div class="panel" style="margin-top:12px"><div class="t"><h2>Disponibilidad de etiquetas</h2>' + ayuda("La etiqueta del mes <i>t</i> se reconstruye con la presencia de cada cliente en <i>t</i>+1 y <i>t</i>+2 (regla versión 2). Monitoreo: no cambia modelos, cortes ni salidas.") + "</div>" +
      (meses.length ? meses.map(chipT).join(" ") + tabla(["Mes", "Estado", "Falta", "BAJA+2 del mes", "Ausentes en t+1 (provisional)"], meses.map(function (m) {
        var t = m.target;
        return [td(L.mesTxt(m.mes)), td('<span class="chip ' + t.estado + '">' + (ETQ_T[t.estado] || t.estado) + "</span>"), td(t.falta.map(L.mesTxt).join(", ") || "—"),
                t.clases ? td(L.n0(t.clases["BAJA+2"]), true) : tdp(t.estado === "completa" ? "no disponible" : "pendiente"),
                t.provisional_ausentes_t1 !== undefined ? td(L.n0(t.provisional_ausentes_t1), true) : tdp("—")];
      })) : vacio("Sin meses seleccionados.")) + "</div>");
    o.push("<!--en vivo-->" + bloqueMediciones());   // desde acá, lo que sale del registro (E)
    return o.join("");
  }

  // ---------------------------------------------------------------- Modelo y datos
  function vistaModelo(meses, roles) {
    var x = meses.map(function (m) { return m.mes; });
    var o = [];
    var con = meses.filter(function (m) { return m.calidad === "con_alertas"; });
    if (con.length) {
      o.push('<div class="alerta-lista">' + con.map(function (m) {
        return '<details class="alerta"><summary><b>⚠ ' + L.mesTxt(m.mes) + "</b> · " + m.alertas.map(function (a) { return esc(a.nombre) + " (" + (a.variables.length || 1) + ")"; }).join(" · ") + " · " + textoDato(m) + "</summary>" +
          m.alertas.map(function (a) { return '<div class="sub"><b>' + esc(a.nombre) + ":</b> " + a.variables.map(function (v) { return "<code>" + esc(v) + "</code>"; }).join(", ") + "</div>"; }).join("") +
          (m.deteccion && m.deteccion.detectadas.length ? '<div class="sub">E (valores distintos de 0 esperados): ' + L.n0(Math.min.apply(null, m.deteccion.detectadas.map(function (d) { return d.E; }))) + "–" + L.n0(Math.max.apply(null, m.deteccion.detectadas.map(function (d) { return d.E; }))) + ", referencia " + L.mesTxt(m.deteccion.detectadas[0].ref) + "</div>" : "") +
          (tratadas(m).length ? '<div class="sub">Tratamiento del catálogo <code>' + esc(D.catalogo.nombre) + "</code>: las variables rotas toman el último valor sano del cliente (hasta dos observaciones previas) antes de calcular lags y deltas; la historia guarda el dato crudo (C02, docs/PLAN_PRUEBAS.md § 23–24). Las demás alertas no cambian el dato." + (m.tratamiento.degradado ? " Mes degradado: más variables rotas que el máximo de 2019; misma estrategia." + respaldo(m) : "") + (m.tratamiento.regimen.length ? " Cambio de régimen (3 meses seguidos, quedan faltantes): " + m.tratamiento.regimen.map(function (v) { return "<code>" + esc(v) + "</code>"; }).join(", ") + "." : "") + "</div>"
            : '<div class="sub">Las features, el score y la selección usan el dato recibido' + (m.tratamiento ? " (catálogo sin tratamiento)." : " (E06: ningún tratamiento cumplió el criterio).") + "</div>") + "</details>";
      }).join("") + "</div>");
    }
    // Cierres de trimestre con la limpieza del catálogo (limpieza-de-datos-rotos): el salto que llegó y el tratado
    var cierres = meses.filter(function (m) { return m.salto_cierre; });
    if (cierres.length) {
      o.push('<details class="mas"><summary>Saltos de cierre de trimestre (' + cierres.length + " meses)</summary>" +
        '<div class="sub">En los meses 03, 06, 09 y 12 estas columnas toman el valor del cliente en el mes anterior (regla de 2019, PLAN_PRUEBAS § 29). Si el salto que llega deja de existir, la regla ya no hace falta.</div>' +
        tabla(["Mes", "Columna", "Media que llegó", "Media tratada", "Media del mes anterior"], [].concat.apply([], cierres.map(function (m) {
          return Object.keys(m.salto_cierre).map(function (c) { var s = m.salto_cierre[c]; return [td(L.mesTxt(m.mes)), td("<code>" + esc(c) + "</code>"), td(L.nd(s.media_llego, 2), true), td(L.nd(s.media_tratada, 2), true), td(L.nd(s.media_mes_anterior, 2), true)]; });
        }))) + "</details>");
    }
    // scores
    var dS = L.MET_SCORE[U.metScore];
    var logOk = U.escala === "log" && !dS.entero;
    o.push('<div class="grid g2"><div class="panel"><div class="t"><h2>Scores</h2><div class="ctl">' + sel("metScore", L.MET_SCORE, U.metScore, "Estadístico") +
      '<button class="toggle" data-accion="escala" aria-pressed="' + logOk + '">log</button>' +
      ayuda(D.catalogo.estrategias.map(function (e) { return esc(e.corto.charAt(0).toUpperCase() + e.corto.slice(1)) + ": " + esc(e.objetivo); }).join(". ") + ". Estiman eventos distintos: comparar la evolución de cada uno, no sus niveles.") + "</div></div>" +
      '<div class="leyenda">' + roles.map(function (r) { return '<span class="chip"><i style="background:var(--' + COLOR[r] + ');width:8px;height:8px;border-radius:2px;display:inline-block"></i>' + esc(EST[r].corto) + " = " + esc(EST[r].score) + "</span>"; }).join(" ") + "</div>" +
      lineas({ titulo: dS.nombre, x: x, log: logOk, series: roles.map(function (r) { return { nombre: EST[r].corto, corto: EST[r].corto, color: COLOR[r], pts: L.serieScore(meses, r, U.metScore) }; }), dec: dS.entero ? 0 : 4, decEje: dS.entero ? 0 : 3, fmtEje: logOk ? function (v) { return L.nd(v, Math.max(0, -Math.round(Math.log10(v)))); } : null }) + "</div>");
    var md = meses.filter(function (m) { return m.mes === U.mesDist; })[0] || meses[meses.length - 1];
    o.push('<div class="panel"><div class="t"><h2>Distribución del mes</h2><div class="ctl">' + (meses.length ? '<label class="ctl"><span class="sub">Mes</span><select data-ctl="mesDist">' + meses.map(function (m) { return '<option value="' + m.mes + '"' + (m === md ? " selected" : "") + ">" + L.mesTxt(m.mes) + "</option>"; }).join("") + "</select></label>" : "") + ayuda("Cuantiles del score en escala logarítmica.") + "</div></div>" + (md ? perfil(md, roles) : vacio("Sin meses seleccionados.")) + "</div></div>");
    // calidad de datos (graficos-de-calidad): la grilla variable × mes, ceros y faltantes de una variable y del dataset
    // entero, señales por mes, PSI por variable y deriva de las más importantes
    var up = D.limites.umbral_psi;
    var apv = L.alertasPorVariable(meses);
    var conAl = Object.keys(apv).sort();
    var v = U.variable && D.variables.indexOf(U.variable) >= 0 ? U.variable : (conAl[0] || D.variables[0]);
    o.push(panelGrilla(meses, up, v));
    var MV = { ceros: { nombre: "% en 0 (entre observados)" }, nulos: { nombre: "% faltantes" } };
    var ptsV = meses.map(function (m) { var val = U.metVar === "ceros" ? L.pctCeros(m, v) : L.pctNulos(m, v); return { mes: m.mes, valor: val, estado: val === null ? "no_disponible" : "ok" }; });
    o.push('<div class="grid g2"><div class="panel"><div class="t"><h2>Ceros y faltantes por variable</h2><div class="ctl"><label class="ctl"><span class="sub">Variable</span><select data-ctl="variable">' +
      D.variables.map(function (vv) { return '<option value="' + esc(vv) + '"' + (vv === v ? " selected" : "") + ">" + esc(vv) + (apv[vv] ? " ⚠" : "") + "</option>"; }).join("") + "</select></label>" +
      sel("metVar", MV, U.metVar, "Medida") + ayuda("% en 0: celdas iguales a 0 sobre las observadas (no nulas). Los meses procesados antes de registrar los ceros figuran como no disponibles. Tocar una fila de la grilla elige la variable.") + "</div></div>" +
      lineas({ titulo: MV[U.metVar].nombre + " · " + v, x: x, series: [{ nombre: v, corto: "", color: "s1", pts: ptsV }], dec: 2, unidad: " %", decEje: 0 }) + "</div>" +
      panelDataset(meses) + "</div>");
    o.push('<div class="grid g2">' + panelSenales(meses, up) + panelPsi(meses, up) + "</div>");
    // deriva de las importantes y clientes
    var dC = L.MET_CLIENTES[U.metCli];
    o.push('<div class="grid g2">' + panelDerivaImportantes(meses, up) + '<div class="panel"><div class="t"><h2>Clientes e historia</h2><div class="ctl">' + sel("metCli", L.MET_CLIENTES, U.metCli, "Métrica") + ayuda("Cliente nuevo: sin observación previa (lags y deltas vacíos). Lag por fila ≠ calendario: le falta algún mes intermedio; los lags usan la observación previa, como en el entrenamiento.") + "</div></div>" +
      lineas({ titulo: dC.nombre, x: x, series: [{ nombre: dC.nombre, corto: "", color: "s1", pts: L.serieSimple(meses, dC.f) }], dec: dC.dec, unidad: dC.unidad, decEje: dC.dec ? 1 : 0 }) + "</div></div>");
    // coincidencia y deriva
    var dK = L.MET_COINC[U.metCoinc];
    o.push('<div class="grid g2"><div class="panel"><div class="t"><h2>Coincidencia entre estrategias</h2><div class="ctl">' + sel("metCoinc", L.MET_COINC, U.metCoinc, "Métrica") + ayuda("Compara los clientes enviados por la recomendada y por cada alternativa en cada mes; no depende del filtro de estrategia. Jaccard = enviados por ambas / enviados por alguna.") + "</div></div>" +
      lineas({ titulo: dK.nombre, x: x, series: seriesCoincidencia(meses, dK), dec: dK.dec, decEje: dK.dec ? 2 : 0 }) + "</div>");
    var um = D.limites.umbral_deriva_pp;
    var defs = "<ul><li><b>Δ nulos</b>: mayor cambio absoluto, en puntos porcentuales, de la tasa de faltantes de una variable contra el mes procesado anterior; &gt; " + um + " pp activa la alerta cambio_tasa_nulos.</li>" +
      "<li><b>Δ ceros</b>: lo mismo con el % de ceros entre observados, sólo para variables con al menos " + L.n0(D.limites.min_observados_deriva) + " observados en los dos meses (desde que se registran los ceros).</li><li><b>Mediana</b>: cociente de la mediana del score contra el mes anterior (1 = sin cambio).</li>" +
      "<li><b>Columnas en 0 inesperadas</b>: regla cero_anomalo (E06).</li><li><b>PSI 2019</b>: índice de estabilidad de cada variable contra 201903–201906 (los meses de entrenamiento del catálogo), en 10 intervalos por cuantiles más uno de faltantes; el mayor del mes, su variable y cuántas pasan " + L.nd(D.limites.umbral_psi, 2) + ". «no disponible»: mes procesado antes de que la etapa calidad lo guardara.</li></ul>";
    o.push('<div class="panel"><div class="t"><h2>Indicadores de deriva</h2>' + ayuda(defs) + "</div>" + tabla(["Mes", "contra", "Δ nulos máx (pp)", "vars Δ nulos &gt; " + um + " pp", "Δ ceros máx (pp)", "vars Δ ceros &gt; " + um + " pp"].concat(L.claves(D).map(function (r) { return "mediana " + esc(EST[r].corto); })).concat(["en 0 inesperadas", "PSI 2019"]), meses.map(function (m) {
      var d = m.deriva || {};
      return [td(L.mesTxt(m.mes)), d.contra ? td(L.mesTxt(d.contra)) : tdp("—"),
              d.nulos ? td(L.nd(d.nulos.max_pp, 1) + (d.nulos.variable ? ' <span class="sub">' + esc(d.nulos.variable) + "</span>" : ""), true) : tdp("—"),
              d.nulos ? td(String(d.nulos.sobre_umbral.length), true) : tdp("—"),
              d.ceros ? td(L.nd(d.ceros.max_pp, 1) + (d.ceros.variable ? ' <span class="sub">' + esc(d.ceros.variable) + "</span>" : ""), true) : tdp(d.contra ? "no disponible" : "—"),
              d.ceros ? td(String(d.ceros.sobre_umbral.length), true) : tdp(d.contra ? "no disponible" : "—")].concat(
              L.claves(D).map(function (r) { return d.mediana_score && d.mediana_score[r] ? td(L.nd(d.mediana_score[r], 2) + "×", true) : tdp("—"); })).concat([
              m.deteccion ? td(String(m.deteccion.detectadas.length), true) : tdp("no evaluada"),
              m.psi && m.psi.variable ? td(L.nd(m.psi.max, 2) + ' <span class="sub">' + esc(m.psi.variable) + " · " + m.psi.sobre_umbral.length + " &gt; " + L.nd(D.limites.umbral_psi, 2) + "</span>", true) : tdp("no disponible")]);
    })) + '<details class="mas"><summary>Definiciones</summary>' + defs + "</details></div></div>");
    o.push('<!--en vivo--><div class="grid g2">' + bloqueCatalogo(meses) + bloqueImportancia() + "</div>");
    return o.join("");
  }

  // ---------------------------------------------------------------- Modelo y datos: calidad (graficos-de-calidad)
  // Grilla variable × mes: 2019 (la referencia del PSI) y los meses elegidos. Celda en rojo: rota (R) o cambio de
  // régimen (CR); amarilla: PSI sobre el umbral (P); gris: sin dato. Al pasar el cursor, ceros, faltantes, PSI y
  // decisión (title); al tocar una fila, la línea de esa variable. «solo con señales» esconde las demás.
  function panelGrilla(meses, umbral, elegida) {
    var g = L.grilla(D, meses, umbral);
    var con = g.filas.filter(function (f) { return f.senales > 0; });
    var filas = U.soloSenales ? con : g.filas;
    var cab = "<tr><th>Variable</th>" + g.columnas.map(function (c) { return "<th" + (c.ref ? ' class="ref"' : "") + ">" + L.mesTxt(c.mes) + "</th>"; }).join("") + "</tr>";
    var cuerpo = filas.map(function (f) {
      return '<tr data-accion="variable" data-valor="' + esc(f.variable) + '"' + (f.variable === elegida ? ' class="sel"' : "") + "><th>" + esc(f.variable) + "</th>" +
        f.celdas.map(function (c) { return '<td class="' + c.estado + '" title="' + esc(c.texto) + '">' + c.letra + "</td>"; }).join("") + "</tr>";
    }).join("");
    var ref = g.sinDato.filter(function (m) { return m < 202001; }), otros = g.sinDato.filter(function (m) { return m >= 202001; });
    var avisos = (ref.length ? "<div class=\"nota\">2019 sin dato en " + ref.length + " meses: el reporte del último mes no trae la historia de 2019 (versión anterior del pipeline).</div>" : "") +
      (otros.length ? '<div class="nota">Sin PSI por variable en ' + otros.map(L.mesTxt).join(", ") + ": reporte de una versión anterior; esas celdas figuran sin dato salvo las rotas, no sanas.</div>" : "");
    return '<div class="panel" style="margin-top:12px"><div class="t"><h2>Calidad de datos: variable × mes</h2><div class="ctl">' +
      '<button class="toggle" data-accion="soloSenales" aria-pressed="' + U.soloSenales + '">solo con señales</button>' +
      ayuda("Cada variable del esquema en cada mes, desde 2019. Rojo: rota (R, proporción de ceros o de faltantes fuera de su historia) o cambio de régimen (CR, rota 3 meses seguidos). Amarillo: PSI contra 201903–201906 mayor que " + L.nd(umbral, 2) + " (P). Gris: sin dato. 2019 es la referencia del PSI y no lo tiene. Al pasar el cursor, ceros, faltantes, PSI y decisión; al tocar una fila, su línea en «Ceros y faltantes por variable».") + "</div></div>" +
      leyenda([{ nombre: "R / CR: rota o cambio de régimen", cls: "c-rota" }, { nombre: "P: PSI > " + L.nd(umbral, 2), cls: "c-psi" }, { nombre: "· sin dato", cls: "c-sin" }, { nombre: "sana", cls: "c-sana" }]) +
      '<div class="sub">' + con.length + " de " + g.filas.length + " variables con alguna señal" + (U.soloSenales ? "; se muestran solo esas" : "") + "</div>" +
      (filas.length ? '<div class="grilla"><table><thead>' + cab + "</thead><tbody>" + cuerpo + "</tbody></table></div>" : vacio("Ninguna variable con señales en la selección.")) + avisos + "</div>";
  }
  // Ceros y faltantes del dataset entero por mes (2019 y los meses elegidos) y la tabla de columnas anómalas por mes
  function panelDataset(meses) {
    var d = L.datasetEntero(D, meses);
    var pts = function (k) { return d.map(function (r) { return { mes: r.mes, valor: r[k], estado: r[k] === null ? "no_disponible" : "ok" }; }); };
    var pct = function (v) { return v === null ? tdp("no disponible") : td(L.nd(v, 2) + " %", true); };
    return '<div class="panel"><div class="t"><h2>Ceros y faltantes del dataset entero</h2>' +
      ayuda("Todas las columnas del esquema juntas. Faltantes: celdas nulas sobre clientes × columnas. En 0: celdas iguales a 0 sobre las observadas (no nulas). 2019 sale de la historia que trae el reporte; los meses procesados, de sus conteos. La tabla cuenta las columnas de cada alerta de calidad del mes.") + "</div>" +
      lineas({ titulo: "Ceros y faltantes del dataset entero", x: d.map(function (r) { return r.mes; }), series: [
        { nombre: "% de celdas en 0 (entre observadas)", corto: "en 0", color: "s1", pts: pts("ceros") },
        { nombre: "% de celdas faltantes", corto: "faltantes", color: "s2", pts: pts("faltantes") }], dec: 2, unidad: " %", decEje: 0 }) +
      '<details class="mas"><summary>Columnas anómalas por mes</summary>' + tabla(["Mes", "Todos los observados en 0", "100 % nulas", "Constantes no nulas", "Cambio de tasa de nulos", "Celdas faltantes", "Columnas con faltantes", "% en 0", "% faltantes"],
        d.filter(function (r) { return r.tabla; }).map(function (r) {
          var t = r.tabla;
          return [td(L.mesTxt(r.mes)), td(L.n0(t.observados_en_cero), true), td(L.n0(t.columna_100_nula), true), td(L.n0(t.constante_no_nula), true),
                  td(L.n0(t.cambio_tasa_nulos), true), td(L.n0(t.celdas_faltantes), true), td(L.n0(t.columnas_con_faltantes), true), pct(r.ceros), pct(r.faltantes)];
        })) + "</details></div>";
  }
  // Cantidad de variables con cada señal por mes
  function panelSenales(meses, umbral) {
    var s = L.senalesPorMes(meses, umbral);
    var pts = function (k) { return s.map(function (r) { return { mes: r.mes, valor: r[k], estado: r[k] === null ? "no_disponible" : "ok" }; }); };
    return '<div class="panel"><div class="t"><h2>Variables con señales por mes</h2>' +
      ayuda("Cuántas variables están rotas (etapa calidad), cuántas tienen PSI mayor que " + L.nd(umbral, 2) + " contra 201903–201906 y cuántas cambiaron su tasa de nulos más de " + D.limites.umbral_deriva_pp + " pp contra el mes anterior (alerta cambio_tasa_nulos).") + "</div>" +
      lineas({ titulo: "Variables con señales por mes", x: s.map(function (r) { return r.mes; }), series: [
        // sin rótulos directos: los tres terminan cerca de 0 y se pisarían; alcanza la leyenda
        { nombre: "Rotas", corto: "", color: "s1", pts: pts("rotas") },
        { nombre: "PSI > " + L.nd(umbral, 2), corto: "", color: "s2", pts: pts("psi") },
        { nombre: "Cambio de tasa de nulos", corto: "", color: "s3", pts: pts("nulos") }], dec: 0, decEje: 0 }) + "</div>";
  }
  // PSI por variable de un mes (las 20 mayores), con selector de mes
  function panelPsi(meses, umbral) {
    var con = meses.filter(function (m) { return m.psi_var; });
    var m = con.filter(function (x) { return x.mes === U.mesPsi; })[0] || con[con.length - 1];
    var lista = L.topPsi(m, 20);
    return '<div class="panel"><div class="t"><h2>PSI por variable</h2><div class="ctl">' +
      (con.length ? '<label class="ctl"><span class="sub">Mes</span><select data-ctl="mesPsi">' + con.map(function (x) { return '<option value="' + x.mes + '"' + (x === m ? " selected" : "") + ">" + L.mesTxt(x.mes) + "</option>"; }).join("") + "</select></label>" : "") +
      ayuda("Las 20 variables de mayor PSI del mes contra 201903–201906 (los meses de entrenamiento del catálogo), en 10 intervalos por cuantiles más uno de faltantes. Convención: menos de 0,10 estable; más de " + L.nd(umbral, 2) + ", corrida (en amarillo).") + "</div></div>" +
      (lista && lista.length ? barrasPsi(lista, [{ valor: 0.1, nombre: "0,10" }, { valor: umbral, nombre: L.nd(umbral, 2) }], m.mes)
        : vacio("Ningún mes de la selección trae el PSI por variable (reportes de una versión anterior).")) + "</div>";
  }
  // Deriva de las 10 columnas más importantes de la recomendada, según el catálogo de cada mes
  function panelDerivaImportantes(meses, umbral) {
    var r = L.derivaImportantes(D, meses, 10);
    var t = "Deriva de las variables más importantes";
    var ay = ayuda("PSI de cada mes de las 10 columnas más importantes de la estrategia recomendada, según el catálogo con que se puntuó cada mes. La importancia es por variable del modelo (con lags y deltas): cada una se lleva a su columna del crudo sacando el sufijo y se suma su parte del gain, entre las 20 más importantes que guarda el reporte. Las que no tienen columna propia (razones, tendencias, eventos) no tienen PSI y se cuentan aparte.");
    if (!r.series.length) return panel(t, "", vacio(D.importancia && D.importancia.length ? "Ningún mes de la selección tiene la importancia de su catálogo." : "El reporte no trae la importancia de las variables."));
    var cambios = r.porMes.filter(function (x) { return x.cambio; });
    var fuera = {};
    r.porMes.forEach(function (x) { if (x.sha12) fuera[x.sha12] = x.sinColumna; });
    return '<div class="panel"><div class="t"><h2>' + t + "</h2>" + ay + "</div>" +
      lineas({ titulo: t, x: meses.map(function (m) { return m.mes; }), series: r.series.map(function (s, i) { return { nombre: s.columna, corto: "", color: color(i), pts: s.pts }; }),
               dec: 3, decEje: 2, refs: [{ valor: umbral, nombre: "PSI " + L.nd(umbral, 2) }] }) +
      (cambios.length ? '<div class="nota"><b>Cambio de catálogo</b> en ' + cambios.map(function (x) { return L.mesTxt(x.mes); }).join(", ") + ": desde ahí cambian las variables.</div>" : "") +
      '<div class="nota">Sin columna propia (sin PSI), entre las 20 más importantes: ' + Object.keys(fuera).map(function (h) { return fuera[h] + " (catálogo <code>" + esc(h) + "</code>)"; }).join(", ") + ".</div>" +
      '<details class="mas"><summary>Columnas de cada mes</summary>' + tabla(["Mes", "Catálogo", "Columnas, de la más importante a la menos"], r.porMes.map(function (x) {
        return [td(x.cambio ? "<b>" + L.mesTxt(x.mes) + "</b>" : L.mesTxt(x.mes)), td("<code>" + esc(x.sha12 || "—") + "</code>"), td(x.columnas.map(esc).join(", ") || "—")];
      })) + "</details></div>";
  }

  // ---------------------------------------------------------------- Operación
  function vistaOperacion(meses) {
    var lim = D.limites, r = L.resumenOperacion(meses, lim);
    var o = [];
    if (r.sobreLimite.length) o.push('<div class="banda crit">⚠ <b>Sobre el límite de ' + lim.limite_s + " s:</b> " + r.sobreLimite.map(L.mesTxt).join(", ") + "</div>");
    if (r.recuperados.length || r.rechazos) o.push('<div class="banda">↻ <b>Reintentos:</b> ' + (r.recuperados.length ? "recuperados " + r.recuperados.map(L.mesTxt).join(", ") + "; " : "") + r.rechazos + " intentos rechazados o fallidos</div>");
    o.push(chipsAlertas(meses));
    var est = r.tmax === null ? "" : r.tmax > lim.limite_s ? "⚠ sobre el límite" : "✓ dentro del límite";
    o.push('<div class="tarjetas"><div class="card"><div class="t">Meses completados</div><div class="kpi"><div><b>' + r.meses + "</b><small>de " + D.meses.length + " procesados</small></div></div></div>" +
      '<div class="card"><div class="t"><span>Tiempo máximo por mes</span>' + ayuda("Reloj del proceso mensual: desde la copia de la entrada hasta la salida y el reporte. El arranque del intérprete se mide aparte, en el ensayo secuencial.") + '</div><div class="kpi"><div><b>' + (r.tmax === null ? "—" : L.n0(r.tmax) + " s") + "</b><small>" + est + "</small></div></div></div>" +
      '<div class="card"><div class="t">Meses sobre ' + lim.limite_s + ' s</div><div class="kpi"><div><b>' + r.sobreLimite.length + "</b><small>de " + r.meses + " completados</small></div></div></div>" +
      '<div class="card"><div class="t">Intentos</div><div class="kpi"><div><b>' + r.intentos + "</b><small>" + r.recuperados.length + " recuperados · " + r.rechazos + " rechazados o fallidos</small></div></div></div></div>");
    var chipsE = D.etapas.map(function (e, i) { return '<button class="toggle" data-accion="etapa" data-valor="' + esc(e.clave) + '" aria-pressed="' + !U.ocultas[e.clave] + '"><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:var(--' + color(i) + ')"></i> ' + esc(e.nombre) + "</button>"; }).join(" ");
    o.push('<div class="panel" style="margin-top:12px"><div class="t"><h2>Tiempo por mes y por etapa</h2>' + ayuda("Barras: etapas seleccionadas. Línea roja: límite de la consigna (" + lim.limite_s + " s).") + "</div>" +
      '<div class="ctl">' + chipsE + "</div>" + leyenda([{ nombre: "límite de la consigna " + lim.limite_s + " s", cls: "linea-lim" }]) +
      barrasTiempo(meses) + (meses.some(function (m) { return m.total_s === null || m.total_s === undefined; }) ? '<div class="nota">↻ mes recuperado: suma de las etapas del intento que publicó; su tiempo total no se registró.</div>' : "") +
      '<details class="mas"><summary>Tabla de tiempos y estado</summary>' +
      tabla(["Mes", "Estado", "Intentos", "Rechazos", "Calidad"].concat(D.etapas.map(function (e) { return esc(e.nombre); })).concat(["Total (s)", "Respecto de los límites"]), meses.map(function (m) {
        var t = m.total_s;
        return [td(L.mesTxt(m.mes)), td(m.recuperado ? "↻ recuperado" : "completado"), td(esc((m.intentos || []).join(" → ") || "—")), td(String(m.rechazos), true), td(m.calidad === "con_alertas" ? "⚠ con alertas" : "sin alertas")]
          .concat(D.etapas.map(function (e) { var v = m.etapas[e.clave]; return v === null || v === undefined ? tdp("—") : td(L.nd(v, 1), true); }))
          .concat([t === null || t === undefined ? tdp("no disponible") : td(L.nd(t, 1), true), td(t === null || t === undefined ? "—" : t > lim.limite_s ? "⚠ sobre el límite" : "✓ dentro del límite")]);
      })) + "</details></div>");
    o.push(panelEntrenadas(meses));
    var dM = L.MET_MEMORIA[U.metMem];
    o.push('<div class="grid g2"><div class="panel"><div class="t"><h2>Memoria</h2><div class="ctl">' + sel("metMem", L.MET_MEMORIA, U.metMem, "Medida") + ayuda("Del proceso mensual, según el sistema operativo.") + "</div></div>" +
      lineas({ titulo: dM.nombre, x: meses.map(function (m) { return m.mes; }), series: [{ nombre: dM.nombre, corto: "", color: "s1", pts: L.serieSimple(meses, function (m) { return m.memoria ? m.memoria[U.metMem] : null; }) }], dec: 0, unidad: " MB" }) + "</div>");
    var uniq = function (f) { var s = {}; meses.forEach(function (m) { var v = f(m); s[v === null || v === undefined ? "no disponible" : v] = 1; }); return Object.keys(s).join(", ") || "—"; };
    var sw = function (k) { return uniq(function (m) { return m.versiones ? m.versiones[k] : null; }); };
    o.push('<div class="panel"><div class="t"><h2>Versiones</h2>' + ayuda("Valores distintos entre los meses seleccionados. «no disponible»: el mes no registró ese dato.") + "</div>" +
      tabla(["Componente", "Versión"], [[td("Catálogo"), td(esc((D.catalogo.nombre || "—") + " · " + uniq(function (m) { return m.catalogo_sha12; })))],
        [td("Política de incidentes"), td(esc(uniq(function (m) { return m.politica; })))], [td("Regla del target"), td(esc(uniq(function (m) { return m.regla_target; })))],
        [td("Python"), td(esc(sw("python")))], [td("LightGBM"), td(esc(sw("lightgbm")))], [td("DuckDB"), td(esc(sw("duckdb")))], [td("numpy / pandas"), td(esc(sw("numpy") + " / " + sw("pandas")))]]) +
      '<details class="mas"><summary>Modelos (semilla · sha256)</summary>' + D.catalogo.estrategias.map(function (e) { return '<div class="sub"><b>' + esc(e.corto) + ":</b> " + e.modelos.map(function (x) { return "<code>" + esc(x.semilla) + "·" + esc(x.sha12) + "</code>"; }).join(" ") + "</div>"; }).join("") + "</details></div></div>");
    o.push('<!--en vivo--><div class="grid g2">' + bloqueCorridasMes() + bloqueRespaldos() + "</div>");
    return o.join("");
  }

  // ---------------------------------------------------------------- en vivo (E): bloques en las vistas de meses
  // Sin E (el reporte guardado), cada bloque lo dice: el dato existe, pero solo en el registro.
  function panel(titulo, ayudaTxt, cuerpo) {
    return '<div class="panel"><div class="t"><h2>' + titulo + "</h2>" + (ayudaTxt ? ayuda(ayudaTxt) : "") + "</div>" + cuerpo + "</div>";
  }
  function soloEnVivo(titulo) {
    return panel(titulo, "", vacio("Solo en el tablero en vivo: sale del registro de corridas, no de la carpeta de ejecución."));
  }
  function bloqueMediciones() {
    if (!E) return '<div style="margin-top:12px">' + soloEnVivo("Mediciones eventuales") + "</div>";
    return '<div style="margin-top:12px">' + panel("Mediciones eventuales", "Meses reservados (202007 en adelante), medidos solo con un motivo declarado de antemano y contados; no se elige ni se ajusta nada con ellos.",
      E.mediciones.length ? tabla(["Mes", "Motivo", "Hora"], E.mediciones.map(function (m) { return [td(L.mesTxt(m.mes)), td(esc(m.motivo)), td(hora(m.hora))]; }))
                          : vacio("Ninguna en este entorno.")) + "</div>";
  }
  function bloqueCatalogo(meses) {
    var c = L.cambiosDeCatalogo(meses);
    return panel("Catálogo de cada mes", "Huella (sha256, 12 caracteres) del catálogo con el que se puntuó cada mes. En negrita, el mes en que cambia.",
      c.length ? tabla(["Mes", "Huella del catálogo", ""], c.map(function (x) {
        var b = x.cambio ? function (s) { return "<b>" + s + "</b>"; } : function (s) { return s; };
        return [td(b(L.mesTxt(x.mes))), td(b("<code>" + esc(x.sha12 || "—") + "</code>")), td(x.cambio ? "<b>cambio de catálogo</b>" : "")];
      })) : vacio("Sin meses seleccionados."));
  }
  function bloqueImportancia() {
    var t = "Variables más importantes";
    // del registro (E) si las tiene; si no (reporte guardado, o un entorno anterior a la migración 0005), del reporte
    var filas = E && E.importancia && E.importancia.length ? E.importancia : D && D.importancia && D.importancia.length ? D.importancia : null;
    if (!filas) return panel(t, "", vacio(D && D.importancia === undefined && !(E && E.importancia)
      ? "Este entorno no guarda la importancia de las variables (su código es anterior)."
      : "Todavía ninguna: se calculan al publicar el primer mes de cada catálogo."));
    return L.importanciaPorCatalogo(filas, D ? D.meses : []).map(function (b) {
      return panel(t + " · catálogo " + esc(b.catalogo || ""), "Gain de LightGBM promediado entre las semillas del ensamble, como % del total. En negrita, las que no estaban entre las del catálogo anterior para la misma estrategia.",
        '<div class="sub"><code>' + esc(b.sha12) + "</code> · " + (b.meses.length ? "meses " + L.mesTxt(b.meses[0]) + "–" + L.mesTxt(b.meses[b.meses.length - 1]) : "sin meses en el reporte") + "</div>" +
        b.estrategias.map(function (e) {
          return tabla(["#", esc(e.estrategia) + ' <span class="sub">(' + esc(e.semillas) + " semillas)</span>", "%"], e.filas.map(function (x) {
            var v = esc(x.variable) + (x.nueva ? ' <span class="sub">nueva</span>' : "");
            return [td(String(x.puesto), true), td(x.nueva ? "<b>" + v + "</b>" : v), td(L.nd(100 * x.proporcion, 1), true)];
          }));
        }).join(""));
    }).join("");
  }
  function bloqueCorridasMes() {
    var t = "Corridas mensuales: estado y commit";
    if (!E) return soloEnVivo(t);
    var cs = E.corridas.filter(function (c) { return c.tipo === "mensual"; });
    var priv = cs.length && cs[0].quien !== undefined;   // quién y máquina: solo el tablero local
    return panel(t, "Cada intento de cada mes, del registro. Commit: la versión del código con la que corrió (+cambios: con cambios sin commitear).",
      cs.length ? tabla(["Mes", "Estado", "Duración", "Commit"].concat(priv ? ["Quién", "Máquina"] : []), cs.map(function (c) {
        return [td(c.mes ? L.mesTxt(c.mes) : "—"), td(esc(c.estado)), td(seg(c.duracion_s), true), td("<code>" + esc((c.commit_git || "").slice(0, 8)) + "</code>" + (c.cambios_sin_commit ? " +cambios" : ""))]
          .concat(priv ? [td(esc(c.quien)), td(esc(c.maquina))] : []);
      })) : vacio("Sin corridas mensuales."));
  }
  function bloqueRespaldos() {
    var t = "Respaldos";
    if (!E) return soloEnVivo(t);
    return panel(t, "respaldo_datos sube la salida, la historia y el diagnóstico apenas se publica el mes; respaldo, la carpeta y la exportación del registro al final.",
      E.respaldos.length ? tabla(["Mes", "Etapa", "Estado", "Duración"], E.respaldos.map(function (r) {
        return [td(L.mesTxt(r.mes)), td(esc(r.nombre)), td(r.estado === "fallida" ? '<b class="mal">FALLÓ</b>' : esc(r.estado)), td(seg(r.duracion_s), true)];
      })) : vacio("Ningún respaldo registrado."));
  }

  // ---------------------------------------------------------------- Corridas y Avisos (solo en vivo)
  function vistaCorridas() {
    if (!E) return vacio("Cargando las corridas…");
    var lista = E.corridas.map(function (c) {
      return '<button class="corrida' + (c.id === E.corrida ? " sel" : "") + '" data-accion="corrida" data-valor="' + c.id + '"><span class="icono ' + esc(c.estado) + '"></span><span><b>' + (c.mes ? L.mesTxt(c.mes) : esc(c.tipo)) + '</b> <span class="sub">#' + c.id + " · " + esc(c.estado) + " · " + seg(c.duracion_s) + "</span><br>" +
        '<span class="sub">' + esc(c.quien || "") + " " + esc((c.commit_git || "").slice(0, 8)) + (c.cambios_sin_commit ? " +cambios" : "") + "</span>" +
        (c.motivo ? '<br><span class="sub">' + esc(c.motivo) + "</span>" : "") + "</span></button>";
    }).join("");
    var c = E.corridas.filter(function (x) { return x.id === E.corrida; })[0];
    var detalle = vacio("Elegí una corrida.");
    if (c) {
      var pct = Math.min(100, 100 * c.duracion_s / E.limite_s), n = L.intentosDelMes(E.corridas, c);
      var etapas = E.etapas.map(function (x) {
        var ev = E.eventos.filter(function (v) { return v.etapa === x.nombre && v.mensaje; });
        return '<details class="etapa" data-k="etapa:' + esc(x.nombre) + '"><summary><span class="icono ' + esc(x.estado) + '"></span> ' + esc(x.nombre) +
          '<span class="der">' + (x.filas !== null && x.filas !== undefined ? L.n0(x.filas) + " filas · " : "") + seg(x.duracion_s) + "</span></summary>" +
          ev.map(function (v) { return "<pre>" + hora(v.hora) + " " + (v.nivel !== "info" ? esc(v.nivel).toUpperCase() + " " : "") + esc(v.mensaje) + "</pre>"; }).join("") +
          (x.error ? '<pre class="error">' + esc(x.error) + "\n" + esc(x.traza || "") + "</pre>" : "") + "</details>";
      }).join("");
      detalle = "<div><b>" + (c.mes ? L.mesTxt(c.mes) : esc(c.tipo)) + " · corrida #" + c.id + '</b> <span class="sub">' + esc(c.estado) + " · intento " + (n > 1 ? "de " + n : "único") + "</span></div>" +
        '<div class="barra" title="' + seg(c.duracion_s) + ' de 15 min"><span class="' + (c.duracion_s > E.limite_s ? "mal" : "") + '" style="width:' + pct.toFixed(1) + '%"></span></div>' +
        '<div class="sub">' + seg(c.duracion_s) + " de 15 min</div>" + (etapas || vacio("Sin etapas todavía."));
    }
    return '<div class="corridas"><div class="panel lista-corridas">' + (lista || vacio("Sin corridas en este entorno.")) + '</div><div class="panel">' + detalle + "</div></div>";
  }
  function vistaAvisos() {
    if (!E) return vacio("Cargando los avisos…");
    var f = U.aviso, claves = ["mes", "etapa", "nivel", "regla"];
    var opciones = function (k) {
      var s = {}; E.avisos.forEach(function (v) { if (v[k] !== null && v[k] !== undefined) s[v[k]] = 1; });
      return Object.keys(s).sort();
    };
    var filtrosA = claves.map(function (k) {
      return '<label class="ctl"><span class="sub">' + k + '</span><select data-ctl="aviso.' + k + '"><option value="">todos</option>' +
        opciones(k).map(function (o) { return "<option" + (o === f[k] ? " selected" : "") + ">" + esc(o) + "</option>"; }).join("") + "</select></label>";
    }).join(" ");
    var vistos = E.avisos.filter(function (v) { return claves.every(function (k) { return !f[k] || String(v[k]) === f[k]; }); });
    var g = L.avisosPorReglaYMes(E.avisos);
    return '<div class="grid">' + panel("Por regla y mes", "Cantidad de avisos y errores del registro por regla de la política de incidentes y mes.",
        g.meses.length ? tabla(["Regla"].concat(g.meses.map(L.mesTxt)), Object.keys(g.reglas).sort().map(function (r) {
          return [td(esc(r))].concat(g.meses.map(function (m) { return td(g.reglas[r][m] ? String(g.reglas[r][m]) : "", true); }));
        })) : vacio("Ningún aviso ni error.")) +
      panel("Avisos y errores", "", '<div class="ctl">' + filtrosA + "</div>" + tabla(["Mes", "Etapa", "Nivel", "Regla", "Mensaje", "Hora"], vistos.map(function (v) {
        return [td(v.mes ? L.mesTxt(v.mes) : ""), td(esc(v.etapa || "")), td(esc(v.nivel)), td(esc(v.regla || "")),
                td(v.mensaje === null ? '<span class="p">(texto solo en el tablero local)</span>' : esc(v.mensaje)), td(hora(v.hora))];
      }))) + "</div>";
  }

  // ---------------------------------------------------------------- render y eventos
  // Los <details> abiertos siguen abiertos al volver a dibujar (en vivo se dibuja con cada cambio del registro).
  function claveDetails(d) {
    var s = d.querySelector("summary");
    return S.v + "|" + (d.getAttribute("data-k") || (s ? s.textContent : ""));
  }
  function render() {
    var cuerpo, meses = [], deMeses = L.VISTAS_EN_VIVO.indexOf(S.v) < 0;
    if (S.v === "corridas") cuerpo = vistaCorridas();
    else if (S.v === "avisos") cuerpo = vistaAvisos();
    else if (!D) cuerpo = vacio(MOTIVO ? "El reporte de este entorno no está disponible: " + esc(MOTIVO) + ". Las corridas y los avisos se siguen viendo en vivo." : "Cargando el reporte…");
    else {
      meses = L.seleccionar(D, S);
      var roles = rolesDeVista();
      if (!D.meses.length) cuerpo = vacio("Todavía no hay meses completados en esta ejecución.");
      else if (!meses.length) cuerpo = vacio('Ningún mes cumple los filtros. <button class="boton" data-accion="reset">↺ Restablecer filtros</button>');
      else cuerpo = S.v === "negocio" ? vistaNegocio(meses, roles) : S.v === "modelo" ? vistaModelo(meses, roles) : vistaOperacion(meses);
    }
    var abiertos = {};
    Array.prototype.forEach.call(app.querySelectorAll("details"), function (d) { if (d.open) abiertos[claveDetails(d)] = 1; });
    var y = window.scrollY;
    app.innerHTML = cabecera() + pestañas() + (deMeses && D ? filtros(meses) : "") + '<main role="tabpanel">' + cuerpo + "</main>";
    Array.prototype.forEach.call(app.querySelectorAll("details"), function (d) { if (abiertos[claveDetails(d)]) d.open = true; });
    window.scrollTo(0, y);
    var h = L.escribirEstado(S);
    if (location.hash !== h) { try { history.replaceState(null, "", h); } catch (e) { /* file:// en algunos navegadores */ } }
  }
  app.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-accion]");
    if (!b) return;
    var a = b.getAttribute("data-accion"), v = b.getAttribute("data-valor");
    if (a === "vista") S.v = v;
    else if (a === "mes") {
      var m = +v, act = S.meses === null ? TODOS.slice() : S.meses.slice(), i = act.indexOf(m);
      if (i >= 0) act.splice(i, 1); else act.push(m);
      act.sort();
      S.meses = act.length === TODOS.length ? null : act;
    } else if (a === "todos") S.meses = null;
    else if (a === "ninguno") S.meses = [];
    else if (a === "estrategia") S.e = v;
    else if (a === "reset") { var vista = S.v, ent = S.entorno; S = L.estadoInicial(D); S.v = vista; S.entorno = ent; U = JSON.parse(JSON.stringify(U0)); }
    else if (a === "escala") U.escala = U.escala === "log" ? "lineal" : "log";
    else if (a === "etapa") U.ocultas[v] = !U.ocultas[v];
    else if (a === "variable") U.variable = v;
    else if (a === "soloSenales") U.soloSenales = !U.soloSenales;
    else if (a === "corrida") { if (VIVO) VIVO.elegirCorrida(+v); return; }
    else return;
    render();
  });
  app.addEventListener("change", function (ev) {
    var c = ev.target.getAttribute("data-ctl");
    if (!c) return;
    var v = ev.target.value;
    if (c === "entorno") {   // los meses de otro entorno no valen: se limpian y quedan en la URL antes de pedir el nuevo
      S.entorno = v; S.meses = null; S.c = null;
      render();
      if (VIVO) VIVO.elegirEntorno(v);
      return;
    }
    else if (c.indexOf("aviso.") === 0) U.aviso[c.slice(6)] = v;
    else if (c === "target") S.t = v;
    else if (c === "curva") S.c = +v;
    else if (c === "mesDist") U.mesDist = +v;
    else if (c === "mesPsi") U.mesPsi = +v;
    else U[c] = v;
    render();
  });
  window.addEventListener("hashchange", function () {
    var antes = S.entorno;
    S = L.leerEstado(location.hash, D);
    if (VIVO && S.entorno && S.entorno !== antes && ENTORNOS.indexOf(S.entorno) >= 0) VIVO.elegirEntorno(S.entorno);
    else if (!S.entorno) S.entorno = antes;
    render();
  });
  // ayuda contextual de los gráficos
  var tip = document.createElement("div");
  tip.id = "tip"; tip.setAttribute("role", "tooltip");
  document.body.appendChild(tip);
  app.addEventListener("mousemove", function (ev) {
    var t = ev.target.closest && ev.target.closest("[data-tip]");
    if (!t) { tip.className = ""; return; }
    tip.textContent = t.getAttribute("data-tip");
    tip.className = "on";
    var x = Math.min(ev.clientX + 12, window.innerWidth - tip.offsetWidth - 8);
    tip.style.left = Math.max(8, x) + "px"; tip.style.top = (ev.clientY + 14) + "px";
  });
  app.addEventListener("mouseleave", function () { tip.className = ""; });

  // ---------------------------------------------------------------- arranque
  // iniciar(R, vivo): R es el reporte (o null hasta que llegue); vivo, null en el reporte guardado o las acciones
  // del transporte en el tablero en vivo. Lo demás lo llama vivo.js cuando llegan datos.
  window.Tablero = {
    iniciar: function (R, vivo) {
      VIVO = vivo || null;
      ponerReporte(R);
      S = L.leerEstado(location.hash, D);
      if (!VIVO && L.VISTAS_EN_VIVO.indexOf(S.v) >= 0) S.v = "negocio";   // la copia guardada no tiene esas pestañas
      render();
    },
    reporte: function (R, motivo) {
      var ent = S.entorno;
      ponerReporte(R); MOTIVO = R ? null : motivo || null;
      S = L.leerEstado(location.hash, D); S.entorno = ent;
      render();
    },
    estado: function (x) { E = x; render(); },
    entornos: function (lista, elegido) { ENTORNOS = lista; S.entorno = elegido; render(); },
    marca: function (texto, clase) {
      MARCA = { texto: texto, clase: clase || "" };
      var m = document.getElementById("marca");
      if (m) { m.textContent = texto; m.className = "marca " + MARCA.clase; }
    }
  };
  var incrustado = document.getElementById("datos");   // el reporte guardado trae sus datos; en vivo, no
  if (incrustado) window.Tablero.iniciar(JSON.parse(incrustado.textContent), null);
})();
