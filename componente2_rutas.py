# Pruebas de rendimiento del componente 2

import csv
import math
import multiprocessing
import os
import random
import time

import matplotlib.pyplot as plt
import osmnx as ox
from matplotlib.lines import Line2D

import busquedas
import kdtree
import mapa


PILOTO = False
SEMILLA = 7
LIMITE_IDDFS = 5

ALGORITMOS = [
    ('BFS', busquedas.buscar_bfs),
    ('DFS', busquedas.buscar_dfs),
    ('UCS', busquedas.buscar_ucs),
    ('IDDFS', busquedas.buscar_iddfs),
    ('Bidireccional', busquedas.buscar_bidireccional),
    ('Greedy', busquedas.buscar_greedy),
    ('A*', busquedas.buscar_astar),
]

CATEGORIAS = [
    ('corta', 100, 1000),
    ('media', 1000, 5000),
    ('larga', 5000, 8000),
]


def cumple_intervalo(categoria, distancia):
    if categoria == 'corta':
        return 0 < distancia <= 1000
    if categoria == 'media':
        return 1000 < distancia <= 5000
    return distancia > 5000


def preparar_parejas(G, raiz, cantidad_por_categoria):
    puntos = mapa.puntos_del_grafo(G)
    xs = [p[0] for p in puntos]
    ys = [p[1] for p in puntos]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    generador = random.Random(SEMILLA)
    parejas = []
    usadas = set()

    for categoria, distancia_min, distancia_max in CATEGORIAS:
        encontradas = 0
        intentos = 0
        while encontradas < cantidad_por_categoria and intentos < 1000:
            intentos += 1
            q_origen = (generador.uniform(xmin, xmax), generador.uniform(ymin, ymax))
            distancia = generador.uniform(distancia_min, distancia_max)
            angulo = generador.uniform(0, 2 * math.pi)
            q_destino = (q_origen[0] + distancia * math.cos(angulo),
                         q_origen[1] + distancia * math.sin(angulo))

            if not (xmin <= q_destino[0] <= xmax and ymin <= q_destino[1] <= ymax):
                continue

            punto_origen, _ = kdtree.vecino_mas_cercano(raiz, q_origen)
            punto_destino, _ = kdtree.vecino_mas_cercano(raiz, q_destino)
            origen, destino = punto_origen[2], punto_destino[2]
            distancia_nodos = math.hypot(punto_origen[0] - punto_destino[0],
                                         punto_origen[1] - punto_destino[1])

            if origen == destino or (origen, destino) in usadas:
                continue
            if not cumple_intervalo(categoria, distancia_nodos):
                continue
            if busquedas.buscar_bidireccional(G, origen, destino) is None:
                continue

            parejas.append({
                'categoria': categoria,
                'origen': origen,
                'destino': destino,
                'distancia_recta': distancia_nodos,
            })
            usadas.add((origen, destino))
            encontradas += 1

        if encontradas < cantidad_por_categoria:
            raise RuntimeError('No se encontraron suficientes parejas de tipo ' + categoria)

    return parejas


def verificar_parejas(parejas, cantidad_por_categoria):
    esperadas = cantidad_por_categoria * len(CATEGORIAS)
    if len(parejas) != esperadas:
        raise RuntimeError(f'Se esperaban {esperadas} parejas y se obtuvieron {len(parejas)}')

    usadas = set()
    conteos = {categoria: 0 for categoria, _, _ in CATEGORIAS}
    for pareja in parejas:
        clave = (pareja['origen'], pareja['destino'])
        if clave in usadas:
            raise RuntimeError('Hay una pareja repetida')
        usadas.add(clave)
        if not cumple_intervalo(pareja['categoria'], pareja['distancia_recta']):
            raise RuntimeError('Una pareja no cumple el intervalo solicitado')
        conteos[pareja['categoria']] += 1

    if any(cantidad != cantidad_por_categoria for cantidad in conteos.values()):
        raise RuntimeError('No hay exactamente cinco parejas por intervalo')
    return conteos


def trabajador_iddfs(G, origen, destino, conexion):
    inicio = time.perf_counter()
    try:
        ruta = busquedas.buscar_iddfs(G, origen, destino)
        conexion.send(('terminado', ruta, time.perf_counter() - inicio, ''))
    except Exception as error:
        conexion.send(('error', None, time.perf_counter() - inicio, str(error)))
    finally:
        conexion.close()


