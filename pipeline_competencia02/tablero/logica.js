/* Lógica pura del tablero de seguimiento: selección por filtros, agregación, métricas, estado en la URL y formato.
   Sin DOM: se prueba con Node (pruebas/test_reporte_tablero.py). Reglas:
   - Al agregar meses sólo se suman métricas aditivas: envíos, costo, BAJA+2 capturadas y ganancia (campañas mensuales).
   - Ganancia y BAJA+2 sólo existen en meses con target completo; los demás quedan "pendiente"/"parcial", nunca 0.
   - AUC, precisión, cuantiles de score, coincidencia y tiempos se muestran por mes: no se suman ni se promedian.
   D es el reporte (R: reporte_html.datos, por mes, de la carpeta de ejecución); E, lo que pasa en vivo (del registro,
   solo en el tablero en vivo). */
(function (raiz) {
  "use strict";
  var REC = "recomendacion_provisional", ALT = "alternativa";
  var ROLES = [REC, ALT];
  var CORTO = {}; CORTO[REC] = "binario"; CORTO[ALT] = "multiclase";
  var VISTAS = ["corridas", "negocio", "modelo", "operacion", "avisos"];   // corridas y avisos: solo en vivo
  var VISTAS_EN_VIVO = ["corridas", "avisos"];
  // Filtro de estrategia: «ambas» (todas) o el nombre corto de una (binario, multiclase y, con más de dos, el id de
  // cada alternativa extra: n-estrategias). Sin reporte todavía se acepta cualquier nombre con esa forma.
  var NOMBRE_CORTO = /^[A-Za-z0-9_.-]{1,80}$/;
  var TARGETS = ["todos", "completa", "parcial", "pendiente"];

  // ---------------------------------------------------------------- formato (es-AR)
  function agrupar(s) { return s.replace(/\B(?=(\d{3})+(?!\d))/g, "."); }
  function nd(x, d) {
    if (x === null || x === undefined || !isFinite(x)) return "—";
    d = d === undefined ? 1 : d;
    var neg = x < 0, t = Math.abs(x).toFixed(d).split(".");
    return (neg ? "−" : "") + agrupar(t[0]) + (t[1] ? "," + t[1] : "");
  }
  function n0(x) { return nd(x, 0); }
  function mill(x) { return x === null || x === undefined ? "—" : nd(x / 1e6, 1) + " M"; }
  function mesTxt(m) { m = +m; return Math.floor(m / 100) + "-" + String(m % 100).padStart(2, "0"); }

  // ---------------------------------------------------------------- estado (fragmento de la URL)
  function estadoInicial(D) { return { v: "negocio", meses: null, e: "ambas", t: "todos", c: null, entorno: null }; }
  function leerEstado(hash, D) {
    var s = estadoInicial(D);
    var p = {};
    String(hash || "").replace(/^#/, "").split("&").forEach(function (kv) {
      if (!kv) return;
      var i = kv.indexOf("=");
      p[decodeURIComponent(i < 0 ? kv : kv.slice(0, i))] = i < 0 ? "" : decodeURIComponent(kv.slice(i + 1));
    });
    if (VISTAS.indexOf(p.v) >= 0) s.v = p.v;
    if (p.e === "ambas" || (D ? D.catalogo.estrategias.some(function (x) { return x.corto === p.e; }) : NOMBRE_CORTO.test(p.e || ""))) s.e = p.e;
    if (TARGETS.indexOf(p.t) >= 0) s.t = p.t;
    if (/^[a-z][a-z0-9_]{0,62}$/.test(p.entorno || "")) s.entorno = p.entorno;
    // sin reporte todavía (el tablero en vivo lo pide después): los meses de la URL se conservan sin validar
    var disponibles = D ? D.meses.map(function (m) { return m.mes; }) : null;
    var vale = function (m) { return !disponibles || disponibles.indexOf(m) >= 0; };
    if (p.m === "ninguno") s.meses = [];
    else if (p.m && p.m !== "todos") s.meses = p.m.split(",").map(Number).filter(vale);
    if (p.c && vale(+p.c)) s.c = +p.c;
    return s;
  }
  function escribirEstado(s) {
    var m = s.meses === null ? "todos" : (s.meses.length ? s.meses.join(",") : "ninguno");
    return "#v=" + s.v + "&m=" + m + "&e=" + s.e + "&t=" + s.t + (s.c ? "&c=" + s.c : "") + (s.entorno ? "&entorno=" + s.entorno : "");
  }

  // ---------------------------------------------------------------- selección
  // Clave de cada estrategia del reporte, en el orden del catálogo: la de reporte_html (`clave`) o, en las dos de
  // siempre y en los reportes guardados antes de n-estrategias, el rol.
  function claves(D) { return D ? D.catalogo.estrategias.map(function (x) { return x.clave || x.rol; }) : ROLES.slice(); }
  function rolesDe(e, D) {
    var x = D ? D.catalogo.estrategias.filter(function (y) { return y.corto === e; })[0] : null;
    if (x) return [x.clave || x.rol];
    return !D && e === "binario" ? [REC] : !D && e === "multiclase" ? [ALT] : claves(D);
  }
  function seleccionar(D, s) {
    return D.meses.filter(function (m) {
      return (s.meses === null || s.meses.indexOf(m.mes) >= 0) && (s.t === "todos" || m.target.estado === s.t);
    });
  }
  function conTarget(m) { return m.target && m.target.estado === "completa"; }

  // ---------------------------------------------------------------- negocio
  var SUSTITUYE = "es la salida del mes: sustituye al reentrenamiento";
  function agregarNegocio(meses, rol, importes) {
    var r = { meses: meses.length, envios: null, costo: null, baja2: null, ganancia: null, enviosConTarget: null,
              completos: [], sinTarget: [], noDisponible: [], motivos: {} };
    meses.forEach(function (m) {
      var e = m.estr[rol];
      // una estrategia que se entrena en la corrida puede no estar un mes (reajuste-mensual): no suma y se cuenta aparte
      if (!e && (m.no_disponibles || []).some(function (n) { return n.clave === rol; })) r.noDisponible.push(m.mes);
      // un mes con la sustituta (todos-los-meses), la alternativa está en la clave de la recomendada: acá no suma
      else if (!e && rol === ALT && deLaSustituta(m)) { r.noDisponible.push(m.mes); r.motivos[m.mes] = SUSTITUYE; }
      if (!e) return;
      if (e.envios !== null && e.envios !== undefined) {
        r.envios = (r.envios || 0) + e.envios;
        r.costo = (r.costo || 0) + e.envios * importes.costo;
      }
      if (conTarget(m) && e.retro) {
        r.completos.push(m.mes);
        r.baja2 = (r.baja2 || 0) + e.retro.baja2;
        r.ganancia = (r.ganancia || 0) + e.retro.ganancia;
        r.enviosConTarget = (r.enviosConTarget || 0) + e.envios;
      } else {
        r.sinTarget.push({ mes: m.mes, estado: m.target ? m.target.estado : "no_disponible" });
      }
    });
    return r;
  }
  var MET_NEGOCIO = {
    ganancia: { nombre: "Ganancia", unidad: " M", target: true, dec: 1,
                f: function (m, e) { return e.retro ? e.retro.ganancia / 1e6 : null; } },
    baja2: { nombre: "BAJA+2 capturadas", unidad: "", target: true, dec: 0, f: function (m, e) { return e.retro ? e.retro.baja2 : null; } },
    envios: { nombre: "Envíos", unidad: "", target: false, dec: 0, f: function (m, e) { return e.envios; } },
    costo: { nombre: "Costo de los envíos", unidad: " M", target: false, dec: 1, costo: true,
             f: function (m, e, imp) { return e.envios === null || e.envios === undefined ? null : e.envios * imp.costo / 1e6; } },
    precision: { nombre: "Precisión (BAJA+2 / envíos)", unidad: " %", target: true, dec: 2,
                 f: function (m, e) { return e.retro && e.envios ? 100 * e.retro.baja2 / e.envios : null; } },
    auc: { nombre: "AUC de BAJA+2", unidad: "", target: true, dec: 4, f: function (m, e) { return e.retro ? e.retro.auc : null; } },
    max_ex_post: { nombre: "Ganancia máxima ex post", unidad: " M", target: true, dec: 1,
                   f: function (m, e) { return e.retro ? e.retro.max_ex_post / 1e6 : null; } },
    captura: { nombre: "Ganancia / máximo ex post", unidad: " %", target: true, dec: 1,
               f: function (m, e) { return e.retro && e.retro.max_ex_post > 0 ? 100 * e.retro.ganancia / e.retro.max_ex_post : null; } }
  };
  // serie por mes: valor null y estado del target cuando la métrica requiere target y no está completo. En la serie de
  // la recomendada, `sustituta` marca los meses en que la salida salió de la sustituta del reajuste (todos-los-meses).
  function serie(meses, rol, def, imp) {
    return meses.map(function (m) {
      var e = m.estr[rol], p;
      if (!e) p = { mes: m.mes, valor: null, estado: "no_disponible" };
      else if (def.target && !conTarget(m)) p = { mes: m.mes, valor: null, estado: m.target ? m.target.estado : "no_disponible" };
      else {
        var v = def.f(m, e, imp);
        p = { mes: m.mes, valor: v === undefined ? null : v, estado: v === null || v === undefined ? "no_disponible" : "ok" };
      }
      if (rol === REC && deLaSustituta(m)) p.sustituta = true;
      return p;
    });
  }

  // Reajuste recomendado (todos-los-meses): ¿la salida del mes salió de la sustituta? Y la lista de esos meses, con la
  // sustituta, el reajuste y el motivo. Sin `salida_de` (cualquier otro catálogo), ningún mes.
  function deLaSustituta(m) { return !!(m.salida_de && m.salida_de.origen === "sustituta"); }
  function salidaDeSustituta(meses) {
    return meses.filter(deLaSustituta).map(function (m) {
      return { mes: m.mes, sustituta: m.salida_de.sustituta, reajuste: m.salida_de.reajuste, motivo: m.salida_de.motivo };
    });
  }

  // Estrategias que se entrenan en la corrida (reajuste-mensual): una fila por mes en que el catálogo la traía. Si
  // estuvo disponible, con qué meses se entrenó, cuántas semillas y cuánto tardó; si no, el motivo (nunca un cero).
  function entrenadasEnLaCorrida(meses) {
    var out = [];
    meses.forEach(function (m) {
      Object.keys(m.estr).forEach(function (k) {
        var r = m.estr[k].reajuste;
        if (r) out.push({ mes: m.mes, clave: k, disponible: true, ventana: r.ventana, semillas: r.semillas, segundos: r.segundos,
                          salida: !!m.salida_de, jaccard: m.salida_de ? m.salida_de.jaccard : null });
      });
      (m.no_disponibles || []).forEach(function (n) {
        out.push({ mes: m.mes, clave: n.clave, disponible: false, motivo: n.motivo, salida: false,
                   sustituta: deLaSustituta(m) ? m.salida_de.sustituta : null });
      });
    });
    return out;
  }

  // ---------------------------------------------------------------- modelo y datos
  var MET_SCORE = {
    "0.5": { nombre: "Mediana", f: function (e) { return e.q["0.5"]; } },
    media: { nombre: "Media", f: function (e) { return e.media; } },
    "0.9": { nombre: "Percentil 90", f: function (e) { return e.q["0.9"]; } },
    "0.99": { nombre: "Percentil 99", f: function (e) { return e.q["0.99"]; } },
    "0.999": { nombre: "Percentil 99,9", f: function (e) { return e.q["0.999"]; } },
    prob_min: { nombre: "Probabilidad mínima enviada", f: function (e) { return e.prob_min; } },
    mayor_0_5: { nombre: "Clientes con score > 0,5", entero: true, f: function (e) { return e.mayor_0_5; } }
  };
  function serieScore(meses, rol, clave) {
    var def = MET_SCORE[clave];
    return meses.map(function (m) {
      var e = m.estr[rol], v = e ? def.f(e) : null;
      return { mes: m.mes, valor: v === undefined ? null : v, estado: v === null || v === undefined ? "no_disponible" : "ok" };
    });
  }
  var MET_CLIENTES = {
    nuevos: { nombre: "Clientes nuevos", dec: 0, f: function (m) { return m.nuevos; } },
    pct_nuevos: { nombre: "% clientes nuevos", dec: 2, unidad: " %",
                  f: function (m) { return m.clientes && m.nuevos !== null && m.nuevos !== undefined ? 100 * m.nuevos / m.clientes : null; } },
    clientes: { nombre: "Clientes", dec: 0, f: function (m) { return m.clientes; } },
    con_lag1: { nombre: "Con lag1 (observación previa)", dec: 0, f: function (m) { return m.con_lag1; } },
    con_lag2: { nombre: "Con lag2", dec: 0, f: function (m) { return m.con_lag2; } },
    lag_distinto: { nombre: "Lag por fila ≠ calendario", dec: 0, f: function (m) { return m.lag_distinto; } },
    historia_meses: { nombre: "Meses de historia leídos", dec: 0, f: function (m) { return m.historia_meses; } }
  };
  var MET_COINC = {
    jaccard: { nombre: "Jaccard de enviados", dec: 3, f: function (c) { return c.jaccard; } },
    interseccion: { nombre: "Enviados por ambas", dec: 0, f: function (c) { return c.interseccion; } },
    solo_recomendacion: { nombre: "Sólo la recomendada", dec: 0, f: function (c) { return c.solo_recomendacion; } },
    solo_alternativa: { nombre: "Sólo la alternativa", dec: 0, f: function (c) { return c.solo_alternativa; } },
    correlacion_de_rangos: { nombre: "Correlación de rangos", dec: 3, f: function (c) { return c.correlacion_de_rangos; } }
  };
  function serieSimple(meses, f) {
    return meses.map(function (m) {
      var v = f(m);
      return { mes: m.mes, valor: v === undefined ? null : v, estado: v === null || v === undefined ? "no_disponible" : "ok" };
    });
  }
  // % de faltantes y % de ceros entre observados de una variable; ceros no registrados = no disponible
  function pctNulos(m, v) { return m.clientes ? 100 * ((m.nulos || {})[v] || 0) / m.clientes : null; }
  function pctCeros(m, v) {
    if (!m.ceros || !m.clientes) return null;
    var obs = m.clientes - ((m.nulos || {})[v] || 0);
    return obs > 0 ? 100 * (m.ceros[v] || 0) / obs : null;
  }
  function alertasPorVariable(meses) {
    var out = {};
    meses.forEach(function (m) {
      (m.alertas || []).forEach(function (a) {
        a.variables.forEach(function (v) {
          out[v] = out[v] || {};
          (out[v][m.mes] = out[v][m.mes] || []).push(a.regla);
        });
      });
    });
    return out;
  }

  // ---------------------------------------------------------------- calidad de datos (graficos-de-calidad)
  // Columnas de la grilla variable × mes: los doce meses de 2019 (D.historia_2019, la referencia del PSI: no tienen) y
  // los meses elegidos. `hay`: el mes trae con qué decir si una variable está sana (2019, la historia; los demás, el PSI
  // por variable). Las rotas y el cambio de régimen se conocen aunque falte el PSI (reporte de una versión anterior).
  function columnasCalidad(D, meses) {
    var h = D.historia_2019 || [], cols = [];
    for (var k = 1; k <= 12; k++) {
      var x = h.filter(function (y) { return y.mes === 201900 + k; })[0];
      cols.push({ mes: 201900 + k, ref: true, hay: !!x, props: x ? x.props : null, rotas: x ? x.rotas : [], regimen: [], psi: null, m: null });
    }
    meses.forEach(function (m) {
      var t = m.tratamiento || { rotas: [], regimen: [] };
      cols.push({ mes: m.mes, ref: false, hay: !!m.psi_var, props: null, rotas: t.rotas, regimen: t.regimen, psi: m.psi_var || null, m: m });
    });
    return cols;
  }
  // % en 0 (entre observados) y % faltantes de una variable en una columna de la grilla; null si no hay dato
  function cerosYFaltantes(col, v) {
    if (col.ref) {
      var p = col.props && col.props[v];
      return p ? [p[0] === null ? null : 100 * p[0], 100 * p[1]] : [null, null];
    }
    return [pctCeros(col.m, v), pctNulos(col.m, v)];
  }
  // Estado de una celda, con esta precedencia: cambio de régimen o rota > PSI sobre el umbral > sana > sin dato.
  var CELDA = { regimen: { letra: "CR", nombre: "cambio de régimen" }, rota: { letra: "R", nombre: "rota" },
                psi: { letra: "P", nombre: "PSI alto" }, sana: { letra: "", nombre: "sana" }, sin_dato: { letra: "·", nombre: "sin dato" } };
  function celda(col, v, umbral) {
    var psi = col.psi && col.psi[v] !== undefined ? col.psi[v] : null;
    var estado = col.regimen.indexOf(v) >= 0 ? "regimen" : col.rotas.indexOf(v) >= 0 ? "rota" : !col.hay ? "sin_dato"
      : psi !== null && psi > umbral ? "psi" : "sana";
    var cf = cerosYFaltantes(col, v);
    var texto = mesTxt(col.mes) + " · " + v + ": ceros " + (cf[0] === null ? "—" : nd(cf[0], 1) + " %") +
      " · faltantes " + (cf[1] === null ? "—" : nd(cf[1], 1) + " %") +
      " · PSI " + (col.ref ? "— (referencia)" : psi === null ? "—" : nd(psi, 2)) + " · " + CELDA[estado].nombre;
    return { estado: estado, letra: CELDA[estado].letra, texto: texto };
  }
  // La grilla: una fila por variable del esquema; primero las que tienen alguna señal (más celdas con señal primero),
  // después las demás, por nombre. `sinDato`: los meses sin la información para decir sana (2019 sin historia o mes
  // sin PSI por variable), para que la página lo diga.
  function grilla(D, meses, umbral) {
    var cols = columnasCalidad(D, meses);
    var filas = D.variables.map(function (v) {
      var celdas = cols.map(function (c) { return celda(c, v, umbral); });
      return { variable: v, celdas: celdas, senales: celdas.filter(function (x) { return ["regimen", "rota", "psi"].indexOf(x.estado) >= 0; }).length };
    });
    filas.sort(function (a, b) { return b.senales - a.senales || (a.variable < b.variable ? -1 : a.variable > b.variable ? 1 : 0); });
    return { columnas: cols.map(function (c) { return { mes: c.mes, ref: c.ref, hay: c.hay }; }), filas: filas,
             sinDato: cols.filter(function (c) { return !c.hay; }).map(function (c) { return c.mes; }) };
  }

  // El dataset entero por mes: % de celdas faltantes (sobre clientes × columnas) y % de celdas en 0 entre las
  // observadas. En 2019 sale de las proporciones por variable: todas las columnas tienen los mismos clientes, así que
  // el % faltante es el promedio de las proporciones y el % en 0 pondera cada variable por sus observados (1 − nulos).
  // En los meses procesados, de los conteos (nulos, ceros) y la tabla de columnas anómalas, de las alertas del mes.
  var ANOMALAS = ["observados_en_cero", "columna_100_nula", "constante_no_nula", "cambio_tasa_nulos"];
  function datasetEntero(D, meses) {
    var out = [];
    (D.historia_2019 || []).forEach(function (h) {
      var n = 0, sn = 0, sz = 0, so = 0;
      Object.keys(h.props).forEach(function (v) {
        var c = h.props[v][0], f = h.props[v][1];
        n += 1; sn += f;
        if (c !== null) { sz += c * (1 - f); so += 1 - f; }
      });
      out.push({ mes: h.mes, ref: true, faltantes: n ? 100 * sn / n : null, ceros: so > 0 ? 100 * sz / so : null, tabla: null });
    });
    meses.forEach(function (m) {
      var celdas = (m.clientes || 0) * D.variables.length, sn = 0, sz = 0, conFaltantes = 0;
      D.variables.forEach(function (v) {
        var f = (m.nulos || {})[v] || 0;
        sn += f; if (f > 0) conFaltantes += 1;
        if (m.ceros) sz += m.ceros[v] || 0;
      });
      var tabla = { celdas_faltantes: sn, columnas_con_faltantes: conFaltantes };
      ANOMALAS.forEach(function (r) {
        tabla[r] = (m.alertas || []).filter(function (a) { return a.regla === r; }).reduce(function (s, a) { return s + a.variables.length; }, 0);
      });
      out.push({ mes: m.mes, ref: false, faltantes: celdas ? 100 * sn / celdas : null,
                 ceros: m.ceros && celdas - sn > 0 ? 100 * sz / (celdas - sn) : null, tabla: tabla });
    });
    return out;
  }

  // Cantidad de variables con cada señal por mes: rotas (etapa calidad), PSI sobre el umbral (del PSI por variable o,
  // en un reporte anterior, del resumen del mes) y cambio de la tasa de nulos (alerta cambio_tasa_nulos). null: el mes
  // no lo midió.
  function senalesPorMes(meses, umbral) {
    return meses.map(function (m) {
      var psi = m.psi_var ? Object.keys(m.psi_var).filter(function (v) { return m.psi_var[v] > umbral; }).length
              : m.psi ? m.psi.sobre_umbral.length : null;
      var cn = (m.alertas || []).filter(function (a) { return a.regla === "cambio_tasa_nulos"; });
      return { mes: m.mes, rotas: m.tratamiento ? m.tratamiento.rotas.length : null, psi: psi,
               nulos: cn.reduce(function (s, a) { return s + a.variables.length; }, 0) };
    });
  }
  // Las `n` variables de mayor PSI de un mes, de mayor a menor (null si el mes no trae el PSI por variable)
  function topPsi(m, n) {
    if (!m || !m.psi_var) return null;
    return Object.keys(m.psi_var).map(function (v) { return { variable: v, psi: m.psi_var[v] }; })
      .sort(function (a, b) { return b.psi - a.psi || (a.variable < b.variable ? -1 : 1); }).slice(0, n);
  }

  // Deriva de las variables más importantes. La importancia es por variable del modelo (con lags y deltas, como las
  // arma features.nombres) y el PSI por columna del crudo: cada variable se lleva a su columna sacando el sufijo y se
  // suma la proporción de gain por columna. Las que no tienen columna propia (razones, tendencias, eventos) no tienen
  // PSI: se cuentan aparte. Cada mes usa el catálogo con que se puntuó (su huella) y la estrategia recomendada.
  var SUFIJO = /_(lag1|delta1|lag2|delta2)$/;
  function columnaDe(variable, columnas) {
    var c = variable.replace(SUFIJO, "");
    return columnas.indexOf(c) >= 0 ? c : null;
  }
  function importantesDelMes(D, m, n) {
    var rec = m.estr[REC], suma = {}, sinColumna = 0;
    (D.importancia || []).forEach(function (x) {
      if (!m.catalogo_sha12 || !rec || x.catalogo_sha256.slice(0, 12) !== m.catalogo_sha12 || x.estrategia !== rec.id) return;
      var c = columnaDe(x.variable, D.variables);
      if (c === null) sinColumna += 1; else suma[c] = (suma[c] || 0) + x.proporcion;
    });
    var top = Object.keys(suma).sort(function (a, b) { return suma[b] - suma[a] || (a < b ? -1 : 1); }).slice(0, n);
    return { columnas: top, proporcion: top.map(function (c) { return suma[c]; }), sinColumna: sinColumna };
  }
  // Una serie por columna que estuvo entre las `n` de algún mes: su PSI en los meses en que estuvo; fuera de ellas o
  // sin PSI por variable, sin valor. `porMes` dice qué columnas tuvo cada mes, cuántas quedaron afuera y si cambió el
  // catálogo contra el mes anterior.
  function derivaImportantes(D, meses, n) {
    var cambios = cambiosDeCatalogo(meses), orden = [];
    var porMes = meses.map(function (m, i) {
      var t = importantesDelMes(D, m, n);
      t.columnas.forEach(function (c) { if (orden.indexOf(c) < 0) orden.push(c); });
      return { mes: m.mes, sha12: m.catalogo_sha12 || null, cambio: cambios[i].cambio, columnas: t.columnas, sinColumna: t.sinColumna };
    });
    var series = orden.map(function (c) {
      return { columna: c, pts: meses.map(function (m, i) {
        var esta = porMes[i].columnas.indexOf(c) >= 0, v = esta && m.psi_var && m.psi_var[c] !== undefined ? m.psi_var[c] : null;
        return { mes: m.mes, valor: v, estado: v !== null ? "ok" : esta ? "no_disponible" : "fuera" };
      }) };
    });
    return { porMes: porMes, series: series };
  }

  // ---------------------------------------------------------------- operación
  var MET_MEMORIA = {
    pico_working_set_mb: { nombre: "Pico de working set", unidad: " MB" },
    pico_commit_privado_mb: { nombre: "Pico de commit privado", unidad: " MB" },
    rss_mb: { nombre: "Memoria residente al final", unidad: " MB" }
  };
  function resumenOperacion(meses, lim) {
    var r = { meses: meses.length, recuperados: [], intentos: 0, rechazos: 0, tmax: null, sobreLimite: [],
              sinTiempo: [] };
    meses.forEach(function (m) {
      if (m.recuperado) r.recuperados.push(m.mes);
      r.intentos += (m.intentos || []).length;
      r.rechazos += m.rechazos || 0;
      if (m.total_s === null || m.total_s === undefined) { r.sinTiempo.push(m.mes); return; }
      r.tmax = r.tmax === null ? m.total_s : Math.max(r.tmax, m.total_s);
      if (m.total_s > lim.limite_s) r.sobreLimite.push(m.mes);
    });
    return r;
  }

  // ---------------------------------------------------------------- en vivo (E, del registro)
  // Cantidad de avisos y errores por regla y mes (pestaña Avisos). Los que no tienen regla cuentan como «(sin regla)».
  function avisosPorReglaYMes(avisos) {
    var reglas = {}, meses = {};
    (avisos || []).forEach(function (v) {
      if (v.mes === null || v.mes === undefined) return;
      var r = v.regla || "(sin regla)";
      reglas[r] = reglas[r] || {};
      reglas[r][v.mes] = (reglas[r][v.mes] || 0) + 1;
      meses[v.mes] = 1;
    });
    return { meses: Object.keys(meses).map(Number).sort(), reglas: reglas };
  }
  // El último respaldo (la lista viene del más nuevo al más viejo), marcado si falló.
  function ultimoRespaldo(respaldos) {
    var r = (respaldos || [])[0];
    return r ? { mes: r.mes, nombre: r.nombre, estado: r.estado, fallo: r.estado === "fallida" } : null;
  }
  // Intentos de una corrida: cuántas corridas del mismo tipo hubo para su mes.
  function intentosDelMes(corridas, c) {
    return c ? corridas.filter(function (x) { return x.mes === c.mes && x.tipo === c.tipo; }).length : 0;
  }
  function corridaEnCurso(corridas) {
    return (corridas || []).filter(function (c) { return c.tipo === "mensual" && c.estado === "en_curso"; })[0] || null;
  }
  // Catálogo de cada mes del reporte, marcando dónde cambia contra el mes anterior.
  function cambiosDeCatalogo(meses) {
    return meses.map(function (m, i) {
      var antes = i > 0 ? meses[i - 1].catalogo_sha12 : null;
      return { mes: m.mes, sha12: m.catalogo_sha12 || null, cambio: !!(antes && m.catalogo_sha12 && antes !== m.catalogo_sha12) };
    });
  }
  // Entorno que abre la página: el de la URL si está en la lista; si no, `produccion` (el que mira el equipo y el que
  // tiene el reporte completo); si no existe, el de la corrida más reciente (el primero de la lista).
  var ENTORNO_POR_DEFECTO = "produccion";
  function entornoInicial(lista, pedido) {
    if (lista.indexOf(pedido) >= 0) return pedido;
    return lista.indexOf(ENTORNO_POR_DEFECTO) >= 0 ? ENTORNO_POR_DEFECTO : lista[0];
  }
  // Variables más importantes (E.importancia, una fila por catálogo × estrategia × puesto) agrupadas por catálogo, el
  // más reciente primero. Cada catálogo se asigna a los meses del reporte por los primeros 12 caracteres de la huella;
  // una variable que no estaba entre las del catálogo anterior para la misma estrategia es «nueva» (si la estrategia no
  // estaba en el anterior, no se marca ninguna).
  function importanciaPorCatalogo(filas, meses) {
    var usos = {};
    (meses || []).forEach(function (m) { if (m.catalogo_sha12) (usos[m.catalogo_sha12] = usos[m.catalogo_sha12] || []).push(m.mes); });
    var ultimo = function (h) { return Math.max.apply(null, [0].concat(usos[h.slice(0, 12)] || [])); };
    var huellas = [];
    filas.forEach(function (x) { if (huellas.indexOf(x.catalogo_sha256) < 0) huellas.push(x.catalogo_sha256); });
    huellas.sort(function (a, b) { return ultimo(b) - ultimo(a); });
    return huellas.map(function (h, k) {
      var deH = filas.filter(function (x) { return x.catalogo_sha256 === h; }), previo = huellas[k + 1];
      var estrategias = [];
      deH.forEach(function (x) { if (estrategias.indexOf(x.estrategia) < 0) estrategias.push(x.estrategia); });
      return { huella: h, sha12: h.slice(0, 12), catalogo: deH[0].catalogo, meses: (usos[h.slice(0, 12)] || []).slice().sort(),
               estrategias: estrategias.map(function (est) {
                 var antes = filas.filter(function (x) { return x.catalogo_sha256 === previo && x.estrategia === est; }).map(function (x) { return x.variable; });
                 var propias = deH.filter(function (x) { return x.estrategia === est; });
                 return { estrategia: est, semillas: propias[0].semillas, filas: propias.map(function (x) {
                   return { puesto: x.puesto, variable: x.variable, proporcion: x.proporcion, nueva: antes.length > 0 && antes.indexOf(x.variable) < 0 };
                 }) };
               }) };
    });
  }

  var L = { REC: REC, ALT: ALT, ROLES: ROLES, CORTO: CORTO, VISTAS: VISTAS, nd: nd, n0: n0, mill: mill, mesTxt: mesTxt,
            estadoInicial: estadoInicial, leerEstado: leerEstado, escribirEstado: escribirEstado, rolesDe: rolesDe, claves: claves,
            seleccionar: seleccionar, conTarget: conTarget, agregarNegocio: agregarNegocio, MET_NEGOCIO: MET_NEGOCIO,
            entrenadasEnLaCorrida: entrenadasEnLaCorrida, SUSTITUYE: SUSTITUYE, deLaSustituta: deLaSustituta, salidaDeSustituta: salidaDeSustituta,
            serie: serie, MET_SCORE: MET_SCORE, serieScore: serieScore, MET_CLIENTES: MET_CLIENTES, MET_COINC: MET_COINC,
            serieSimple: serieSimple, pctNulos: pctNulos, pctCeros: pctCeros, alertasPorVariable: alertasPorVariable,
            MET_MEMORIA: MET_MEMORIA, resumenOperacion: resumenOperacion, VISTAS_EN_VIVO: VISTAS_EN_VIVO,
            avisosPorReglaYMes: avisosPorReglaYMes, ultimoRespaldo: ultimoRespaldo, intentosDelMes: intentosDelMes,
            corridaEnCurso: corridaEnCurso, cambiosDeCatalogo: cambiosDeCatalogo, importanciaPorCatalogo: importanciaPorCatalogo,
            entornoInicial: entornoInicial, columnasCalidad: columnasCalidad, celda: celda, grilla: grilla,
            datasetEntero: datasetEntero, senalesPorMes: senalesPorMes, topPsi: topPsi, columnaDe: columnaDe,
            importantesDelMes: importantesDelMes, derivaImportantes: derivaImportantes };
  if (typeof module !== "undefined" && module.exports) module.exports = L;
  else raiz.L = L;
})(typeof window !== "undefined" ? window : this);
