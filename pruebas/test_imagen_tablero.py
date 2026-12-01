"""La imagen del tablero (Dockerfile) y el workflow que la despliega (.github/workflows/tablero.yml) cubren todo lo que
el servidor importa (design de tablero-unico, decisión 8).

Recorre con `ast` todos los `import` de tablero/servidor.py, tablero/pagina.py y tablero/__main__.py, y los de nivel de
módulo de los archivos del paquete que esos importan, hasta cerrar la lista (un import dentro de una función de
registro.py, como el de `registro_corrida` en su `main`, no corre en el servidor). Cada archivo tiene que estar copiado en la imagen (si no, Cloud Run arranca y se
cae al importar) y tiene que disparar el despliegue (si no, un cambio suyo mergeado no llega al enlace público).
"""
import ast
import fnmatch
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PAQUETE = "pipeline_competencia02"
INICIO = ("tablero/servidor.py", "tablero/pagina.py", "tablero/__main__.py")


def modulo_a_archivo(nombre: str) -> Path | None:
    """pipeline_competencia02.x.y -> su archivo (módulo o paquete), o None si no es del paquete."""
    partes = nombre.split(".")
    if partes[0] != PAQUETE:
        return None
    base = RAIZ.joinpath(*partes)
    for p in (base.with_suffix(".py"), base / "__init__.py"):
        if p.exists():
            return p
    return None


def nivel_de_modulo(arbol: ast.Module):
    """Los import que corren al importar el módulo: los del cuerpo, también dentro de un if o un try."""
    pendientes = list(arbol.body)
    while pendientes:
        n = pendientes.pop()
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            yield n
        elif isinstance(n, (ast.If, ast.Try)):
            pendientes += n.body + n.orelse + getattr(n, "finalbody", []) + \
                [x for h in getattr(n, "handlers", []) for x in h.body]


def importados(archivo: Path, todos: bool) -> set[Path]:
    """Archivos del paquete que importa `archivo` (todos sus import, o solo los de nivel de módulo), incluidos los
    __init__.py de los paquetes por los que pasa."""
    paquete = list(archivo.relative_to(RAIZ).parts[:-1])
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    out = set()
    for nodo in (ast.walk(arbol) if todos else nivel_de_modulo(arbol)):
        nombres = []
        if isinstance(nodo, ast.Import):
            nombres = [a.name for a in nodo.names]
        elif isinstance(nodo, ast.ImportFrom):
            base = paquete[:len(paquete) - (nodo.level - 1)] if nodo.level else []
            mod = ".".join(base + ([nodo.module] if nodo.module else []))
            nombres = [mod] + [f"{mod}.{a.name}" for a in nodo.names]   # `from . import pagina` es un módulo
        for n in nombres:
            partes = n.split(".")
            for i in range(1, len(partes) + 1):   # los paquetes intermedios también se ejecutan al importar
                p = modulo_a_archivo(".".join(partes[:i]))
                if p:
                    out.add(p)
    return out


def cerradura() -> set[str]:
    inicio = {RAIZ / PAQUETE / x for x in INICIO}
    pendientes, vistos = list(inicio), set()
    while pendientes:
        a = pendientes.pop()
        if a in vistos:
            continue
        vistos.add(a)
        pendientes.extend(importados(a, todos=a in inicio) - vistos)
    carpeta = RAIZ / PAQUETE / "tablero"   # la carpeta entera: también los .js y .css que lee pagina.py
    vistos |= {p for p in carpeta.iterdir() if p.is_file() and p.suffix in (".py", ".js", ".css", ".html")}
    return {p.relative_to(RAIZ).as_posix() for p in vistos}


def copiados(dockerfile: str) -> list[str]:
    """Orígenes de cada COPY (sin el destino), con las líneas continuadas con \\ unidas."""
    texto = re.sub(r"\\\n", " ", dockerfile)
    out = []
    for linea in texto.splitlines():
        partes = linea.split()
        if partes and partes[0] == "COPY":
            out += [p.rstrip("/") for p in partes[1:-1] if not p.startswith("--")]
    return out


def caminos(workflow: str) -> list[str]:
    """La lista `paths:` del disparador `push` (sin depender de un lector de YAML)."""
    out, adentro = [], False
    for linea in workflow.splitlines():
        if re.match(r"^\s+paths:", linea):
            adentro = True
            continue
        if adentro:
            m = re.match(r"^\s+- (\S+)", linea)
            if not m:
                break
            out.append(m.group(1))
    return out


def en_copia(archivo: str, origenes: list[str]) -> bool:
    return any(archivo == o or archivo.startswith(o + "/") for o in origenes)


def en_caminos(archivo: str, patrones: list[str]) -> bool:
    return any(fnmatch.fnmatch(archivo, p.replace("**", "*")) for p in patrones)


class TestImagenTablero(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docker = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
        cls.workflow = (RAIZ / ".github" / "workflows" / "tablero.yml").read_text(encoding="utf-8")
        cls.archivos = cerradura()

    def test_lo_que_importa_el_servidor(self):
        for a in ("pipeline_competencia02/__init__.py", "pipeline_competencia02/registro.py",
                  "pipeline_competencia02/config.py", "pipeline_competencia02/tablero/__init__.py",
                  "pipeline_competencia02/tablero/servidor.py", "pipeline_competencia02/tablero/pagina.py",
                  "pipeline_competencia02/tablero/logica.js"):
            self.assertIn(a, self.archivos)
        self.assertNotIn("pipeline_competencia02/reporte_html.py", self.archivos)   # pandas y evaluacion: no van

    def test_todo_se_copia_en_la_imagen(self):
        origenes = copiados(self.docker)
        faltan = sorted(a for a in self.archivos if not en_copia(a, origenes))
        self.assertEqual(faltan, [], "el Dockerfile no copia estos archivos")

    def test_todo_dispara_el_despliegue(self):
        patrones = caminos(self.workflow)
        propios = {"Dockerfile", "requirements-tablero.txt", ".github/workflows/tablero.yml"}
        faltan = sorted(a for a in self.archivos | propios if not en_caminos(a, patrones))
        self.assertEqual(faltan, [], "el workflow no se dispara con estos archivos")

    def test_la_prueba_detecta_una_linea_borrada(self):
        sin_tablero = "\n".join(l for l in self.docker.splitlines() if "pipeline_competencia02/tablero " not in l
                                and not l.rstrip().endswith("pipeline_competencia02/tablero"))
        origenes = copiados(sin_tablero)
        self.assertFalse(en_copia("pipeline_competencia02/tablero/servidor.py", origenes))
        self.assertTrue(en_copia("pipeline_competencia02/tablero/servidor.py", copiados(self.docker)))


if __name__ == "__main__":
    unittest.main()
