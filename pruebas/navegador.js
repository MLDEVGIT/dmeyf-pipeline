/* Chrome sin interfaz manejado por el protocolo de DevTools, para las pruebas de la página en vivo (test_tablero.py).
   `--dump-dom` no sirve ahí: la conexión de eventos queda abierta y Chrome espera para siempre.

     node pruebas/navegador.js <chrome> <url> <condición 1> [<condición 2>]

   Abre la página, espera a que la expresión JavaScript <condición 1> dé verdadero en la página e imprime «LISTO»; si
   hay <condición 2>, espera también esa (mientras tanto, quien llama puede cambiar algo, como insertar una etapa en la
   base). Después imprime «HASH <fragmento de la URL>», el HTML de la página y termina. Sin recargar: lo que cambia, cambia en la página abierta.
   A los 30 s sin cumplirse (NAVEGADOR_TIEMPO_S), sale con código 1. Usa el WebSocket de Node 22 o posterior.
   Con NAVEGADOR_CAPTURA=<archivo.png> guarda además una captura de la página (para mirarla, no para comparar). */
"use strict";
const { spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const [chrome, url, cond1, cond2] = process.argv.slice(2);
const perfil = fs.mkdtempSync(path.join(os.tmpdir(), "navegador-"));
const proc = spawn(chrome, ["--headless=new", "--disable-gpu", "--no-first-run", "--remote-debugging-port=0", "--window-size=1280,4000",
                            `--user-data-dir=${perfil}`, "about:blank"], { stdio: "ignore" });
const fin = (codigo) => { proc.kill(); try { fs.rmSync(perfil, { recursive: true, force: true }); } catch (e) { /* */ } process.exit(codigo); };
setTimeout(() => { console.error("se cumplió el tiempo"); fin(1); }, 1000 * Number(process.env.NAVEGADOR_TIEMPO_S || 30));
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const archivo = path.join(perfil, "DevToolsActivePort");   // Chrome escribe acá el puerto que eligió
  while (!fs.existsSync(archivo) || !fs.readFileSync(archivo, "utf8").includes("\n")) await dormir(50);
  const puerto = fs.readFileSync(archivo, "utf8").split("\n")[0];
  const pagina = await (await fetch(`http://127.0.0.1:${puerto}/json/new?${encodeURIComponent(url)}`, { method: "PUT" })).json();
  const ws = new WebSocket(pagina.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r));
  let n = 0;
  const pendientes = {};
  ws.addEventListener("message", (m) => { const d = JSON.parse(m.data); if (pendientes[d.id]) pendientes[d.id](d); });
  const evaluar = (expr) => new Promise((r) => {
    const id = ++n;
    pendientes[id] = (d) => r(d.result && d.result.result ? d.result.result.value : undefined);
    ws.send(JSON.stringify({ id, method: "Runtime.evaluate", params: { expression: expr, returnByValue: true } }));
  });
  const esperar = async (expr) => { while (!(await evaluar(`(() => { try { return !!(${expr}); } catch (e) { return false; } })()`))) await dormir(100); };
  await esperar(cond1);
  console.log("LISTO");
  if (cond2) await esperar(cond2);
  if (process.env.NAVEGADOR_CAPTURA) {
    const id = ++n;
    await evaluar("window.scrollTo(0, 0)");
    const foto = await new Promise((r) => {
      pendientes[id] = (d) => r(d.result.data);
      ws.send(JSON.stringify({ id, method: "Page.captureScreenshot", params: { format: "png", captureBeyondViewport: true } }));
    });
    fs.writeFileSync(process.env.NAVEGADOR_CAPTURA, Buffer.from(foto, "base64"));
  }
  console.log("HASH " + (await evaluar("location.hash")));
  console.log(await evaluar("document.documentElement.outerHTML"));
  fin(0);
})().catch((e) => { console.error(e); fin(1); });
