"""Genera las figuras del articulo a partir de resultados/*.csv."""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pmediana import LOCALIDADES

os.makedirs("figuras", exist_ok=True)
plt.rcParams.update({"font.size": 8, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 200})


def leer(nombre):
    with open(f"resultados/{nombre}.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# --- Fig. 1: mapa con las localidades abiertas (p = 5, factor 1.2)
sens = leer("e2_sensibilidad")
fila = next(r for r in sens if r["factor"] == "1.2" and r["p"] == "5")
abiertas = set(fila["abiertas"].split("|"))
fig, ax = plt.subplots(figsize=(3.4, 3.6))
for nombre, pob, lat, lon in LOCALIDADES:
    if nombre == "Sumapaz":
        continue
    es = nombre in abiertas
    ax.scatter(lon, lat, s=pob / 6000, c="tab:red" if es else "tab:blue", alpha=0.65 if es else 0.45,
               edgecolors="k" if es else "none", linewidths=0.8)
    ax.annotate(nombre, (lon, lat), fontsize=5, ha="center", va="bottom", xytext=(0, 3), textcoords="offset points")
ax.set_xticks([-74.15, -74.10, -74.05])
ax.set_xlabel("Longitud")
ax.set_ylabel("Latitud")
ax.set_title("Puntos abiertos (rojo), $p=5$, $f=1{,}2$", fontsize=8)
fig.tight_layout()
fig.savefig("figuras/fig_mapa.png")
plt.close(fig)

# --- Fig. 2: objetivo exacto vs SA por p
e1 = leer("e1_bogota")
ps = [int(r["p"]) for r in e1]
fig, ax = plt.subplots(figsize=(3.4, 2.4))
w = 0.38
x = np.arange(len(ps))
ax.bar(x - w / 2, [float(r["exacto_km_medio"]) for r in e1], w, label="Exacto (B\\&B)")
ax.bar(x + w / 2, [float(r["sa_km_medio_prom"]) for r in e1], w, label="SA (promedio 20 corridas)")
ax.set_xticks(x)
ax.set_xticklabels(ps)
ax.set_xlabel("Número de puntos $p$")
ax.set_ylabel("Distancia media ponderada (km)")
ax.legend(fontsize=6)
fig.tight_layout()
fig.savefig("figuras/fig_exacto_sa.png")
plt.close(fig)

# --- Fig. 3: sensibilidad p x factor de capacidad
fig, ax = plt.subplots(figsize=(3.4, 2.4))
for factor, marca in (("1.1", "o"), ("1.2", "s"), ("1.5", "^"), ("2.0", "d")):
    pts = [(int(r["p"]), float(r["km_medio"])) for r in sens if r["factor"] == factor and r["km_medio"]]
    ax.plot(*zip(*pts), marker=marca, ms=3.5, lw=1, label=f"$f={factor.replace('.', '{,}')}$")
ax.set_xlabel("Número de puntos $p$")
ax.set_ylabel("Distancia media ponderada (km)")
ax.legend(fontsize=6)
fig.tight_layout()
fig.savefig("figuras/fig_sensibilidad.png")
plt.close(fig)

# --- Fig. 4: escalamiento (si existe el CSV)
if os.path.exists("resultados/e3_escala.csv"):
    e3 = [r for r in leer("e3_escala") if r["exacto_obj"] not in ("nan", "")]  # sin instancias infactibles
    ns = sorted({int(r["n"]) for r in e3})
    ex_t = [np.mean([float(r["exacto_t"]) for r in e3 if int(r["n"]) == n]) for n in ns]
    sa_t = [np.mean([float(r["sa_t_prom"]) for r in e3 if int(r["n"]) == n]) for n in ns]
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    ax.plot(ns, ex_t, "o-", ms=3.5, lw=1, label="Exacto (CBC, límite 60 s)")
    ax.plot(ns, sa_t, "s-", ms=3.5, lw=1, label="SA")
    ax.set_yscale("log")
    ax.set_xlabel("Número de clientes $n$")
    ax.set_ylabel("Tiempo (s)")
    ax.legend(fontsize=6)
    fig.tight_layout()
    fig.savefig("figuras/fig_escala.png")
    plt.close(fig)
print("figuras listas")