def ejecutar_iddfs_con_limite(G, origen, destino):
    contexto = multiprocessing.get_context('fork')
    receptor, emisor = contexto.Pipe(duplex=False)
    proceso = contexto.Process(target=trabajador_iddfs,
                               args=(G, origen, destino, emisor))
    inicio = time.perf_counter()
    proceso.start()
    emisor.close()

    if receptor.poll(LIMITE_IDDFS):
        estado, ruta, tiempo, detalle = receptor.recv()
        proceso.join()
        receptor.close()
        return ruta, tiempo, estado if not detalle else estado + ': ' + detalle

    proceso.terminate()
    proceso.join()
    receptor.close()
    return None, time.perf_counter() - inicio, 'tiempo agotado'


def ejecutar_busqueda(G, nombre, funcion, origen, destino):
    if nombre == 'IDDFS':
        ruta, tiempo, estado_proceso = ejecutar_iddfs_con_limite(G, origen, destino)
        if estado_proceso != 'terminado':
            return tiempo, None, None, estado_proceso, None
    else:
        inicio = time.perf_counter()
        try:
            ruta = funcion(G, origen, destino)
        except Exception as error:
            return time.perf_counter() - inicio, None, None, 'error: ' + str(error), None
        tiempo = time.perf_counter() - inicio

    if ruta is None:
        return tiempo, None, None, 'sin ruta', None
    if not busquedas.ruta_valida(G, ruta, origen, destino):
        return tiempo, None, None, 'ruta invalida', ruta

    longitud = busquedas.longitud_ruta(G, ruta)
    return tiempo, longitud, len(ruta) - 1, 'ok', ruta


def guardar_resultados(filas):
    campos = ['consulta', 'categoria', 'origen', 'destino', 'distancia_recta_m',
              'algoritmo', 'tiempo_ms', 'longitud_m', 'aristas', 'estado']
    with open('resultados/componente2_rutas.csv', 'w', newline='') as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(filas)
    print('\nResultados guardados en resultados/componente2_rutas.csv')


def mostrar_resumen(filas):
    print('\nResumen por algoritmo (tiempos solo de consultas exitosas)')
    for nombre, _ in ALGORITMOS:
        resultados = [fila for fila in filas if fila['algoritmo'] == nombre]
        correctos = [fila for fila in resultados if fila['estado'] == 'ok']
        if correctos:
            promedio = sum(fila['tiempo_ms'] for fila in correctos) / len(correctos)
            texto_promedio = f'{promedio:10.3f} ms'
        else:
            texto_promedio = '       N/A'
        estados = {}
        for fila in resultados:
            estados[fila['estado']] = estados.get(fila['estado'], 0) + 1
        texto_estados = ', '.join(f'{estado}: {cantidad}' for estado, cantidad in estados.items())
        print(f'{nombre:14} promedio: {texto_promedio}   {texto_estados}')


def grafica_tiempos(filas):
    fig, ax = plt.subplots(figsize=(10, 5))
    for i, (nombre, _) in enumerate(ALGORITMOS):
        resultados = [fila for fila in filas if fila['algoritmo'] == nombre]
        correctos = [fila for fila in resultados if fila['estado'] == 'ok']
        agotados = [fila for fila in resultados if fila['estado'] == 'tiempo agotado']
        ax.scatter([i] * len(correctos), [fila['tiempo_ms'] for fila in correctos],
                   color='#2a78d6', alpha=0.75, s=30)
        ax.scatter([i] * len(agotados), [fila['tiempo_ms'] for fila in agotados],
                   color='#e34948', marker='x', s=45)

    ax.set_yscale('log')
    ax.set_xticks(range(len(ALGORITMOS)), [nombre for nombre, _ in ALGORITMOS])
    ax.set_ylabel('Tiempo por búsqueda (ms, escala logarítmica)')
    ax.set_title('Componente 2: tiempos de ejecución')
    ax.grid(axis='y', color='#dddddd')
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend(handles=[
        Line2D([], [], marker='o', linestyle='', color='#2a78d6', label='Exitosa'),
        Line2D([], [], marker='x', linestyle='', color='#e34948', label='Tiempo agotado'),
    ], frameon=False)
    fig.tight_layout()
    fig.savefig('resultados/componente2_tiempos.png', dpi=150)
    plt.close(fig)


