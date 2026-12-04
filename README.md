# Proyecto 2: Mapas con OpenStreetMap

Análisis y diseño de algoritmos avanzados. Zona: 8 km hacia cada lado del City Hall de Los Ángeles
(14,443 vértices y 41,335 aristas).

## Estado actual

- **Componente 1 terminado:** búsqueda del vértice más cercano con KD-Tree.
- **Componente 2 terminado:** BFS, DFS, UCS, IDDFS, búsqueda bidireccional, Greedy y A*, con pruebas
  oficiales sobre 15 parejas de nodos.
- **Componente 3 terminado:** centros de salud de OSM, regiones de Voronoi, rutas con A* y evaluación
  reproducible sobre 20 ubicaciones.
- **Interfaz interactiva:** planeador por clics y consulta del centro asignado por Voronoi.

## Instalación

Usamos Python 3.13. `pyproj` está fijado en `3.7.2`, versión probada con OSMnx 2.2.0 y el
resto de las dependencias. En la Mac de pruebas, `3.8.0` intentó compilarse y requirió PROJ
del sistema. En Mac:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

En Windows (PowerShell):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Cómo correr

Hay que correr los archivos desde la carpeta del proyecto, con el entorno activado:

```bash
python componente1_kdtree.py   # experimento
python banco_pruebas.py        # tamaños de mapa y tipos de consulta
python validar_kdtree.py       # pruebas
python visualizar_kdtree.py    # figuras
python componente2_rutas.py    # experimento oficial de rutas
python componente3_emergencias.py  # evaluación de emergencias
python interfaz.py                 # mapa interactivo
```

- `componente1_kdtree.py` reemplaza la tabla y el mapa de `resultados/`. Los tiempos cambian en cada
  corrida, así que si se vuelve a correr hay que actualizar el reporte.
- `banco_pruebas.py` reemplaza los archivos `banco_*` de `resultados/`. También cambian sus tiempos.
- `visualizar_kdtree.py` reemplaza las figuras `kdtree_*.png`, pero no cambia los tiempos.
- `componente2_rutas.py` reemplaza `componente2_rutas.csv` y las figuras `componente2_*.png`.
- `componente3_emergencias.py` genera su CSV, resumen y figuras con prefijo `componente3_`.
- `interfaz.py` permite elegir origen y destino en el planeador o una ubicación en emergencias.
  Usa la rueda para acercar y la barra de Matplotlib para desplazar el mapa. Los centros se asignan
  por proximidad geométrica. La capacidad médica queda fuera del cálculo.
- Para abrir la interfaz se necesita un entorno gráfico. Con `datos/grafo_proyectado.graphml` y
  `datos/centros_salud.json` presentes, la interfaz y la evaluación del componente 3 funcionan sin
  Internet. El área de servicio es el rectángulo UTM que contiene los vértices. Si el centro
  asignado es inalcanzable en el grafo dirigido, la interfaz conserva el centro y muestra el estado.
- **No hay que borrar `datos/`.** Ahí está el mapa que usamos todos. Si se descarga otra vez, los
  vértices pueden cambiar porque OpenStreetMap se actualiza.

**Los experimentos oficiales ya fueron ejecutados. No hay que volver a correr
`componente1_kdtree.py`, `banco_pruebas.py` ni `componente2_rutas.py` salvo que el equipo decida
repetir las mediciones y actualizar también el reporte.** Los tiempos cambian entre ejecuciones y
estos programas sobrescriben resultados existentes.

## Archivos

| Archivo | Qué hace | Estado |
|---|---|---|
| `mapa.py` | Carga el mapa y convierte coordenadas (lo usan todos los componentes) | listo |
| `kdtree.py` | Árbol KD, vecino más cercano y búsqueda exhaustiva | listo |
| `componente1_kdtree.py` | Experimento del componente 1 | listo |
| `banco_pruebas.py` | Compara tamaños de mapa y tipos de consulta | listo |
| `visualizar_kdtree.py` | Figuras del árbol KD | listo |
| `validar_kdtree.py` | Pruebas del árbol KD | listo |
| `busquedas.py` | Componente 2: siete algoritmos y utilidades para rutas | listo |
| `componente2_rutas.py` | Componente 2: 7 algoritmos en 15 parejas y gráficas | listo |
| `emergencias.py` | Componente 3: centros de salud, Voronoi y ruta | listo |
| `datos/centros_salud.json` | Caché de establecimientos de OpenStreetMap | listo |
| `componente3_emergencias.py` | Evaluación reproducible con A* y UCS | listo |
| `visualizacion_emergencias.py` | Capas compartidas por el experimento y la interfaz | listo |
| `interfaz.py` | Planeador y emergencias en un mapa interactivo | listo |

