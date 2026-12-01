# Carga del mapa y conversión de coordenadas (lo usan todos los componentes)
# El grafo es dirigido: los vértices son intersecciones o finales de calle y
# las aristas son tramos de calle en un sentido.

import os
import osmnx as ox
from pyproj import Transformer

# Centro del mapa (lat, lon): City Hall de Los Ángeles
CENTRO = (34.0537, -118.2427)

# Distancia en metros alrededor del centro. Necesitamos parejas de nodos a más
# de 5000 m (componente 2), así que debe ser bastante mayor a 5 km.
# Con 10 km el grafo es enorme y DFS/IDDFS me tardaban muchísimo; 8 km es un buen punto medio.
DISTANCIA = 8000

ARCHIVO_GRAFO = os.path.join('datos', 'grafo_proyectado.graphml')


# Lee el grafo guardado. Si no existe, lo descarga y lo guarda.
def cargar_grafo():
    if os.path.exists(ARCHIVO_GRAFO):
        print('Leyendo grafo guardado en', ARCHIVO_GRAFO)
        # En el archivo lat y lon se guardan como texto
        return ox.load_graphml(ARCHIVO_GRAFO, node_dtypes={'lat': float, 'lon': float})

    print('Descargando grafo de OpenStreetMap (puede tardar unos minutos)...')
    G = ox.graph_from_point(CENTRO, dist=DISTANCIA, network_type='drive')

    # Agrega a cada arista la velocidad (km/h) y el tiempo (s)
    G = ox.routing.add_edge_speeds(G)
    G = ox.routing.add_edge_travel_times(G)

    # Guardamos lat y lon porque al proyectar se reemplazan por metros
    for _, datos in G.nodes(data=True):
        datos['lat'] = datos['y']
        datos['lon'] = datos['x']

    # Pasa de grados a metros (UTM) para poder usar distancia euclidiana
    G = ox.project_graph(G)

    os.makedirs('datos', exist_ok=True)
    ox.save_graphml(G, ARCHIVO_GRAFO)
    print('Grafo guardado en', ARCHIVO_GRAFO)
    return G


# Conversor de GPS (EPSG:4326) a las coordenadas del grafo
def crear_conversor(G):
    return Transformer.from_crs('EPSG:4326', G.graph['crs'], always_xy=True)


def latlon_a_xy(conversor, lat, lon):
    return conversor.transform(lon, lat)   # primero va la longitud porque es x


# Lista de vértices como (x, y, id)
def puntos_del_grafo(G):
    puntos = []
    for id_vertice, datos in G.nodes(data=True):
        puntos.append((datos['x'], datos['y'], id_vertice))
    return puntos