def grafica_longitudes(filas):
    fig, ax = plt.subplots(figsize=(10, 5))
    colores = {'corta': '#2a78d6', 'media': '#1baf7a', 'larga': '#e34948'}
    for categoria, color in colores.items():
        for i, (nombre, _) in enumerate(ALGORITMOS):
            resultados = [fila for fila in filas
                          if fila['algoritmo'] == nombre and fila['categoria'] == categoria
                          and fila['estado'] == 'ok']
            ax.scatter([i] * len(resultados),
                       [fila['longitud_m'] for fila in resultados],
                       color=color, alpha=0.75, s=30)

    ax.set_yscale('log')
    ax.set_xticks(range(len(ALGORITMOS)), [nombre for nombre, _ in ALGORITMOS])
    ax.set_ylabel('Longitud de la ruta (m, escala logarítmica)')
    ax.set_title('Componente 2: longitud de las rutas exitosas')
    ax.grid(axis='y', color='#dddddd')
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend(handles=[Line2D([], [], marker='o', linestyle='', color=color, label=categoria)
                       for categoria, color in colores.items()], frameon=False)
    fig.tight_layout()
    fig.savefig('resultados/componente2_longitudes.png', dpi=150)
    plt.close(fig)


def grafica_estados(filas):
    nombres = [nombre for nombre, _ in ALGORITMOS]
    exitosas = []
    agotadas = []
    for nombre in nombres:
        resultados = [fila for fila in filas if fila['algoritmo'] == nombre]
        exitosas.append(sum(fila['estado'] == 'ok' for fila in resultados))
        agotadas.append(sum(fila['estado'] == 'tiempo agotado' for fila in resultados))

    posiciones = list(range(len(nombres)))
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar([x - 0.2 for x in posiciones], exitosas, width=0.4,
           color='#2a78d6', label='Exitosas')
    ax.bar([x + 0.2 for x in posiciones], agotadas, width=0.4,
           color='#e34948', label='Tiempo agotado')
    ax.set_xticks(posiciones, nombres)
    ax.set_ylabel('Número de consultas')
    ax.set_title('Componente 2: resultados por algoritmo')
    ax.set_ylim(0, 16)
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig('resultados/componente2_estados.png', dpi=150)
    plt.close(fig)


def grafica_mapa(G, pareja, rutas):
    fig, ax = ox.plot_graph(G, show=False, close=False, node_size=0,
                            edge_color='#cccccc', edge_linewidth=0.4,
                            bgcolor='white')
    colores = ['#2a78d6', '#8e44ad', '#e67e22', '#1baf7a',
               '#d62728', '#17becf', '#111111']
    leyenda = []

    for (nombre, _), color in zip(ALGORITMOS, colores):
        ruta = rutas.get(nombre)
        if ruta is None:
            continue
        for origen, destino in zip(ruta, ruta[1:]):
            datos = min(G[origen][destino].values(), key=lambda arista: arista['length'])
            if 'geometry' in datos:
                xs, ys = datos['geometry'].xy
            else:
                xs = [G.nodes[origen]['x'], G.nodes[destino]['x']]
                ys = [G.nodes[origen]['y'], G.nodes[destino]['y']]
            ax.plot(xs, ys, color=color, linewidth=1.5, alpha=0.8, zorder=3)
        leyenda.append(Line2D([], [], color=color, linewidth=2, label=nombre))

    origen = pareja['origen']
    destino = pareja['destino']
    ax.scatter(G.nodes[origen]['x'], G.nodes[origen]['y'], color='#f2a600',
               edgecolors='black', s=80, zorder=5)
    ax.scatter(G.nodes[destino]['x'], G.nodes[destino]['y'], color='#e34948',
               edgecolors='black', s=80, zorder=5)
    leyenda.extend([
        Line2D([], [], marker='o', linestyle='', color='#f2a600',
               markeredgecolor='black', label='Origen'),
        Line2D([], [], marker='o', linestyle='', color='#e34948',
               markeredgecolor='black', label='Destino'),
    ])
    fig.set_facecolor('white')
    ax.set_facecolor('white')
    ax.set_title('Componente 2: rutas de una pareja corta', fontsize=14, pad=10)
    fig.legend(handles=leyenda, loc='lower center', bbox_to_anchor=(0.5, 0.035),
               ncol=5, frameon=False, fontsize=8)
    fig.text(0.5, 0.008, '© OpenStreetMap contributors', ha='center', fontsize=8)
    fig.subplots_adjust(bottom=0.15)
    fig.savefig('resultados/componente2_mapa_rutas.png', dpi=180, bbox_inches='tight')
    plt.close(fig)