## Cómo usar el componente 1 en los demás

Para encontrar el vértice más cercano a una ubicación:

```python
import kdtree
import mapa

G = mapa.cargar_grafo()
conversor = mapa.crear_conversor(G)
raiz = kdtree.construir_kd(mapa.puntos_del_grafo(G))   # solo una vez

q = mapa.latlon_a_xy(conversor, 34.0537, -118.2427)
punto, distancia = kdtree.vecino_mas_cercano(raiz, q)
id_vertice = punto[2]                                  # punto = (x, y, id)
```

`id_vertice` es el ID del vértice en el grafo `G`. Cada arista tiene `length` (metros),
`speed_kph` (km/h) y `travel_time` (segundos).

## Componente 2: planeación de rutas

`busquedas.py` contiene los algoritmos reutilizables. Todos reciben el grafo dirigido y los IDs de
los nodos de origen y destino. Regresan una lista de IDs desde el origen hasta el destino, o `None`
si no existe una ruta.

Se usan seis funciones de SimpleAI y una implementación propia:

| Algoritmo | Implementación | Qué prioriza |
|---|---|---|
| BFS | `simpleai.search.breadth_first` | Menor número de aristas |
| DFS | `simpleai.search.depth_first` | Profundidad; no garantiza una ruta corta |
| UCS | `simpleai.search.uniform_cost` | Menor suma de `length` |
| IDDFS | `simpleai.search.iterative_limited_depth_first` | Menor número de aristas si termina |
| Greedy Best-First | `simpleai.search.greedy` | Heurística hacia el destino |
| A* | `simpleai.search.astar` | Costo acumulado más heurística |
| Bidireccional | Implementación manual con dos colas | Menor número de aristas |

### Funciones disponibles en `busquedas.py`

| Función | Parámetros | Regresa |
|---|---|---|
| `buscar_bfs(grafo, origen, destino)` | Grafo e IDs de nodos | Ruta o `None` |
| `buscar_dfs(grafo, origen, destino)` | Grafo e IDs de nodos | Ruta o `None` |
| `buscar_ucs(grafo, origen, destino)` | Grafo e IDs de nodos | Ruta óptima por metros o `None` |
| `buscar_iddfs(grafo, origen, destino)` | Grafo e IDs de nodos | Ruta de menor profundidad o `None` |
| `buscar_bidireccional(grafo, origen, destino)` | Grafo e IDs de nodos | Ruta de menor profundidad o `None` |
| `buscar_greedy(grafo, origen, destino)` | Grafo e IDs de nodos | Ruta o `None` |
| `buscar_astar(grafo, origen, destino)` | Grafo e IDs de nodos | Ruta óptima por metros o `None` |
| `longitud_ruta(grafo, ruta)` | Grafo y lista de IDs | Longitud en metros; `None` si la ruta no existe o contiene una arista inválida |
| `ruta_valida(grafo, ruta, origen, destino)` | Grafo, ruta y extremos esperados | `True` o `False` |
| `ruta_de_solucion(solucion)` | Nodo solución de SimpleAI | Lista de IDs o `None` |

`ProblemaRuta(grafo, origen, destino)` hereda de `SearchProblem`. Sus estados son IDs de nodos y
define `actions`, `result`, `is_goal`, `cost` y `heuristic` para que SimpleAI pueda recorrer el mapa.
Normalmente los demás componentes deben usar las funciones `buscar_*`, no llamar estos métodos
directamente.

### Ejemplo: coordenadas GPS, KD-Tree y A*

Este ejemplo usa una pareja real de las pruebas oficiales:

```python
import busquedas
import kdtree
import mapa

G = mapa.cargar_grafo()
conversor = mapa.crear_conversor(G)
raiz = kdtree.construir_kd(mapa.puntos_del_grafo(G))   # construir una sola vez

# Coordenadas en orden (latitud, longitud)
gps_origen = (34.0029135, -118.2731891)
gps_destino = (34.0075222, -118.2613233)

q_origen = mapa.latlon_a_xy(conversor, gps_origen[0], gps_origen[1])
q_destino = mapa.latlon_a_xy(conversor, gps_destino[0], gps_destino[1])

punto_origen, _ = kdtree.vecino_mas_cercano(raiz, q_origen)
punto_destino, _ = kdtree.vecino_mas_cercano(raiz, q_destino)
origen = punto_origen[2]
destino = punto_destino[2]

ruta = busquedas.buscar_astar(G, origen, destino)
if busquedas.ruta_valida(G, ruta, origen, destino):
    print('Nodos de la ruta:', ruta)
    print('Longitud:', busquedas.longitud_ruta(G, ruta), 'm')
else:
    print('No se encontró una ruta')
```

### Grafo, costos y heurística

