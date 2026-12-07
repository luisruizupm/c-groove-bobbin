"""Utilidades para construir carretes en CATIA y Fusion desde Python y compararlos con la malla
de referencia del programa Python.

- catia_construir(c, nombre, stl): genera la macro con carrete.exportar y la ejecuta con cscript
  sobre el CATIA abierto (crea una pieza nueva sin guardar; exporta STL si se pide).
- catia_volumen(nombre): volumen exacto (B-rep) del PartBody de esa pieza.
- catia_cerrar(nombre): cierra esa pieza sin guardar (solo piezas creadas por estas pruebas).
- fusion_construir(c): ejecuta el script de Fusion por el servidor MCP local de Fusion
  (http://127.0.0.1:27182/mcp); crea un diseño nuevo sin guardar.
- fusion_exportar_stl(ruta): volumen exacto del cuerpo y STL (refinamiento alto) del diseño activo.
- comparar(c, stl): distancias vértices CAD -> malla Python y vértices Python -> malla CAD.

No modifican ni guardan documentos del usuario.

Desde la línea de órdenes (solo construir):
    python pruebas/cad.py catia  p.json [--nombre Pieza] [--stl x.stl]
    python pruebas/cad.py fusion p.json [--stl x.stl]
"""
from __future__ import annotations

import json
import os
import re
import struct
import subprocess
import sys
import time
import urllib.request

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from carrete.modelo import Carrete, calcular            # noqa: E402
from carrete import malla, exportar                     # noqa: E402


