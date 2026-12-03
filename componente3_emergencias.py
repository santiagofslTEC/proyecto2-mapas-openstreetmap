"""Evalúa 20 consultas reproducibles sobre el grafo y los centros locales."""

import csv
import math
import random
import time
from collections import Counter
from pathlib import Path
from statistics import mean, median

import matplotlib.pyplot as plt
from pyproj.enums import TransformDirection

import busquedas
import emergencias
import visualizacion_emergencias as visual

SEMILLA = 7
COLUMNAS, FILAS = 5, 4
RESULTADOS = Path(__file__).resolve().parent / 'resultados'


def ubicaciones(servicio):
    """Toma una ubicación uniforme por celda de una cuadrícula UTM de 5 × 4."""
    rng = random.Random(SEMILLA)
    xmin, ymin, xmax, ymax = servicio['area'].bounds
    ancho, alto = (xmax - xmin) / COLUMNAS, (ymax - ymin) / FILAS
    for fila in range(FILAS):
        for columna in range(COLUMNAS):
            x = xmin + (columna + rng.random()) * ancho
            y = ymin + (fila + rng.random()) * alto
            lon, lat = servicio['conversor'].transform(x, y, direction=TransformDirection.INVERSE)
            yield lat, lon, x, y


def evaluar(servicio):
    G = servicio['grafo']
    filas, rutas = [], {}
    for numero, (lat, lon, x, y) in enumerate(ubicaciones(servicio), start=1):
        consulta = emergencias.atender_emergencia(servicio, lat, lon)
        centro = consulta['hospital']
        origen, destino = consulta['origen'], consulta['destino']
        longitud_ucs, tiempo_ucs, coincide = None, None, None
        estado_ucs, detalle_ucs = 'no_ejecutado', ''
        if origen is not None and destino is not None:
            inicio = time.perf_counter()
            try:
                ruta_ucs = busquedas.buscar_ucs(G, origen, destino)
            except Exception as error:
                estado_ucs, detalle_ucs = 'error_calculo', str(error)
            else:
                estado_ucs = 'sin_ruta' if ruta_ucs is None else 'ruta_invalida'
            finally:
                tiempo_ucs = time.perf_counter() - inicio
            if estado_ucs == 'ruta_invalida' and busquedas.ruta_valida(G, ruta_ucs, origen, destino):
                estado_ucs = 'ok'
                longitud_ucs = busquedas.longitud_ruta(G, ruta_ucs)
        if consulta['estado'] == 'ok':
            rutas[numero] = consulta['ruta']
            if estado_ucs == 'ok':
                coincide = math.isclose(consulta['longitud_m'], longitud_ucs, rel_tol=0,
                                        abs_tol=0.000001)

        filas.append({
            'consulta': numero, 'lat': lat, 'lon': lon, 'x': x, 'y': y,
            'centro_id': centro['id'] if centro else None,
            'centro': centro['nombre'] if centro else None,
            'tipo_centro': emergencias.tipo_centro(centro) if centro else None,
            'distancia_geometrica_m': math.hypot(x - centro['x'], y - centro['y']) if centro else None,
            'origen': origen, 'destino': destino, 'longitud_astar_m': consulta['longitud_m'],
            'tiempo_consulta_ms': consulta['tiempo_calculo_s'] * 1000,
            'tiempo_astar_ms': (consulta['tiempo_astar_s'] * 1000
                               if consulta['tiempo_astar_s'] is not None else None),
            'estado': consulta['estado'], 'detalle': consulta['detalle'],
            'longitud_ucs_m': longitud_ucs,
            'tiempo_ucs_ms': tiempo_ucs * 1000 if tiempo_ucs is not None else None,
            'estado_ucs': estado_ucs, 'detalle_ucs': detalle_ucs,
            'coincide_longitud': coincide,
        })
    return filas, rutas


def resumen(filas, servicio, preparacion_s, heuristica_s):
    estados = Counter(f['estado'] for f in filas)
    estados_ucs = Counter(f['estado_ucs'] for f in filas)
    comparables = [f for f in filas if f['coincide_longitud'] is not None]
    coincidencias = sum(f['coincide_longitud'] for f in comparables)
    hospitales = sum(emergencias.tipo_centro(c) == 'Hospital' for c in servicio['centros'])
    lineas = [
        f'Semilla {SEMILLA}. Cuadrícula {COLUMNAS} × {FILAS}. {len(filas)} consultas.',
        f'{hospitales} hospitales, {len(servicio["centros"]) - hospitales} otros centros, '
        f'{len(servicio["regiones"])} regiones.',
        f'Inicialización total: {1000 * (preparacion_s + heuristica_s):.3f} ms '
        f'(preparación {1000 * preparacion_s:.3f} ms, heurística {1000 * heuristica_s:.3f} ms).',
        f'Rutas A* exitosas: {estados["ok"]}/{len(filas)}.',
        f'Centros inalcanzables por A*: {estados["hospital_inalcanzable"]}.',
        f'Estados A*: {dict(estados)}. Estados UCS: {dict(estados_ucs)}.',
        f'Coincidencias de longitud A*/UCS: {coincidencias}/{len(comparables)} pares válidos.',
    ]
    for etiqueta, campo in [('Consulta completa', 'tiempo_consulta_ms'),
                            ('Solo búsqueda A*', 'tiempo_astar_ms'),
                            ('Solo búsqueda UCS', 'tiempo_ucs_ms')]:
        tiempos = [f[campo] for f in filas if f[campo] is not None]
        promedio = f'{mean(tiempos):.3f} ms' if tiempos else 'sin observaciones'
        lineas.append(f'{etiqueta}: {promedio} en promedio ({len(tiempos)} mediciones).')
    return '\n'.join(lineas) + '\n'