- El mapa es un `MultiDiGraph` dirigido. Los algoritmos avanzan por `successors`; la mitad que sale
  del destino en la búsqueda bidireccional recorre `predecessors`. Así se respetan sentidos únicos.
- Puede haber varias aristas entre dos nodos. El costo y la longitud de una ruta siempre usan la
  arista paralela con el menor `length`.
- El costo de UCS y A* es `length`, en metros. `travel_time` y `speed_kph` existen, pero no se usan
  como costo en el componente 2.
- Greedy y A* usan la distancia euclidiana entre coordenadas proyectadas `x/y`. Un pequeño factor de
  escala corrige la diferencia entre UTM y `length`, por lo que la heurística permanece admisible y
  consistente. El factor se calcula una vez y se guarda en `G.graph['_factor_heuristica']`.
- No se usan funciones de NetworkX u OSMnx que resuelvan directamente las búsquedas.

IDDFS usa `graph_search=False` porque SimpleAI puede descartar una llegada menos profunda cuando
marca estados repetidos globalmente. Cada iteración sí tiene un límite de profundidad. Además se
comprueba antes si el destino es alcanzable, porque la función de SimpleAI no termina sola cuando no
hay solución.

### Pruebas y resultados oficiales

El experimento completo se ejecuta con:

```bash
python componente2_rutas.py
```

Usa la semilla 7 y prepara 15 parejas según la distancia recta entre los vértices finales: cinco
cortas (`0 < d <= 1000 m`), cinco medias (`1000 < d <= 5000 m`) y cinco largas (`d > 5000 m`). Los
límites prácticos para generar candidatos son 100–1000 m, 1000–5000 m y 5000–8000 m, pero después de
ajustar cada coordenada con el KD-Tree se vuelve a comprobar el intervalo estricto. También se exige
que las parejas sean distintas y alcanzables, y se verifica que existan exactamente cinco por grupo
antes de medir.

El experimento construye el KD-Tree una sola vez, precalcula el factor de la heurística y mide cada
búsqueda con `time.perf_counter`. IDDFS se ejecuta en otro proceso con un límite de 5 segundos para
distinguir `tiempo agotado` de `sin ruta`. Todas las rutas exitosas se validan; UCS y A* deben
coincidir en costo, BFS y bidireccional deben coincidir en aristas en las 15 consultas, e IDDFS debe
coincidir con ellos cuando termina.

El límite pertenece a `componente2_rutas.py`; `buscar_iddfs` por sí sola no tiene timeout. Para una
aplicación interactiva o una prueba nueva hay que envolverla con un límite externo y registrar el
agotamiento por separado, sin tratarlo como una ruta inexistente.

Genera o reemplaza estos archivos:

- `resultados/componente2_rutas.csv`: 105 filas, una por consulta y algoritmo.
- `resultados/componente2_tiempos.png`: tiempos; usa escala logarítmica.
- `resultados/componente2_longitudes.png`: longitudes de rutas exitosas.
- `resultados/componente2_estados.png`: consultas exitosas y tiempos agotados.
- `resultados/componente2_mapa_rutas.png`: rutas de una pareja sobre el mapa.

Los resultados oficiales actuales son:

| Algoritmo | Exitosas | Tiempo agotado | Tiempo promedio de consultas exitosas |
|---|---:|---:|---:|
| BFS | 15 | 0 | 38.841 ms |
| DFS | 15 | 0 | 408.585 ms |
| UCS | 15 | 0 | 40.283 ms |
| IDDFS | 6 | 9 | 118.212 ms |
| Bidireccional | 15 | 0 | 0.680 ms |
| Greedy | 15 | 0 | 0.498 ms |
| A* | 15 | 0 | 5.102 ms |

En total hubo 96 rutas exitosas. UCS y A* coincidieron en el costo óptimo en las 15 parejas. BFS y
bidireccional coincidieron en el número mínimo de aristas en las 15 consultas; IDDFS también coincidió
en las seis donde terminó. Nueve ejecuciones de IDDFS alcanzaron el límite de 5 segundos y se dejaron
sin longitud ni ruta, en lugar de inventar resultados.

La ejecución corregida se realizó en una MacBook Pro con Apple M5 Pro de 15 núcleos, 24 GB de memoria
y Python 3.13.18. A* mantuvo la optimalidad de UCS y fue 7.90 veces más rápido al comparar los tiempos
promedio (5.102 ms contra 40.283 ms), por lo que sigue siendo la opción predeterminada del planeador.

## Coordenadas y reutilización para el componente 3

- `lat/lon` son coordenadas GPS en grados (`EPSG:4326`). Se usan para datos externos y para APIs como
  geopy, siempre en orden `(latitud, longitud)`.
