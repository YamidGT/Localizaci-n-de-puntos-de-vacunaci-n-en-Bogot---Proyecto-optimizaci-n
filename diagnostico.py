"""Diagnostico: la brecha de SA viene de la busqueda o de la asignacion voraz?
Para cada p: (a) costo voraz del conjunto optimo exacto; (b) costo con asignacion exacta del conjunto que halla SA."""
import csv

import numpy as np

from pmediana import (capacidad, costo_asignacion_voraz, instancia_bogota, resolver_exacto,
                      simulated_annealing)

nombres, dem, dist = instancia_bogota()
orden = np.argsort(-dem)
filas = []
for p in range(3, 9):
    cap = capacidad(dem, p, 1.2)
    ex = resolver_exacto(dem, dist, p, cap)
    sa = simulated_annealing(dem, dist, p, cap, 0)
    _, voraz_sobre_opt, fact = costo_asignacion_voraz(ex["abiertas"], dem, dist, cap, orden, 10 * dist.max())
    asig_exacta_sa = resolver_exacto(dem, dist, p, cap, fijas=set(sa["abiertas"]))
    filas.append({
        "p": p,
        "opt_exacto": ex["objetivo"] / dem.sum(),
        "voraz_sobre_conjunto_optimo": voraz_sobre_opt / dem.sum(),
        "voraz_factible": fact,
        "sa_voraz": sa["objetivo"] / dem.sum(),
        "sa_conjunto_con_asignacion_exacta": asig_exacta_sa["objetivo"] / dem.sum(),
        "sa_mismo_conjunto_que_exacto": sa["abiertas"] == ex["abiertas"],
    })
    print(filas[-1], flush=True)
with open("resultados/diagnostico.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
    w.writeheader()
    w.writerows(filas)