def figuras_mapa(servicio, filas, rutas):
    G, area = servicio['grafo'], servicio['area']
    fig, ax = plt.subplots(figsize=(9, 9), layout='constrained')
    visual.mapa_base(ax, G, area)
    visual.capa_voronoi(ax, servicio['regiones'])
    visual.marcar_centros(ax, servicio['centros'])
    ax.set_title('Centros de salud y regiones de Voronoi', loc='left', fontsize=17, pad=12)
    ax.legend(handles=visual.simbolos_leyenda(), loc='upper right', framealpha=0.95)
    fig.supxlabel('Los Ángeles · Asignación por proximidad geométrica · © OpenStreetMap contributors',
                  fontsize=10)
    fig.savefig(RESULTADOS / 'componente3_voronoi.png', dpi=200)
    plt.close(fig)

    exitosas = [f for f in filas if f['longitud_astar_m'] is not None]
    if not exitosas:
        print('No hay una ruta válida para generar la figura de ejemplo.')
        return
    tipica = median(f['longitud_astar_m'] for f in exitosas)
    ejemplo = min(exitosas, key=lambda f: abs(f['longitud_astar_m'] - tipica))
    ruta = rutas[ejemplo['consulta']]
    fig, ax = plt.subplots(figsize=(8.5, 8), layout='constrained')
    visual.mapa_base(ax, G, area)
    artistas = visual.dibujar_ruta(ax, G, ruta)
    puntos = [p for segmento in artistas[-1].get_segments() for p in segmento]
    for vertice, color, marca in [(ruta[0], visual.ORIGEN, 'o'), (ruta[-1], visual.DESTINO, 'D')]:
        nodo = G.nodes[vertice]
        puntos.append((nodo['x'], nodo['y']))
        visual.marcador(ax, nodo['x'], nodo['y'], color, marca)
    xs, ys = zip(*puntos)
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    radio = max(450, 0.7 * max(max(xs) - min(xs), max(ys) - min(ys)))
    ax.set_xlim(cx - radio, cx + radio)
    ax.set_ylim(cy - radio, cy + radio)
    ax.set_title('Ruta de emergencia con A*', loc='left', fontsize=17, pad=12)
    ax.legend(handles=visual.simbolos_leyenda(True, False, False), loc='upper right')
    fig.supxlabel(f'{ejemplo["tipo_centro"]} · {ejemplo["centro"]} · '
                  f'{ejemplo["longitud_astar_m"] / 1000:.2f} km · © OpenStreetMap contributors',
                  fontsize=10, wrap=True)
    fig.savefig(RESULTADOS / 'componente3_mapa_ruta.png', dpi=200)
    plt.close(fig)


def figura_tiempos(filas):
    fig, ax = plt.subplots(figsize=(10, 5.2), layout='constrained')
    for nombre, tiempo, estado, color, desplazamiento in [
        ('A*', 'tiempo_astar_ms', 'estado', '#166a9c', -0.13),
        ('UCS', 'tiempo_ucs_ms', 'estado_ucs', '#994572', 0.13),
    ]:
        validas = [f for f in filas if f[tiempo] is not None and f[estado] == 'ok']
        fallidas = [f for f in filas if f[tiempo] is not None and f[estado] != 'ok']
        ax.scatter([f['consulta'] + desplazamiento for f in validas],
                   [f[tiempo] for f in validas], label=nombre, color=color, s=42)
        if fallidas:
            ax.scatter([f['consulta'] + desplazamiento for f in fallidas],
                       [f[tiempo] for f in fallidas], label=f'{nombre} sin ruta válida',
                       color=color, marker='x', s=66)
    ax.set_title('Tiempos de búsqueda por consulta', loc='left', fontsize=17, pad=12)
    ax.set_xlabel('Consulta')
    ax.set_ylabel('Tiempo de búsqueda (ms, escala logarítmica)')
    ax.set_xticks([f['consulta'] for f in filas])
    ax.set_yscale('log')
    ax.grid(axis='y', alpha=0.24)
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend()
    fig.savefig(RESULTADOS / 'componente3_tiempos.png', dpi=200)
    plt.close(fig)


def main():
    inicio = time.perf_counter()
    servicio = emergencias.preparar_servicio()
    preparacion = time.perf_counter() - inicio
    G = servicio['grafo']
    nodo = next(iter(G))
    inicio = time.perf_counter()
    busquedas.ProblemaRuta(G, nodo, nodo).heuristic(nodo)
    heuristica = time.perf_counter() - inicio

    filas, rutas = evaluar(servicio)
    RESULTADOS.mkdir(exist_ok=True)
    with (RESULTADOS / 'componente3_emergencias.csv').open('w', newline='', encoding='utf-8') as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows(filas)
    texto = resumen(filas, servicio, preparacion, heuristica)
    (RESULTADOS / 'componente3_resumen.txt').write_text(texto, encoding='utf-8')
    print(texto, end='')
    figuras_mapa(servicio, filas, rutas)
    figura_tiempos(filas)


if __name__ == '__main__':
    main()