- `x/y` son coordenadas UTM en metros (`EPSG:32611`). Se usan en el KD-Tree, la heurística, Voronoi,
  distancias euclidianas y dibujos sobre el grafo.
- Para convertir GPS a las coordenadas del grafo se debe usar `mapa.crear_conversor(G)` y
  `mapa.latlon_a_xy(conversor, lat, lon)`. No se deben pasar `x/y` a geopy.
- Conviene conservar tanto `lat/lon` como `x/y` para cada hospital: GPS para fuentes externas y UTM
  para las operaciones geométricas.

Para el componente 3 se puede reutilizar este flujo:

1. Cargar `G` una sola vez con `mapa.cargar_grafo()`.
2. Construir una sola raíz KD con `kdtree.construir_kd(mapa.puntos_del_grafo(G))`.
3. Convertir la ubicación de cada hospital a `x/y` y obtener su nodo con
   `kdtree.vecino_mas_cercano`.
4. Construir las regiones de Voronoi con coordenadas proyectadas.
5. Calcular rutas con `busquedas.buscar_astar` o `busquedas.buscar_ucs` y comprobarlas con
   `ruta_valida` y `longitud_ruta`.

No hay que cambiar la región, descargar otro mapa ni modificar `mapa.py` o `kdtree.py` sin acuerdo
del equipo.

## Trabajo con Git y Pull Requests

Cada componente o cambio debe desarrollarse en una rama independiente, nunca directamente en
`main`. Antes de crearla hay que guardar o revisar cualquier cambio pendiente:

```bash
git status
git switch main
git pull --ff-only
git switch -c componente3-emergencias
```

Hay que revisar `git diff` y ejecutar solo las pruebas necesarias antes de preparar un commit. Los
commits y pushes se hacen únicamente cuando el equipo los autorice. Después se sube la rama y se
abre un Pull Request hacia `main` para revisión; no se hace merge directo sin aprobación. No se deben
incluir `.venv/`, cachés ni resultados regenerados por accidente.

## Notas para la entrevista

- **¿Por qué se convierten las coordenadas a metros?** Latitud y longitud son ángulos. Con UTM
  (EPSG:32611) ya se puede usar la distancia euclidiana en metros.
- **¿Cómo se construye el árbol?** Con `build_kd_tree`, visto en clase. Se alterna entre x y y, se
  divide por la mediana y cada hoja guarda un punto. Si n es par, la mediana es el promedio de los
  dos puntos de en medio.
- **¿Cuánto cuesta construirlo?** Es divide y vencerás. En el peor caso, T(n) = 2T(n/2) + Θ(n log n).
  Por el teorema maestro (caso 2, k = 1), es Θ(n log² n). Para llegar a O(n log n), como en las
  diapositivas, los puntos deben estar ordenados desde antes en cada dimensión.
- **¿Cómo se busca el vecino más cercano?** Primero se baja por el lado donde está el punto. Al
  regresar, solo se revisa el otro lado si el corte está más cerca que el mejor punto encontrado.
  Es la idea de `search_kd_tree` con un círculo en lugar de un rectángulo, más la poda vista en
  ramificación y poda.
- **¿Por qué no basta con la primera hoja?** Puede haber un punto más cercano del otro lado de un
  corte. En el ejemplo de 8 puntos, la primera hoja es H, pero el más cercano es C.
- **¿Por qué se usa `<` y no `<=` en la poda?** Si el corte está a la misma distancia que el mejor
  punto, del otro lado puede haber un empate, pero no un punto mejor.
- **¿Cuánto cuesta cada búsqueda?** Con el árbol es O(log n) en promedio y O(n) en el peor caso. La
  exhaustiva siempre es Θ(n).
- **¿Por qué se divide por posición?** Si hay coordenadas repetidas, así ninguna mitad queda vacía.
  Algunos puntos iguales al corte pueden quedar a la derecha, pero la búsqueda sigue siendo correcta.
- **¿Por qué se repite 100 veces cada búsqueda?** Una búsqueda tarda microsegundos y una sola
  medición varía mucho.
- **¿Qué pasa si crece el mapa?** Con 14.4 veces más vértices, la exhaustiva tardó 14.4 veces más y
  el árbol solo 1.4 veces más.
- **¿Cuándo funciona peor el árbol?** Cuando la consulta está lejos del mapa, porque se puede podar
  menos. Tardó unas 11 veces más que dentro del mapa, pero fue 29 veces más rápido que la exhaustiva.
- **¿Cómo se comprobó?** Coincide con la búsqueda exhaustiva en las 20 coordenadas y en 8,000
  comparaciones del banco de pruebas. También coincide con scipy en 5,000 consultas al azar. Para repetir la prueba con scipy: `python validar_kdtree.py`.
