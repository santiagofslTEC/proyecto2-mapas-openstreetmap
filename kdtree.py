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
