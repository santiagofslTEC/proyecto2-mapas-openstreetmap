"""Capas del mapa en coordenadas UTM para el experimento y la interfaz."""

import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon
import osmnx as ox

from emergencias import tipo_centro

FONDO = '#14243a'
CALLES = '#bccadb'
HOSPITAL = '#ff8991'
CENTRO = '#77e2d3'
ORIGEN = '#61dfa6'
DESTINO = '#ff9d65'
RUTA = '#ffdf70'


def mapa_base(ax, G, area):
    ox.plot_graph(G, ax=ax, node_size=0, edge_color=CALLES, edge_alpha=0.52,
                  edge_linewidth=0.55, bgcolor=FONDO, show=False, close=False)
    ax.set_facecolor(FONDO)
    xmin, ymin, xmax, ymax = area.bounds
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_navigate(True)


def capa_voronoi(ax, regiones, alpha=0.39, destacar=False):
    poligonos, colores = [], []
    paleta = plt.get_cmap('tab20').colors
    for indice, region in enumerate(regiones):
        geometria = region['geometria']
        partes = (geometria,) if geometria.geom_type == 'Polygon' else geometria.geoms
        for parte in partes:
            if parte.geom_type == 'Polygon':
                poligonos.append(Polygon(parte.exterior.coords))
                colores.append(paleta[(7 * indice) % len(paleta)])
    capa = PatchCollection(poligonos, facecolors='#4bcbbd' if destacar else colores,
                           edgecolors='#a6fff2' if destacar else '#dae7f4',
                           alpha=alpha, linewidths=2.5 if destacar else 0.8,
                           zorder=0.9 if destacar else 0.8)
    ax.add_collection(capa)
    return capa


def marcar_centros(ax, centros, clasificar=tipo_centro):
    artistas = []
    for es_hospital, color, marca, tamano in [(True, HOSPITAL, 'P', 63),
                                              (False, CENTRO, 'o', 22)]:
        seleccion = [c for c in centros if (clasificar(c) == 'Hospital') == es_hospital]
        artistas.append(ax.scatter([c['x'] for c in seleccion], [c['y'] for c in seleccion],
                                   marker=marca, s=tamano, c=color, edgecolors=FONDO,
                                   linewidths=0.65, zorder=3))
    return artistas


def aristas_ruta(G, ruta):
    for u, v in zip(ruta, ruta[1:]):
        yield u, v, min(G[u][v].values(), key=lambda datos: datos['length'])


def dibujar_ruta(ax, G, ruta):
    segmentos = []
    for u, v, arista in aristas_ruta(G, ruta):
        if 'geometry' in arista:
            segmentos.append(arista['geometry'].coords)
        else:
            segmentos.append([(G.nodes[n]['x'], G.nodes[n]['y']) for n in (u, v)])
    borde = LineCollection(segmentos, colors=FONDO, linewidths=7, zorder=4)
    linea = LineCollection(segmentos, colors=RUTA, linewidths=3.3, zorder=5)
    ax.add_collection(borde)
    ax.add_collection(linea)
    return [borde, linea]


def marcador(ax, x, y, color, marca='o'):
    return ax.scatter(x, y, s=95, marker=marca, c=color, edgecolors=FONDO,
                      linewidths=1.5, zorder=6)


def simbolos_leyenda(con_ruta=False, con_centros=True, con_voronoi=True, ruta_label='Ruta A*'):
    simbolos = []
    if con_centros:
        simbolos.extend([
            Line2D([], [], marker='P', color=HOSPITAL, linestyle='', label='Hospital en OSM'),
            Line2D([], [], marker='o', color=CENTRO, linestyle='', label='Otro centro de salud'),
        ])
    if con_voronoi:
        simbolos.append(Patch(facecolor='#a98ad7', alpha=0.55, label='Regiones de Voronoi'))
    if con_ruta:
        simbolos.extend([
            Line2D([], [], marker='o', color=ORIGEN, linestyle='', label='Origen en la red'),
            Line2D([], [], marker='D', color=DESTINO, linestyle='', label='Destino en la red'),
            Line2D([], [], color=RUTA, linewidth=3, label=ruta_label),
        ])
    return simbolos
