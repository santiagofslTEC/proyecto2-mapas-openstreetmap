# Componente 2: algoritmos para encontrar rutas en el mapa

from collections import deque
from math import hypot

from simpleai.search import SearchProblem
from simpleai.search import astar, breadth_first, depth_first, greedy
from simpleai.search import iterative_limited_depth_first, uniform_cost


class ProblemaRuta(SearchProblem):
    def __init__(self, grafo, origen, destino):
        super().__init__(origen)
        self.grafo = grafo
        self.destino = destino
        self.factor_heuristica = None

    def actions(self, state):
        return list(self.grafo.successors(state))

    def result(self, state, action):
        return action

    def is_goal(self, state):
        return state == self.destino

    def cost(self, state, action, state2):
        aristas = self.grafo[state][state2].values()
        return min(datos['length'] for datos in aristas)

    def heuristic(self, state):
        # Corrige pequeñas diferencias de escala entre UTM y length.
        if self.factor_heuristica is None:
            if '_factor_heuristica' not in self.grafo.graph:
                factor = 1.0
                for u, v, datos in self.grafo.edges(data=True):
                    dx = self.grafo.nodes[u]['x'] - self.grafo.nodes[v]['x']
                    dy = self.grafo.nodes[u]['y'] - self.grafo.nodes[v]['y']
                    distancia = hypot(dx, dy)
                    if distancia > 0:
                        factor = min(factor, datos['length'] / distancia)
                self.grafo.graph['_factor_heuristica'] = factor
            self.factor_heuristica = self.grafo.graph['_factor_heuristica']

        actual = self.grafo.nodes[state]
        destino = self.grafo.nodes[self.destino]
        dx = actual['x'] - destino['x']
        dy = actual['y'] - destino['y']
        return self.factor_heuristica * hypot(dx, dy)


def ruta_de_solucion(solucion):
    if solucion is None:
        return None
    return [estado for _, estado in solucion.path()]


def buscar_bfs(grafo, origen, destino):
    problema = ProblemaRuta(grafo, origen, destino)
    return ruta_de_solucion(breadth_first(problema, graph_search=True))


def buscar_dfs(grafo, origen, destino):
    problema = ProblemaRuta(grafo, origen, destino)
    return ruta_de_solucion(depth_first(problema, graph_search=True))


def buscar_ucs(grafo, origen, destino):
    problema = ProblemaRuta(grafo, origen, destino)
    return ruta_de_solucion(uniform_cost(problema, graph_search=True))


def buscar_iddfs(grafo, origen, destino):
    # SimpleAI no termina IDDFS si la meta es inalcanzable.
    pendientes = [origen]
    visitados = {origen}
    while pendientes:
        actual = pendientes.pop()
        for vecino in grafo.successors(actual):
            if vecino not in visitados:
                visitados.add(vecino)
                pendientes.append(vecino)

    if destino not in visitados:
        return None

    problema = ProblemaRuta(grafo, origen, destino)
    # Con graph_search=True SimpleAI puede descartar una llegada menos profunda.
    solucion = iterative_limited_depth_first(problema, graph_search=False)
    return ruta_de_solucion(solucion)


def buscar_bidireccional(grafo, origen, destino):
    if origen == destino:
        return [origen]

    cola_origen = deque([origen])
    cola_destino = deque([destino])
    visitados_origen = {origen}
    visitados_destino = {destino}
    anterior_origen = {origen: None}
    siguiente_destino = {destino: None}
    profundidad_origen = {origen: 0}
    profundidad_destino = {destino: 0}
    encuentro = None

    while cola_origen and cola_destino and encuentro is None:
        encuentros = []
        for _ in range(len(cola_origen)):
            actual = cola_origen.popleft()
            for vecino in grafo.successors(actual):
                if vecino not in visitados_origen:
                    visitados_origen.add(vecino)
                    anterior_origen[vecino] = actual
                    profundidad_origen[vecino] = profundidad_origen[actual] + 1
                    cola_origen.append(vecino)
                    if vecino in visitados_destino:
                        encuentros.append(vecino)

        if encuentros:
            encuentro = min(encuentros, key=lambda nodo:
                             profundidad_origen[nodo] + profundidad_destino[nodo])
            break

        encuentros = []
        for _ in range(len(cola_destino)):
            actual = cola_destino.popleft()
            for vecino in grafo.predecessors(actual):
                if vecino not in visitados_destino:
                    visitados_destino.add(vecino)
                    siguiente_destino[vecino] = actual
                    profundidad_destino[vecino] = profundidad_destino[actual] + 1
                    cola_destino.append(vecino)
                    if vecino in visitados_origen:
                        encuentros.append(vecino)

        if encuentros:
            encuentro = min(encuentros, key=lambda nodo:
                             profundidad_origen[nodo] + profundidad_destino[nodo])

    if encuentro is None:
        return None

    ruta = []
    actual = encuentro
    while actual is not None:
        ruta.append(actual)
        actual = anterior_origen[actual]
    ruta.reverse()

    actual = siguiente_destino[encuentro]
    while actual is not None:
        ruta.append(actual)
        actual = siguiente_destino[actual]
    return ruta


def buscar_greedy(grafo, origen, destino):
    problema = ProblemaRuta(grafo, origen, destino)
    return ruta_de_solucion(greedy(problema, graph_search=True))


def buscar_astar(grafo, origen, destino):
    problema = ProblemaRuta(grafo, origen, destino)
    return ruta_de_solucion(astar(problema, graph_search=True))


def longitud_ruta(grafo, ruta):
    if ruta is None:
        return None

    total = 0
    for origen, destino in zip(ruta, ruta[1:]):
        if not grafo.has_edge(origen, destino):
            return None
        aristas = grafo[origen][destino].values()
        total += min(datos['length'] for datos in aristas)
    return total


def ruta_valida(grafo, ruta, origen, destino):
    if not ruta or ruta[0] != origen or ruta[-1] != destino:
        return False
    return longitud_ruta(grafo, ruta) is not None
