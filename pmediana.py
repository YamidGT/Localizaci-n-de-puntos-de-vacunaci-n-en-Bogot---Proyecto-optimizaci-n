"""p-mediana capacitada con asignacion unica: modelo exacto (PuLP/CBC) y Simulated Annealing."""
import math
import time

import numpy as np
import pulp

# Poblacion y punto de referencia de cada localidad (ver datos_bogota.csv y la seccion de datos del articulo)
LOCALIDADES = [
    ("Usaquen", 503767, 4.69516667, -74.031),
    ("Chapinero", 139701, 4.64583333, -74.06333333),
    ("Santa Fe", 109195, 4.61388889, -74.07861111),
    ("San Cristobal", 402554, 4.56472222, -74.08333333),
    ("Usme", 457302, 4.47097222, -74.12533333),
    ("Tunjuelito", 217139, 4.58222222, -74.13194444),
    ("Bosa", 681234, 4.60991667, -74.18475),
    ("Kennedy", 1092110, 4.64361111, -74.15333333),
    ("Fontibon", 395122, 4.67336111, -74.14480556),
    ("Engativa", 891530, 4.71533333, -74.14180556),
    ("Suba", 1124692, 4.741, -74.084),
    ("Barrios Unidos", 243874, 4.67861111, -74.07861111),
    ("Teusaquillo", 153133, 4.67055556, -74.09305556),
    ("Los Martires", 99423, 4.60444444, -74.09),
    ("Antonio Narino", 111637, 4.591655, -74.106505),
    ("Puente Aranda", 257242, 4.6125, -74.10666667),
    ("La Candelaria", 24088, 4.59172222, -74.07413056),
    ("Rafael Uribe Uribe", 374246, 4.57972222, -74.1175),
    ("Ciudad Bolivar", 733859, 4.53611111, -74.13888889),
    ("Sumapaz", 6529, 4.02666667, -74.245),
]


def haversine_matrix(lat, lon):
    r = 6371.0
    la, lo = np.radians(lat), np.radians(lon)
    dla = la[:, None] - la[None, :]
    dlo = lo[:, None] - lo[None, :]
    a = np.sin(dla / 2) ** 2 + np.cos(la)[:, None] * np.cos(la)[None, :] * np.sin(dlo / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def instancia_bogota():
    nombres = [t[0] for t in LOCALIDADES]
    dem = np.array([t[1] for t in LOCALIDADES], dtype=float)
    dist = haversine_matrix(np.array([t[2] for t in LOCALIDADES]), np.array([t[3] for t in LOCALIDADES]))
    return nombres, dem, dist


def instancia_sintetica(n, semilla, lado=30.0):
    """n puntos uniformes en un cuadrado de lado km, demanda lognormal (cola pesada como la poblacion real)."""
    rng = np.random.default_rng(semilla)
    xy = rng.uniform(0, lado, size=(n, 2))
    dem = np.round(rng.lognormal(mean=0.0, sigma=0.8, size=n) * 1000.0)
    dist = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1))
    return dem, dist


def capacidad(dem, p, factor):
    return factor * dem.sum() / p


