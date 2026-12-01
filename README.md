# Proyecto 2: Mapas con OpenStreetMap

Análisis y diseño de algoritmos avanzados. Zona: 8 km hacia cada lado del City Hall de Los Ángeles
(14,443 vértices y 41,335 aristas).

## Instalación

Usamos Python 3.13. En Mac:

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
```

- `componente1_kdtree.py` reemplaza la tabla y el mapa de `resultados/`. Los tiempos cambian en cada
  corrida, así que si se vuelve a correr hay que actualizar el reporte.
- `banco_pruebas.py` reemplaza los archivos `banco_*` de `resultados/`. También cambian sus tiempos.
- `visualizar_kdtree.py` reemplaza las figuras `kdtree_*.png`, pero no cambia los tiempos.
- **No hay que borrar `datos/`.** Ahí está el mapa que usamos todos. Si se descarga otra vez, los
  vértices pueden cambiar porque OpenStreetMap se actualiza.

## Archivos

| Archivo | Qué hace | Estado |
|---|---|---|
| `mapa.py` | Carga el mapa y convierte coordenadas (lo usan todos los componentes) | listo |
| `kdtree.py` | Árbol KD, vecino más cercano y búsqueda exhaustiva | listo |
| `componente1_kdtree.py` | Experimento del componente 1 | listo |
| `banco_pruebas.py` | Compara tamaños de mapa y tipos de consulta | listo |
| `visualizar_kdtree.py` | Figuras del árbol KD | listo |
| `validar_kdtree.py` | Pruebas del árbol KD | listo |
| `busquedas.py` | Componente 2: algoritmos de búsqueda | pendiente |
| `componente2_rutas.py` | Componente 2: 7 algoritmos en 15 parejas | pendiente |
| `emergencias.py` | Componente 3: hospitales, Voronoi y ruta | pendiente |
| `componente3_emergencias.py` | Componente 3: evaluación | pendiente |
| `interfaz.py` | Puntos extra: elegir origen y destino, con Voronoi | pendiente |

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
