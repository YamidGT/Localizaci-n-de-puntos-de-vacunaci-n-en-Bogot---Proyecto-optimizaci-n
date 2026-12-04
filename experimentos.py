"""Corre todos los experimentos del articulo y guarda CSV en resultados/."""
import csv
import os
import sys
import time

import numpy as np

from pmediana import (capacidad, instancia_bogota, instancia_sintetica, resolver_exacto,
                      simulated_annealing)

os.makedirs("resultados", exist_ok=True)
nombres, dem, dist = instancia_bogota()
N_SA = 20


def guardar(nombre, filas):
    with open(f"resultados/{nombre}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)


def exp_bogota():
    """E1: comparacion exacto vs SA en las 20 localidades, factor de capacidad 1.2."""
    filas = []
    for p in range(3, 9):
        cap = capacidad(dem, p, 1.2)
        ex = resolver_exacto(dem, dist, p, cap)
        rel = resolver_exacto(dem, dist, p, cap, relajado=True)
        objs, tiempos, fact, mismo = [], [], 0, 0
        for s in range(N_SA):
            r = simulated_annealing(dem, dist, p, cap, s)
            objs.append(r["objetivo"])
            tiempos.append(r["tiempo"])
            fact += r["factible"]
            mismo += (r["abiertas"] == ex["abiertas"])
        objs = np.array(objs)
        filas.append({
            "p": p, "cap": round(cap), "exacto_km_medio": ex["objetivo"] / dem.sum(), "exacto_t": ex["tiempo"],
            "exacto_abiertas": "|".join(nombres[j] for j in ex["abiertas"]),
            "lp_km_medio": rel["objetivo"] / dem.sum(), "lp_dual_p": rel["dual_p"] / dem.sum(),
            "sa_km_medio_mejor": objs.min() / dem.sum(), "sa_km_medio_prom": objs.mean() / dem.sum(),
            "sa_km_medio_peor": objs.max() / dem.sum(), "sa_brecha_prom_pct": 100 * (objs.mean() / ex["objetivo"] - 1),
            "sa_t_prom": float(np.mean(tiempos)), "sa_factibles": fact, "sa_mismo_conjunto": mismo, "corridas": N_SA,
        })
        print("E1 p", p, filas[-1]["sa_brecha_prom_pct"], flush=True)
    guardar("e1_bogota", filas)


def exp_sensibilidad():
    """E2: p x factor de capacidad. Decision (localidades abiertas) del modelo exacto."""
    filas = []
    for factor in (1.1, 1.2, 1.5, 2.0):
        for p in range(3, 9):
            cap = capacidad(dem, p, factor)
            ex = resolver_exacto(dem, dist, p, cap)
            fila = {"factor": factor, "p": p, "cap": round(cap), "estado": ex["estado"]}
            if "objetivo" in ex:
                fila["km_medio"] = ex["objetivo"] / dem.sum()
                fila["abiertas"] = "|".join(nombres[j] for j in ex["abiertas"])
            filas.append(fila)
    guardar("e2_sensibilidad", filas)
    # sensibilidad de la demanda: escala de la demanda con capacidad fija en el valor base (p=5, factor 1.2)
    filas = []
    p = 5
    cap0 = capacidad(dem, p, 1.2)
    for esc in (0.8, 0.9, 1.0, 1.1, 1.2, 1.3):
        d2 = dem * esc
        ex = resolver_exacto(d2, dist, p, cap0, limite=60)
        fila = {"escala_demanda": esc, "estado": ex["estado"], "t": ex["tiempo"],
                "optimo_probado": ex.get("optimo_probado", False)}
        if "objetivo" in ex:
            fila["km_medio"] = ex["objetivo"] / d2.sum()
            fila["abiertas"] = "|".join(nombres[j] for j in ex["abiertas"])
        filas.append(fila)
        print("E2b", fila, flush=True)
    guardar("e2b_demanda", filas)


def exp_escala():
    """E3: instancias sinteticas de tamano creciente, p = n/10, factor 1.2, limite 60 s por metodo."""
    filas = []
    for n in (30, 60, 100, 150, 200):
        for semilla in (11, 12):
            d, ds = instancia_sintetica(n, semilla)
            p = n // 10
            cap = capacidad(d, p, 1.2)
            t0 = time.perf_counter()
            rel = resolver_exacto(d, ds, p, cap, relajado=True)
            t_rel = time.perf_counter() - t0
            ex = resolver_exacto(d, ds, p, cap, limite=60)
            objs, tiempos, fact = [], [], 0
            for s in range(5):
                r = simulated_annealing(d, ds, p, cap, s, limite=60)
                objs.append(r["objetivo"] if r["factible"] else np.nan)
                tiempos.append(r["tiempo"])
                fact += r["factible"]
            sa_mejor = np.nanmin(objs) if fact else np.nan
            fila = {"n": n, "semilla": semilla, "p": p, "cota_lp": rel["objetivo"], "t_lp": t_rel,
                    "exacto_obj": ex.get("objetivo", np.nan), "exacto_t": ex["tiempo"],
                    "exacto_optimo_probado": ex.get("optimo_probado", False),
                    "sa_mejor": sa_mejor, "sa_prom": np.nanmean(objs) if fact else np.nan,
                    "sa_t_prom": float(np.mean(tiempos)), "sa_factibles": fact}
            filas.append(fila)
            print("E3", n, semilla, fila, flush=True)
            guardar("e3_escala", filas)


if __name__ == "__main__":
    which = sys.argv[1:] or ["bogota", "sens", "escala"]
    if "bogota" in which:
        exp_bogota()
    if "sens" in which:
        exp_sensibilidad()
    if "escala" in which:
        exp_escala()
