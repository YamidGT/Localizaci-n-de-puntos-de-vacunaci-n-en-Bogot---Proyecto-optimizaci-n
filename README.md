# Localización de puntos de vacunación en Bogotá

Proyecto final de Optimización (Universidad Nacional de Colombia, Sede Bogotá, 2026-2S).

Se modela la elección de los puntos de vacunación entre las 20 localidades de Bogotá como un problema **p-mediana capacitado con asignación única** y se compara su solución con **programación entera exacta** (Branch & Bound con PuLP/CBC) y con **recocido simulado**. Incluye análisis de sensibilidad a p, a la capacidad y a la demanda.

**Autores:** Yamid Alfonso González Torres, Laura Vanesa Álvarez Lafont, Juan David Buitrago Salazar y Rafael Otero Erazo.

## Contenido

| Archivo / carpeta | Descripción |
|---|---|
| `articulo.pdf`, `articulo.docx`, `articulo.tex` | Artículo (formato IEEE, dos columnas) |
| `pmediana.py` | Datos, modelo exacto (PuLP/CBC) y recocido simulado |
| `experimentos.py` | Experimentos: 20 localidades, sensibilidad e instancias sintéticas |
| `diagnostico.py` | Diagnóstico de la brecha del SA (búsqueda frente a asignación voraz) |
| `make_figs.py` | Genera las figuras a partir de `resultados/` |
| `construir_docx.py` | Convierte `articulo.tex` a `articulo.docx` |
| `resultados/` | Resultados de los experimentos en CSV |
| `figuras/` | Figuras del artículo |
| `matriz_literatura.md` | Referencias, con DOI verificados |

## Cómo reproducir

```bash
python -m venv venv
venv/Scripts/activate        # en Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python experimentos.py bogota sens   # 20 localidades y sensibilidad
python diagnostico.py                # diagnóstico del SA
python experimentos.py escala        # instancias sintéticas (varios minutos)
python make_figs.py                  # figuras
```

Los tiempos dependen del equipo. El método exacto usa el CBC que trae PuLP, con un límite de 60 s en las instancias sintéticas.

## Datos

La población por localidad y las coordenadas de referencia provienen de la tabla de localidades de Bogotá de Wikipedia (que cita a El Espectador). No se contrastaron con las proyecciones oficiales del DANE, así que los resultados ilustran el método y no deben leerse como cifras oficiales. La capacidad de cada punto (Q = f·W/p) es un supuesto.

## Resultados principales

- En las 20 localidades el método exacto resuelve en menos de 0,4 s. El SA iguala el valor óptimo en 2 de 6 valores de p y queda entre 1,2 % y 5,6 % por encima en los demás; la diferencia viene de la asignación voraz y no de la búsqueda.
- En instancias sintéticas de hasta 200 clientes con límite de 60 s, el SA no superó al método exacto.
- Kennedy, Suba y Ciudad Bolívar abren en las 23 configuraciones factibles. Reducir la holgura de capacidad de 1,2 a 1,1 cambia una localidad y encarece la solución un 16 %.