def main():
    G = mapa.cargar_grafo()
    puntos = mapa.puntos_del_grafo(G)
    raiz = kdtree.construir_kd(puntos)
    cantidad = 1 if PILOTO else 5
    parejas = preparar_parejas(G, raiz, cantidad)
    conteos = verificar_parejas(parejas, cantidad)

    # Calcula el factor antes de empezar a medir.
    problema = busquedas.ProblemaRuta(G, parejas[0]['origen'], parejas[0]['destino'])
    problema.heuristic(parejas[0]['origen'])

    print(f'Vertices: {G.number_of_nodes()}   Aristas: {G.number_of_edges()}')
    print(f'Parejas: {len(parejas)}   Limite IDDFS: {LIMITE_IDDFS} s')
    print('Parejas verificadas por intervalo:', conteos)
    filas = []
    rutas_representativas = {}
    rutas_validas = 0
    costos_optimos = 0
    profundidades_bfs_bidireccional = 0
    profundidades_iguales = 0

    for numero, pareja in enumerate(parejas, start=1):
        origen = pareja['origen']
        destino = pareja['destino']
        print(f"\nConsulta {numero}: {pareja['categoria']}  {origen} -> {destino}  "
              f"recta={pareja['distancia_recta']:.1f} m")

        resultados_consulta = {}
        for nombre, funcion in ALGORITMOS:
            tiempo, longitud, aristas, estado, ruta = ejecutar_busqueda(
                G, nombre, funcion, origen, destino)
            fila = {
                'consulta': numero,
                'categoria': pareja['categoria'],
                'origen': origen,
                'destino': destino,
                'distancia_recta_m': round(pareja['distancia_recta'], 3),
                'algoritmo': nombre,
                'tiempo_ms': round(tiempo * 1000, 3),
                'longitud_m': '' if longitud is None else round(longitud, 3),
                'aristas': '' if aristas is None else aristas,
                'estado': estado,
            }
            filas.append(fila)
            resultados_consulta[nombre] = fila
            if estado == 'ok':
                rutas_validas += 1
            if numero == 1 and estado == 'ok':
                rutas_representativas[nombre] = ruta
            print(f"{nombre:14} {fila['tiempo_ms']:10.3f} ms  "
                  f"longitud={str(fila['longitud_m']):>10}  "
                  f"aristas={str(fila['aristas']):>4}  {estado}")

        ucs = resultados_consulta['UCS']
        astar = resultados_consulta['A*']
        if ucs['estado'] != astar['estado']:
            raise RuntimeError('UCS y A* no obtuvieron el mismo estado')
        if ucs['estado'] == 'ok' and not math.isclose(
                ucs['longitud_m'], astar['longitud_m'], rel_tol=1e-9, abs_tol=0.001):
            raise RuntimeError('UCS y A* no obtuvieron el mismo costo')
        if ucs['estado'] == 'ok':
            costos_optimos += 1

        bfs = resultados_consulta['BFS']
        iddfs = resultados_consulta['IDDFS']
        bidireccional = resultados_consulta['Bidireccional']
        if bfs['estado'] != 'ok' or bidireccional['estado'] != 'ok':
            raise RuntimeError('BFS o bidireccional no encontraron una ruta válida')
        if bfs['aristas'] != bidireccional['aristas']:
            raise RuntimeError('BFS y bidireccional no coinciden en profundidad')
        profundidades_bfs_bidireccional += 1
        if iddfs['estado'] == 'ok':
            if not bfs['aristas'] == iddfs['aristas'] == bidireccional['aristas']:
                raise RuntimeError('BFS, IDDFS y bidireccional no coinciden en profundidad')
            profundidades_iguales += 1

    mostrar_resumen(filas)
    if PILOTO:
        print('\nPrueba piloto terminada. No se guardo el CSV oficial.')
    else:
        os.makedirs('resultados', exist_ok=True)
        guardar_resultados(filas)
        grafica_tiempos(filas)
        grafica_longitudes(filas)
        grafica_estados(filas)
        grafica_mapa(G, parejas[0], rutas_representativas)

        with open('resultados/componente2_rutas.csv', newline='') as archivo:
            filas_guardadas = list(csv.DictReader(archivo))
        esperadas = len(parejas) * len(ALGORITMOS)
        if len(filas_guardadas) != esperadas:
            raise RuntimeError('El CSV no contiene todas las ejecuciones')

        print('\nVerificaciones')
        print('Ejecuciones guardadas:', len(filas_guardadas), 'de', esperadas)
        print('Rutas exitosas y validas:', rutas_validas)
        print('Costos iguales entre UCS y A*:', costos_optimos, 'de', len(parejas))
        print('Profundidades iguales entre BFS y bidireccional:',
              profundidades_bfs_bidireccional, 'de', len(parejas))
        print('Profundidades iguales con IDDFS terminado:', profundidades_iguales)
        print('Graficas guardadas en resultados/')


if __name__ == '__main__':
    main()
