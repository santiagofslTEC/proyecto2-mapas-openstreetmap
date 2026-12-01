# Componente 1: árbol KD
# Cada punto es una tupla (x, y, id)


class NodoKD:
    # Las hojas guardan un punto. Los nodos internos guardan el corte y sus hijos.
    def __init__(self, punto=None, eje=None, corte=None, izquierda=None, derecha=None):
        self.punto = punto
        self.eje = eje          # 0 = x, 1 = y
        self.corte = corte
        self.izquierda = izquierda
        self.derecha = derecha

    def es_hoja(self):
        return self.punto is not None


# Algoritmo build_kd_tree visto en clase
def construir_kd(puntos, profundidad=0):
    if len(puntos) == 1:
        return NodoKD(punto=puntos[0])

    # Profundidad par divide en x, impar en y
    eje = profundidad % 2
    ordenados = sorted(puntos, key=lambda p: p[eje])

    # Si n es par, la mediana es el promedio de los dos puntos de en medio
    n = len(ordenados)
    m = (n - 1) // 2
    if n % 2 == 1:
        corte = ordenados[m][eje]
    else:
        corte = (ordenados[m][eje] + ordenados[m + 1][eje]) / 2

    # Se divide por posición para que ninguna mitad quede vacía si hay
    # coordenadas repetidas
    izquierda = construir_kd(ordenados[:m + 1], profundidad + 1)
    derecha = construir_kd(ordenados[m + 1:], profundidad + 1)
    return NodoKD(eje=eje, corte=corte, izquierda=izquierda, derecha=derecha)


# Distancia al cuadrado, para comparar no hace falta sacar la raíz
def distancia2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


# Regresa el punto más cercano a q y la distancia en metros
def vecino_mas_cercano(raiz, q):
    mejor, mejor_d2 = buscar(raiz, q, None, float('inf'))
    return mejor, mejor_d2 ** 0.5


# Recorre el árbol guardando el mejor punto encontrado hasta el momento
def buscar(nodo, q, mejor, mejor_d2):
    if nodo.es_hoja():
        d2 = distancia2(q, nodo.punto)
        if d2 < mejor_d2:
            return nodo.punto, d2
        return mejor, mejor_d2

    # Primero se busca en el lado donde está q
    diferencia = q[nodo.eje] - nodo.corte
    if diferencia <= 0:
        cercana, lejana = nodo.izquierda, nodo.derecha
    else:
        cercana, lejana = nodo.derecha, nodo.izquierda
    mejor, mejor_d2 = buscar(cercana, q, mejor, mejor_d2)

    # Poda: si el corte está igual o más lejos que el mejor punto, del otro
    # lado no puede haber uno mejor
    if diferencia ** 2 < mejor_d2:
        mejor, mejor_d2 = buscar(lejana, q, mejor, mejor_d2)

    return mejor, mejor_d2


# Búsqueda sin árbol, revisa todos los puntos
def busqueda_exhaustiva(puntos, q):
    mejor, mejor_d2 = None, float('inf')
    for punto in puntos:
        d2 = distancia2(q, punto)
        if d2 < mejor_d2:
            mejor, mejor_d2 = punto, d2
    return mejor, mejor_d2 ** 0.5
