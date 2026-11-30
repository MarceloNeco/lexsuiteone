# Monta o protótipo num arquivo só (fonte e imagens embutidas), para abrir no celular sem nenhum pedido externo.
import base64, pathlib
aqui = pathlib.Path(__file__).resolve().parent; docs = aqui.parents[2] / "docs"
b = lambda p: base64.b64encode((docs / p).read_bytes()).decode()
t = (aqui / "modelo.html").read_text(encoding="utf-8").replace("{{FONTE}}", b("fontes/figtree.woff2"))
for k in range(1, 5):
    t = t.replace("{{COMO%d}}" % k, b("img/como-%d.webp" % k))
(aqui / "prototipo.html").write_text(t, encoding="utf-8")
print("prototipo.html", len(t) // 1024, "KB")