# ------------------------------------------------------------------------------ STL y distancias
def leer_stl(ruta):
    """Triángulos (n, 3, 3) de un STL binario o ASCII."""
    b = open(ruta, "rb").read()
    if b[:5] == b"solid" and b"facet" in b[:300]:
        V = [[float(x) for x in ln.split()[1:4]] for ln in b.decode(errors="ignore").splitlines()
             if ln.strip().startswith("vertex")]
        return np.array(V).reshape(-1, 3, 3)
    n = struct.unpack("<I", b[80:84])[0]
    a = np.frombuffer(b[84:84 + 50 * n], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    return a["v"].reshape(-1, 3, 3).astype(float)


def _pt_tri(p, a, b, c):
    """Distancia punto-triángulo vectorizada (Ericson, Real-Time Collision Detection)."""
    ab = b - a; ac = c - a; ap = p - a
    d1 = (ab * ap).sum(-1); d2 = (ac * ap).sum(-1)
    bp = p - b; d3 = (ab * bp).sum(-1); d4 = (ac * bp).sum(-1)
    cp = p - c; d5 = (ab * cp).sum(-1); d6 = (ac * cp).sum(-1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    den = va + vb + vc
    den = np.where(np.abs(den) < 1e-30, 1e-30, den)
    v = vb / den; w = vc / den
    q = a + ab * v[..., None] + ac * w[..., None]

    def sel(mask, val):
        nonlocal q
        q = np.where(mask[..., None], val, q)
    t = np.clip(d2 / np.where(d2 - d6 == 0, 1e-30, d2 - d6), 0, 1)
    sel((vb <= 0) & (d2 >= 0) & (d6 <= 0), a + ac * t[..., None])
    t = np.clip((d4 - d3) / np.where((d4 - d3) + (d5 - d6) == 0, 1e-30, (d4 - d3) + (d5 - d6)), 0, 1)
    sel((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), b + (c - b) * t[..., None])
    t = np.clip(d1 / np.where(d1 - d3 == 0, 1e-30, d1 - d3), 0, 1)
    sel((vc <= 0) & (d1 >= 0) & (d3 <= 0), a + ab * t[..., None])
    sel((d6 >= 0) & (d5 <= d6), c)
    sel((d3 >= 0) & (d4 <= d3), b)
    sel((d1 <= 0) & (d2 <= 0), a)
    return np.linalg.norm(p - q, axis=-1)


def dist_puntos_malla(P, V, T, k=48):
    """Distancia de cada punto P a la malla (V, T). Busca candidatos por los centros de los
    triángulos: la malla destino debe estar subdividida (refine_to_length) para que los
    triángulos largos de las caras planas no se escapen de la búsqueda."""
    from scipy.spatial import cKDTree
    C = V[T].mean(1)
    _, idx = cKDTree(C).query(P, k=min(k, len(C)))
    d = _pt_tri(P[:, None, :], V[T[idx, 0]], V[T[idx, 1]], V[T[idx, 2]])
    return d.min(1)


def comparar(c: Carrete, stl: str, etiqueta="CAD"):
    """Compara un STL de CATIA/Fusion con la malla Python fina del mismo carrete. Devuelve dict."""
    import manifold3d as m3
    cf = Carrete.from_dict({**c.to_dict(), "res_angulo": 1.0, "res_circulo": 160})
    pz = malla.construir(cf, calcular(cf), log=lambda *a: None)
    V = leer_stl(stl)
    Vu, inv = np.unique(V.reshape(-1, 3).round(5), axis=0, return_inverse=True)
    T = inv.reshape(-1, 3)
    mq = pz.refine_to_length(1.0).to_mesh()
    dC = dist_puntos_malla(Vu, np.asarray(mq.vert_properties)[:, :3].astype(float), np.asarray(mq.tri_verts))
    mc = m3.Manifold(m3.Mesh(vert_properties=Vu.astype(np.float32), tri_verts=T.astype(np.uint32)))
    r = dict(vol_python=pz.volume(), vert_cad=len(Vu), cad_a_python_max=float(dC.max()),
             cad_a_python_p99=float(np.percentile(dC, 99)), malla_cad=str(mc.status()))
    if mc.status() == m3.Error.NoError:
        mr = mc.refine_to_length(1.0).to_mesh()
        P = np.unique(np.asarray(pz.to_mesh().vert_properties)[:, :3].astype(float).round(4), axis=0)
        dP = dist_puntos_malla(P, np.asarray(mr.vert_properties)[:, :3].astype(float), np.asarray(mr.tri_verts))
        r.update(python_a_cad_max=float(dP.max()), python_a_cad_p99=float(np.percentile(dP, 99)))
    print(f"{etiqueta}: vértices {etiqueta} -> Python máx {r['cad_a_python_max']:.4f} mm (p99 "
          f"{r['cad_a_python_p99']:.4f}); vértices Python -> {etiqueta} máx "
          f"{r.get('python_a_cad_max', float('nan')):.4f} mm (incluye el facetado del STL de {etiqueta})")
    return r


# ------------------------------------------------------------------------------ CATIA
def catia_construir(c: Carrete, nombre="Prueba", stl="", carpeta=None, timeout=1800):
    """Ejecuta la macro (con los parámetros de c) en el CATIA abierto mediante cscript."""
    if _doc_catia(nombre) is not None:
        raise RuntimeError(f"Ya hay un documento {nombre} abierto en CATIA: usa otro nombre.")
    carpeta = carpeta or os.path.join(os.environ.get("TEMP", "."), "carretes_catia")
    os.makedirs(carpeta, exist_ok=True)
    src = exportar.macro_catia(c, nombre, exportar_stl=stl).replace("Option Explicit", "", 1)
    hdr = 'Dim CATIA\r\nSet CATIA = GetObject(, "CATIA.Application")\r\n'
    fn = os.path.join(carpeta, nombre + ".vbs")
    with open(fn, "w", encoding="cp1252", errors="replace", newline="") as f:
        f.write(hdr + src + "\r\nCATMain\r\n")
    t = time.time()
    r = subprocess.run(["cscript", "//nologo", fn], capture_output=True, text=True, encoding="cp1252",
                       timeout=timeout)
    print(f"CATIA {time.time() - t:.1f} s\n{r.stdout.strip()}\n{r.stderr.strip()}")
    return r.returncode == 0 and not r.stderr.strip()


def _catia():
    import win32com.client as w
    return w.GetObject(Class="CATIA.Application")


def _doc_catia(nombre):
    """Documento de pieza llamado nombre (la macro pone PartNumber = nombre; sin guardar, CATIA
    nombra el documento igual). None si no hay."""
    docs = _catia().Documents
    for i in range(docs.Count, 0, -1):
        d = docs.Item(i)
        if d.Name == nombre + ".CATPart":
            return d
    return None


def catia_volumen(nombre):
    doc = _doc_catia(nombre)
    p = doc.Part
    spa = doc.GetWorkbench("SPAWorkbench")
    return spa.GetMeasurable(p.CreateReferenceFromObject(p.MainBody)).Volume * 1e9   # m3 -> mm3


def catia_cerrar(nombre):
    """Cierra SIN guardar la pieza creada por estas pruebas (nunca otras)."""
    d = _doc_catia(nombre)
    if d is not None:
        d.Close()
    return d is not None


# ------------------------------------------------------------------------------ Fusion
class FusionMCP:
    """Cliente mínimo del servidor MCP local de Fusion."""
    URL = "http://127.0.0.1:27182/mcp"

    def __init__(self):
        self.sid, self.i = None, 0
        self._post({"jsonrpc": "2.0", "id": 0, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "carretes", "version": "0.1"}}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, notify=True)

    def _post(self, obj, notify=False):
        h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.sid:
            h["MCP-Session-Id"] = self.sid
        req = urllib.request.Request(self.URL, data=json.dumps(obj).encode(), headers=h, method="POST")
        with urllib.request.urlopen(req, timeout=1800) as resp:
            if not self.sid:
                self.sid = resp.headers.get("MCP-Session-Id")
            body = resp.read().decode()
        if notify or not body.strip():
            return None
        if body.lstrip().startswith("data:") or "\ndata:" in body:
            body = [ln[5:] for ln in body.splitlines() if ln.startswith("data:")][-1]
        return json.loads(body)

    def script(self, src):
        """Ejecuta un script de Fusion (con def run(context)) y devuelve el texto de salida."""
        self.i += 1
        r = self._post({"jsonrpc": "2.0", "id": self.i, "method": "tools/call",
                        "params": {"name": "fusion_mcp_execute",
                                   "arguments": {"featureType": "script", "object": {"script": src}}}})
        return r["result"]["content"][0]["text"]


def fusion_construir(c: Carrete, mcp: FusionMCP | None = None):
    mcp = mcp or FusionMCP()
    src = exportar.script_fusion(c).replace("MOSTRAR_MENSAJE = True", "MOSTRAR_MENSAJE = False", 1)
    t = time.time()
    out = mcp.script(src)
    print(f"Fusion {time.time() - t:.1f} s\n{out[:1500]}")
    return out


_EXPORTAR_FUSION = '''import adsk.core, adsk.fusion
def run(_context: str):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    for i in range(des.timeline.count):
        it = des.timeline.item(i)
        if it.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            print("AVISO", i, it.name, it.errorOrWarningMessage)
    r = des.rootComponent
    print("cuerpos", [b.name for b in r.bRepBodies])
    print("VOLUMEN_MM3", r.bRepBodies.item(0).physicalProperties.volume * 1000)
    b = r.bRepBodies.item(0)
    em = des.exportManager
    o = em.createSTLExportOptions(b, r"%s")
    o.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
    em.execute(o)
'''


def fusion_exportar_stl(ruta, mcp: FusionMCP | None = None):
    """Exporta el primer cuerpo del diseño activo a STL; devuelve su volumen exacto (mm3)."""
    mcp = mcp or FusionMCP()
    out = mcp.script(_EXPORTAR_FUSION % os.path.abspath(ruta).replace("\\", "/"))
    print(out[:800])
    m = re.search(r"VOLUMEN_MM3 ([-+0-9.eE]+)", out)
    return float(m.group(1)) if m else float("nan")


# ------------------------------------------------------------------------------ CLI
if __name__ == "__main__":
    import argparse
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Construye un carrete en CATIA o Fusion (pieza/diseño nuevo, sin guardar)")
    ap.add_argument("cad", choices=["catia", "fusion"])
    ap.add_argument("json")
    ap.add_argument("--nombre", default=None, help="nombre de la pieza de CATIA (por defecto, el del JSON)")
    ap.add_argument("--stl", default="", help="exporta además el STL del CAD a esta ruta")
    a = ap.parse_args()
    c = Carrete.cargar(a.json)
    dp = calcular(c)
    if not dp.ok:
        from carrete.modelo import resumen
        print(resumen(c, dp))
        sys.exit(1)
    if a.cad == "catia":
        nombre = a.nombre or re.sub(r"\W", "_", os.path.splitext(os.path.basename(a.json))[0])
        ok = catia_construir(c, nombre, stl=os.path.abspath(a.stl) if a.stl else "")
        if ok:
            print(f"Pieza {nombre}: volumen {catia_volumen(nombre):.1f} mm3 (sin guardar)")
        sys.exit(0 if ok else 1)
    mcp = FusionMCP()
    fusion_construir(c, mcp)
    if a.stl:
        print(f"Volumen {fusion_exportar_stl(a.stl, mcp):.1f} mm3")
