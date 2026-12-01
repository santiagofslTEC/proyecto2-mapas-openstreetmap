# Experimento del componente 1: árbol KD contra búsqueda exhaustiva
# Cada corrida reemplaza la tabla y el mapa que están en resultados/

import csv
import os
import random
import time

import matplotlib.pyplot as plt
import osmnx as ox

import kdtree
import mapa

# Una sola búsqueda es muy rápida y su tiempo varía mucho, por eso se repite
# y se saca el promedio
REPETICIONES = 100


# Coordenadas al azar dentro del mapa. Con la misma semilla salen las mismas.
def generar_coordenadas(G, cantidad=20, semilla=7):
    lats = [datos['lat'] for _, datos in G.nodes(data=True)]
    lons = [datos['lon'] for _, datos in G.nodes(data=True)]
    random.seed(semilla)
    coordenadas = []
    for _ in range(cantidad):
        lat = random.uniform(min(lats), max(lats))
        lon = random.uniform(min(lons), max(lons))
        coordenadas.append((round(lat, 6), round(lon, 6)))
    return coordenadas


# Mide el tiempo promedio (ms) de una búsqueda. "datos" es la raíz del árbol
# o la lista de puntos, depende de la búsqueda.
def medir(busqueda, datos, q):
    inicio = time.perf_counter()
    for _ in range(REPETICIONES):
        punto, distancia = busqueda(datos, q)
    tiempo = (time.perf_counter() - inicio) / REPETICIONES
    return punto, distancia, tiempo * 1000


# Coordenadas en rojo, su vértice más cercano en azul y el City Hall con estrella
def dibujar_mapa(G, consultas, encontrados, centro):
    fig, ax = ox.plot_graph(G, show=False, close=False, node_size=0,
                            edge_color='#bbbbbb', edge_linewidth=0.4, bgcolor='white')
    for i in range(len(consultas)):
        q, punto = consultas[i], encontrados[i]
        ax.plot([q[0], punto[0]], [q[1], punto[1]], color='black', linewidth=0.8)
        ax.scatter(q[0], q[1], c='red', s=25, zorder=3)
        ax.scatter(punto[0], punto[1], c='blue', s=25, zorder=3)
        ax.annotate(str(i + 1), q, fontsize=8, xytext=(3, 3), textcoords='offset points')
    ax.scatter(centro[0], centro[1], marker='*', s=200, c='#f2a600', edgecolors='black',
               zorder=4, label='City Hall (centro del mapa)')
    ax.legend(loc='lower center', bbox_to_anchor=(0.5, -0.06), frameon=False, fontsize=8)
    ax.set_title('Los Ángeles: coordenadas (rojo) y vértice más cercano (azul)', fontsize=10)
    fig.savefig('resultados/componente1_mapa.png', dpi=200, bbox_inches='tight')
    plt.close(fig)


def main():
    G = mapa.cargar_grafo()
    puntos = mapa.puntos_del_grafo(G)
    conversor = mapa.crear_conversor(G)
    print(f'Vértices: {len(puntos)}   Aristas: {G.number_of_edges()}')

    # Tiempo de construcción
    inicio = time.perf_counter()
    raiz = kdtree.construir_kd(puntos)
    t_construccion = time.perf_counter() - inicio

    # Cada coordenada se busca con los dos métodos
    filas, consultas, encontrados = [], [], []
    total_kd = total_ex = 0
    for i, (lat, lon) in enumerate(generar_coordenadas(G), start=1):
        q = mapa.latlon_a_xy(conversor, lat, lon)
        punto, dist_kd, t_kd = medir(kdtree.vecino_mas_cercano, raiz, q)
        _, dist_ex, t_ex = medir(kdtree.busqueda_exhaustiva, puntos, q)

        # Se comparan distancias por si hay un empate entre dos vértices
        coincide = dist_kd == dist_ex
        filas.append([i, lat, lon, punto[2], round(dist_kd, 2),
                      round(t_kd, 4), round(t_ex, 4), coincide])
        consultas.append(q)
        encontrados.append(punto)
        total_kd += t_kd
        total_ex += t_ex
        print(filas[-1])

    prom_kd, prom_ex = total_kd / len(filas), total_ex / len(filas)
    print(f'\nConstrucción del árbol: {t_construccion:.4f} s')
    print(f'Promedio con árbol KD:  {prom_kd:.4f} ms')
    print(f'Promedio exhaustiva:    {prom_ex:.4f} ms')
    print(f'El árbol KD fue unas {prom_ex / prom_kd:.0f} veces más rápido')

    os.makedirs('resultados', exist_ok=True)
    with open('resultados/componente1_kdtree.csv', 'w', newline='') as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(['tiempo_construccion_s', round(t_construccion, 4)])
        escritor.writerow(['num', 'lat', 'lon', 'vertice_mas_cercano', 'distancia_m',
                           'tiempo_kd_ms', 'tiempo_exhaustiva_ms', 'mismo_resultado'])
        escritor.writerows(filas)
    centro = mapa.latlon_a_xy(conversor, mapa.CENTRO[0], mapa.CENTRO[1])
    dibujar_mapa(G, consultas, encontrados, centro)
    print('Resultados guardados en resultados/')


if __name__ == '__main__':
    main()