# ---------------------------------------------------------------- exacto
def resolver_exacto(dem, dist, p, cap, limite=None, relajado=False, fijas=None):
    """Devuelve dict con estado, objetivo, cota, abiertas, asignacion, tiempo.
    relajado: relajacion lineal (y, x continuas). fijas: lista de instalaciones abiertas fijadas (solo asignacion)."""
    n = len(dem)
    cat = pulp.LpContinuous if relajado else pulp.LpBinary
    m = pulp.LpProblem("pmediana", pulp.LpMinimize)
    y = [pulp.LpVariable(f"y{j}", 0, 1, cat) for j in range(n)]
    x = [[pulp.LpVariable(f"x{i}_{j}", 0, 1, cat) for j in range(n)] for i in range(n)]
    m += pulp.lpSum(dem[i] * dist[i][j] * x[i][j] for i in range(n) for j in range(n))
    for i in range(n):
        m += pulp.lpSum(x[i][j] for j in range(n)) == 1, f"asig{i}"
    for j in range(n):
        m += pulp.lpSum(dem[i] * x[i][j] for i in range(n)) <= cap * y[j], f"cap{j}"
    for i in range(n):
        for j in range(n):
            m += x[i][j] <= y[j]
    m += pulp.lpSum(y) == p, "cardinalidad"
    if fijas is not None:
        for j in range(n):
            m += y[j] == (1 if j in fijas else 0)
    solver = pulp.PULP_CBC_CMD(msg=False, timeLimit=limite, gapRel=0.0) if limite else pulp.PULP_CBC_CMD(msg=False, gapRel=0.0)
    t0 = time.perf_counter()
    m.solve(solver)
    t = time.perf_counter() - t0
    estado = pulp.LpStatus[m.status]
    res = {"estado": estado, "tiempo": t}
    if m.sol_status in (pulp.LpSolutionOptimal, pulp.LpSolutionIntegerFeasible) or estado == "Optimal":
        if estado == "Infeasible":
            return res
        res["objetivo"] = pulp.value(m.objective)
        if relajado:
            res["dual_p"] = m.constraints["cardinalidad"].pi
            res["duales_cap"] = [m.constraints[f"cap{j}"].pi for j in range(n)]
        res["abiertas"] = sorted(j for j in range(n) if y[j].value() is not None and y[j].value() > 0.5)
        res["optimo_probado"] = (m.sol_status == pulp.LpSolutionOptimal)
    return res


# ---------------------------------------------------------------- SA
def costo_asignacion_voraz(abiertas, dem, dist, cap, orden, penal):
    """Asignacion voraz: clientes de mayor a menor demanda al punto abierto mas cercano con capacidad.
    Si no cabe, va al punto con mas holgura y se penaliza el exceso. Devuelve (costo penalizado, costo real, factible)."""
    ab = np.asarray(abiertas)
    resid = np.full(len(ab), cap)
    total = 0.0
    exceso = 0.0
    for i in orden:
        d = dist[i, ab]
        ok = resid >= dem[i]
        if ok.any():
            k = np.where(ok, d, np.inf).argmin()
        else:
            k = resid.argmax()
            exceso += dem[i] - resid[k]
        resid[k] -= dem[i]
        total += dem[i] * d[k]
    return total + penal * exceso, total, exceso <= 1e-9


def simulated_annealing(dem, dist, p, cap, semilla, alfa=0.95, pasos_por_nivel=None, t_fin_rel=1e-3, limite=None):
    rng = np.random.default_rng(semilla)
    n = len(dem)
    orden = np.argsort(-dem)
    penal = 10.0 * dist.max()  # costo por unidad de demanda en exceso
    L = pasos_por_nivel or max(50, 3 * n)

    def evaluar(ab):
        return costo_asignacion_voraz(ab, dem, dist, cap, orden, penal)

    t0 = time.perf_counter()
    actual = list(rng.choice(n, size=p, replace=False))
    f_act, real_act, fact_act = evaluar(actual)
    mejor, f_mej, real_mej, fact_mej = list(actual), f_act, real_act, fact_act

    # temperatura inicial: aceptar ~80 % de los empeoramientos tipicos
    deltas = []
    for _ in range(40):
        cand = list(actual)
        k = rng.integers(p)
        nuevo = rng.choice([j for j in range(n) if j not in cand])
        cand[k] = nuevo
        deltas.append(abs(evaluar(cand)[0] - f_act))
    T = -np.mean(deltas) / math.log(0.8)
    T_fin = T * t_fin_rel
    evals = 0
    while T > T_fin:
        for _ in range(L):
            k = rng.integers(p)
            libres = [j for j in range(n) if j not in actual]
            nuevo = libres[rng.integers(len(libres))]
            cand = list(actual)
            cand[k] = nuevo
            f_c, real_c, fact_c = evaluar(cand)
            evals += 1
            d = f_c - f_act
            if d <= 0 or rng.random() < math.exp(-d / T):
                actual, f_act, real_act, fact_act = cand, f_c, real_c, fact_c
                if f_act < f_mej:
                    mejor, f_mej, real_mej, fact_mej = list(actual), f_act, real_act, fact_act
        T *= alfa
        if limite and time.perf_counter() - t0 > limite:
            break
    return {"abiertas": sorted(int(j) for j in mejor), "objetivo": real_mej, "factible": fact_mej,
            "tiempo": time.perf_counter() - t0, "evaluaciones": evals}
