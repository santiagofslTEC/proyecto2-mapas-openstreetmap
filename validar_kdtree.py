# Pruebas para comprobar que el árbol KD funciona bien

import random

from scipy.spatial import KDTree

import kdtree
import mapa
from componente1_kdtree import generar_coordenadas
from visualizar_kdtree import buscar_con_registro, partir_region, region_del_mapa


def imprimir_arbol(nodo, nivel=0):
    if nodo.es_hoja():
        print('   ' * nivel + 'hoja', nodo.punto)
    else:
        print('   ' * nivel + 'xy'[nodo.eje], '<=', nodo.corte)
        imprimir_arbol(nodo.izquierda, nivel + 1)
        imprimir_arbol(nodo.derecha, nivel + 1)


# Lista con la profundidad de cada hoja
def profundidades(nodo, nivel=0):
    if nodo.es_hoja():
        return [nivel]
    return profundidades(nodo.izquierda, nivel + 1) + profundidades(nodo.derecha, nivel + 1)


# Cuenta las regiones finales que contienen el vértice de su hoja
def contar_regiones(nodo, region):
    if nodo.es_hoja():
        x, y, _ = nodo.punto
        xmin, xmax, ymin, ymax = region
        if xmin <= x <= xmax and ymin <= y <= ymax:
            return 1
        return 0
    izquierda, derecha = partir_region(nodo, region)
    return contar_regiones(nodo.izquierda, izquierda) + contar_regiones(nodo.derecha, derecha)


# Cuenta las hojas y los nodos internos que visita una búsqueda
def contar_visitados(raiz, q, region):
    visitados = []
    buscar_con_registro(raiz, q, region, None, float('inf'), visitados)
    hojas = 0
    for nodo, _ in visitados:
        if nodo.es_hoja():
            hojas += 1
    return hojas, len(visitados) - hojas


def main():
    print('1. Ejemplo de 8 puntos')
    ejemplo = [(2, 3, 'A'), (5, 4, 'B'), (9, 6, 'C'), (4, 7, 'D'),
               (8, 1, 'E'), (7, 2, 'F'), (1, 8, 'G'), (6, 9, 'H')]
    raiz = kdtree.construir_kd(ejemplo)
    imprimir_arbol(raiz)
    print('Más cercano a (7, 6):', kdtree.vecino_mas_cercano(raiz, (7, 6)))
    print('Hojas e internos visitados:', contar_visitados(raiz, (7, 6), (0, 10, 0, 10)))

    print('\n2. Comparación con scipy')
    G = mapa.cargar_grafo()
    puntos = mapa.puntos_del_grafo(G)
    raiz = kdtree.construir_kd(puntos)
    region = region_del_mapa(puntos)
    arbol_scipy = KDTree([(p[0], p[1]) for p in puntos])
    random.seed(1)
    diferencias = 0
    for _ in range(5000):
        q = (random.uniform(region[0], region[1]), random.uniform(region[2], region[3]))
        _, distancia = kdtree.vecino_mas_cercano(raiz, q)
        distancia_scipy, _ = arbol_scipy.query(q)
        if abs(distancia - distancia_scipy) > 0.000001:
            diferencias += 1
    print('Diferencias en 5,000 consultas:', diferencias)

    niveles = profundidades(raiz)
    print('Hojas:', len(niveles), '  Cortes para llegar a una hoja:',
          min(niveles), 'a', max(niveles))
    print('Regiones que contienen su vértice:', contar_regiones(raiz, region), 'de', len(puntos))

    print('\n3. Nodos visitados en las 20 búsquedas')
    conversor = mapa.crear_conversor(G)
    total = 0
    for i, (lat, lon) in enumerate(generar_coordenadas(G), start=1):
        q = mapa.latlon_a_xy(conversor, lat, lon)
        hojas, internos = contar_visitados(raiz, q, region)
        total += hojas
        print(f'Coordenada {i}: {hojas} hojas y {internos} nodos internos')
    print('Promedio de hojas revisadas:', total / 20)


if __name__ == '__main__':
    main()
