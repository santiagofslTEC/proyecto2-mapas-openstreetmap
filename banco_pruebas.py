# Banco de pruebas del componente 1: distintos tamaños de mapa y tipos de consulta

import csv
import random
import time

import matplotlib.pyplot as plt

import kdtree
import mapa

CONSULTAS = 1000
REPETICIONES = 5    # cada grupo de consultas se repite y se saca el promedio
TAMANOS = [1000, 2000, 4000, 8000]


# Hace todas las consultas con los dos métodos. Regresa los tiempos promedio
# (ms) y en cuántas consultas coinciden las distancias.
def comparar(raiz, puntos, consultas):
    total = len(consultas) * REPETICIONES
    inicio = time.perf_counter()
    for _ in range(REPETICIONES):
        dist_kd = [kdtree.vecino_mas_cercano(raiz, q)[1] for q in consultas]
    t_kd = (time.perf_counter() - inicio) / total * 1000

    inicio = time.perf_counter()
    for _ in range(REPETICIONES):
        dist_ex = [kdtree.busqueda_exhaustiva(puntos, q)[1] for q in consultas]
    t_ex = (time.perf_counter() - inicio) / total * 1000

    coinciden = 0
    for i in range(len(consultas)):
        if dist_kd[i] == dist_ex[i]:
            coinciden += 1
    return t_kd, t_ex, coinciden


# La construcción se repite 10 veces y se saca el promedio
def medir_construccion(puntos):
    inicio = time.perf_counter()
    for _ in range(10):
        raiz = kdtree.construir_kd(puntos)
    return raiz, (time.perf_counter() - inicio) / 10 * 1000


def guardar_tabla(nombre, encabezado, filas):
    with open('resultados/' + nombre, 'w', newline='') as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(encabezado)
        escritor.writerows(filas)
    for fila in filas:
        print(fila)


def dibujar_tamanos(filas):
    n = [f[0] for f in filas]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(n, [f[3] for f in filas], marker='o', color='#777777', label='Búsqueda exhaustiva')
    ax.plot(n, [f[2] for f in filas], marker='o', color='#2a78d6', label='Árbol KD')
    ax.set_yscale('log')    # los tiempos son muy diferentes entre sí
    ax.set_ylim(0.001, 10)
    ax.set_xlabel('Número de vértices')
    ax.set_ylabel('Tiempo por búsqueda (ms, escala logarítmica)')
    ax.set_title('Tiempo de búsqueda según el tamaño del mapa')
    ax.grid(axis='y', color='#dddddd')
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend(frameon=False, loc='upper left', ncol=2)
    fig.tight_layout()
    fig.savefig('resultados/banco_tamanos.png', dpi=150)
    plt.close(fig)


def main():
    G = mapa.cargar_grafo()
    puntos = mapa.puntos_del_grafo(G)
    xs = [p[0] for p in puntos]
    ys = [p[1] for p in puntos]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    random.seed(7)

    dentro = []
    cerca = []
    fuera = []
    for _ in range(CONSULTAS):
        dentro.append((random.uniform(xmin, xmax), random.uniform(ymin, ymax)))
        # A menos de 10 m en x y en y de un vértice
        p = random.choice(puntos)
        cerca.append((p[0] + random.uniform(-10, 10), p[1] + random.uniform(-10, 10)))
        # Entre 5 y 20 km al este del mapa
        fuera.append((xmax + random.uniform(5000, 20000), random.uniform(ymin, ymax)))

    print('Prueba 1: tamaño del mapa')
    filas = []
    for n in TAMANOS + [len(puntos)]:
        muestra = random.sample(puntos, n)
        raiz, t_construccion = medir_construccion(muestra)
        t_kd, t_ex, coinciden = comparar(raiz, muestra, dentro)
        filas.append([n, round(t_construccion, 2), round(t_kd, 4), round(t_ex, 4),
                      round(t_ex / t_kd), coinciden])
    guardar_tabla('banco_tamanos.csv', ['vertices', 'construccion_ms', 'kd_ms',
                                        'exhaustiva_ms', 'veces_mas_rapido', 'coinciden'], filas)
    dibujar_tamanos(filas)

    print('\nPrueba 2: tipo de consulta con el mapa completo')
    raiz = kdtree.construir_kd(puntos)
    filas = []
    for nombre, consultas in [('dentro del mapa', dentro), ('cerca de un vértice', cerca),
                              ('fuera del mapa', fuera)]:
        t_kd, t_ex, coinciden = comparar(raiz, puntos, consultas)
        filas.append([nombre, round(t_kd, 4), round(t_ex, 4), round(t_ex / t_kd), coinciden])
    guardar_tabla('banco_consultas.csv', ['tipo', 'kd_ms', 'exhaustiva_ms',
                                          'veces_mas_rapido', 'coinciden'], filas)


if __name__ == '__main__':
    main()
