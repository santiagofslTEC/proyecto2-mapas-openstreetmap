"""Centros de OSM, Voronoi recortado y rutas de emergencia con A*."""

import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
from datetime import datetime, timezone

import osmnx as ox
from pyproj.enums import TransformDirection
from scipy.spatial import Voronoi, QhullError
from shapely.geometry import Point, Polygon, box, mapping, shape
from shapely.ops import transform

import busquedas
import kdtree
import mapa


BASE = Path(__file__).resolve().parent
ARCHIVO_CENTROS = BASE / 'datos' / 'centros_salud.json'
ETIQUETAS = {'amenity': ['hospital', 'clinic'],
             'healthcare': ['hospital', 'clinic', 'centre']}
TOLERANCIA = 0.000001  # metros, para fronteras calculadas con coma flotante


def area_servicio(G):
    """Devuelve el rectángulo UTM delimitado por los vértices del grafo."""
    puntos = mapa.puntos_del_grafo(G)
    if not puntos:
        raise ValueError('El grafo está vacío.')
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    area = box(min(xs), min(ys), max(xs), max(ys))
    if area.area == 0:
        raise ValueError('El área de servicio debe tener superficie positiva.')
    return area


def cargar_centros(G, archivo=ARCHIVO_CENTROS):
    """Lee la caché o consulta OSM. Devuelve centros en GPS y UTM.

    La caché conserva geometrías y etiquetas originales. Un archivo incompatible
    o ilegible produce un error explícito, para evitar descargar silenciosamente.
    """
    area = area_servicio(G)
    conversor = mapa.crear_conversor(G)
    archivo = Path(archivo)
    firma = {'limites': list(area.bounds), 'crs': str(G.graph['crs']),
             'etiquetas': ETIQUETAS, 'version': 1}
    if archivo.exists():
        with archivo.open(encoding='utf-8') as entrada:
            contenido = json.load(entrada)
        if contenido.get('firma') != firma:
            raise ValueError('La caché de centros corresponde a otra área o consulta.')
        registros = contenido['registros']
    else:
        def a_gps(x, y, z=None):
            return conversor.transform(x, y, direction=TransformDirection.INVERSE)

        # La envolvente GPS simplifica la consulta. El recorte exacto se hace en UTM.
        poligono_gps = box(*transform(a_gps, area.segmentize(100)).bounds)
        try:
            datos = ox.features_from_polygon(poligono_gps, ETIQUETAS)
        except Exception as error:
            raise RuntimeError('No fue posible obtener centros reales de OSM.') from error
        registros = []
        for (tipo, identificador), fila in datos.sort_index().iterrows():
            geometria = fila.geometry
            if geometria is None or geometria.is_empty:
                continue
            if geometria.geom_type not in ('Point', 'Polygon', 'MultiPolygon'):
                continue
            etiquetas = {clave: fila[clave] for clave in
                         ('name', 'amenity', 'healthcare', 'emergency')
                         if isinstance(fila.get(clave), str)}
            registros.append({'id': f'{tipo}/{identificador}',
                              'etiquetas': etiquetas,
                              'geometria': mapping(geometria)})
        if not registros:
            raise ValueError('OSM no devolvió centros con geometrías utilizables.')
        contenido = {'firma': firma, 'fuente': 'OpenStreetMap',
                     'fecha_consulta': datetime.now(timezone.utc).isoformat(),
                     'registros': registros}
        archivo.parent.mkdir(parents=True, exist_ok=True)
        # Reemplazo atómico para que una interrupción no deje un JSON incompleto.
        temporal = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                             dir=archivo.parent, delete=False) as salida:
                temporal = salida.name
                json.dump(contenido, salida, ensure_ascii=False, indent=2)
            os.replace(temporal, archivo)
        finally:
            if temporal and os.path.exists(temporal):
                os.unlink(temporal)

    centros = []
    for registro in registros:
        geometria = shape(registro['geometria'])
        if not geometria.is_valid:
            geometria = geometria.buffer(0)
        if geometria.is_empty:
            continue
        proyectada = transform(conversor.transform, geometria).intersection(area)
        if proyectada.is_empty:
            continue
        punto = proyectada.representative_point()
        lon, lat = conversor.transform(punto.x, punto.y,
                                      direction=TransformDirection.INVERSE)
        etiquetas = registro['etiquetas']
        centros.append({'id': registro['id'],
                        'nombre': etiquetas.get('name', 'Centro sin nombre'),
                        'etiquetas': etiquetas, 'lat': lat, 'lon': lon,
                        'x': punto.x, 'y': punto.y,
                        'geometria': proyectada})
    return depurar_centros(centros)


def depurar_centros(centros):
    """Agrupa IDs repetidos, coordenadas iguales y nombres iguales a <= 50 m.

    Conserva todos los registros originales en 'fuentes'. El ID menor en orden
    lexicográfico representa el grupo. Centros sin nombre solo se unen por ID
    o coordenadas iguales.
    """
    unicos = []
    for centro in sorted(centros, key=lambda c: c['id']):
        nombre = ' '.join(centro.get('etiquetas', {}).get('name', '').casefold().split())
        repetido = None
        for anterior in unicos:
            otro = ' '.join(anterior.get('etiquetas', {}).get('name', '').casefold().split())
            distancia = math.hypot(centro['x'] - anterior['x'], centro['y'] - anterior['y'])
            if (centro['id'] == anterior['id'] or distancia <= TOLERANCIA
                    or (nombre and nombre == otro and distancia <= 50)):
                repetido = anterior
                break
        fuente = {k: v for k, v in centro.items() if k != 'fuentes'}
        if repetido is None:
            nuevo = dict(centro)
            nuevo['fuentes'] = list(centro.get('fuentes', [fuente]))
            unicos.append(nuevo)
        else:
            repetido['fuentes'].extend(centro.get('fuentes', [fuente]))
    return unicos


def asociar_centros(centros, raiz):
    """Devuelve copias de los centros con 'vertice' y 'distancia_vertice_m'."""
    asociados = []
    for centro in centros:
        punto, distancia = kdtree.vecino_mas_cercano(raiz, (centro['x'], centro['y']))
        asociados.append(dict(centro, vertice=punto[2], distancia_vertice_m=distancia))
    return asociados


def tipo_centro(centro):
    """Describe el establecimiento a partir de las etiquetas y el nombre de OSM."""
    etiquetas = centro['etiquetas']
    amenidad, salud = etiquetas.get('amenity'), etiquetas.get('healthcare')
    # OSM registra un centro con «Rehab» en el nombre como hospital.
    if salud == 'rehabilitation' or re.search(r'\b(rehab|rehabilitation)\b',
                                               etiquetas.get('name', '').casefold()):
        return 'Centro de rehabilitación'
    if 'hospital' in (amenidad, salud):
        return 'Hospital'
    tipos = {'clinic': 'Clínica', 'centre': 'Centro de salud',
             'dialysis': 'Centro de diálisis', 'counselling': 'Centro de orientación',
             'doctor': 'Consultorio', 'nursing_home': 'Residencia asistida'}
    return tipos.get(salud) or tipos.get(amenidad, 'Centro de salud')


def construir_voronoi(centros, area):
    """Devuelve regiones con 'id', 'hospital' y 'geometria' (Shapely, UTM).

    Cuatro puntos auxiliares rodean el área a gran distancia. Cierran las celdas
    infinitas y permiten usar Qhull incluso con uno, dos o centros colineales.
    Están suficientemente lejos para no ganar ningún punto dentro del área.
    """
    centros = depurar_centros(centros)
    if not centros:
        raise ValueError('Se necesita al menos un centro para construir Voronoi.')
    if area.is_empty or not area.is_valid or area.area <= 0:
        raise ValueError('El área de servicio no es válida.')
    for centro in centros:
        if not area.covers(Point(centro['x'], centro['y'])):
            raise ValueError('Todos los centros deben estar dentro del área.')
    xmin, ymin, xmax, ymax = area.bounds
    cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
    escala = math.hypot(xmax - xmin, ymax - ymin)
    # Coordenadas locales normalizadas reducen errores numéricos de UTM.
    puntos = [((c['x'] - cx) / escala, (c['y'] - cy) / escala) for c in centros]
    puntos.extend([(-4, -4), (-4, 4), (4, -4), (4, 4)])
    try:
        diagrama = Voronoi(puntos)
    except QhullError as error:
        raise ValueError('No se pudo construir un Voronoi estable.') from error
    regiones = []
    for indice, centro in enumerate(centros):
        vertices = diagrama.regions[diagrama.point_region[indice]]
        if not vertices or -1 in vertices:
            raise ValueError('Voronoi produjo una región sin cerrar.')
        coordenadas = [(diagrama.vertices[v][0] * escala + cx,
                        diagrama.vertices[v][1] * escala + cy) for v in vertices]
        geometria = Polygon(coordenadas).intersection(area)
        if geometria.is_empty or geometria.area <= 0:
            raise ValueError('Voronoi produjo una región vacía.')
        regiones.append({'id': centro['id'], 'hospital': centro,
                         'geometria': geometria})
    return regiones


def localizar_region(regiones, x, y):
    """Devuelve la celda que cubre (x, y), o None. Empates por menor ID OSM.

    Se consulta la geometría del diagrama. La tolerancia de un micrómetro absorbe
    errores de redondeo en las fronteras compartidas.
    """
    if not math.isfinite(x) or not math.isfinite(y):
        return None
    punto = Point(x, y)
    candidatas = [r for r in regiones if r['geometria'].distance(punto) <= TOLERANCIA]
    return min(candidatas, key=lambda r: r['id']) if candidatas else None


def preparar_servicio(G=None, archivo=ARCHIVO_CENTROS):
    """Carga solo el grafo local y devuelve recursos reutilizables en un dict."""
    if G is None:
        ruta = BASE / mapa.ARCHIVO_GRAFO
        if not ruta.is_file():
            raise FileNotFoundError('Falta el grafo local. No se puede preparar el servicio.')
        G = ox.load_graphml(ruta, node_dtypes={'lat': float, 'lon': float})
    area = area_servicio(G)
    raiz = kdtree.construir_kd(mapa.puntos_del_grafo(G))
    centros = asociar_centros(cargar_centros(G, archivo), raiz)
    regiones = construir_voronoi(centros, area)
    return {'grafo': G, 'raiz': raiz, 'area': area, 'centros': centros,
            'regiones': regiones, 'conversor': mapa.crear_conversor(G)}


def atender_emergencia(servicio, lat, lon):
    """Asigna por Voronoi y calcula A*. tiempo_calculo_s incluye toda la consulta.

    Devuelve hospital, region, origen, destino, ruta, longitud_m,
    tiempo_calculo_s, tiempo_astar_s, estado y detalle. Los campos no calculados
    quedan en None.
    """
    inicio = time.perf_counter()
    resultado = dict.fromkeys(('hospital', 'region', 'origen', 'destino', 'ruta',
                               'longitud_m', 'tiempo_astar_s'))
    resultado.update(estado='coordenadas_invalidas', detalle='Se requieren coordenadas GPS válidas.')
    try:
        try:
            lat, lon = float(lat), float(lon)
        except (TypeError, ValueError, OverflowError):
            return resultado
        if not math.isfinite(lat) or not math.isfinite(lon) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return resultado
        x, y = mapa.latlon_a_xy(servicio['conversor'], lat, lon)
        # La conversión GPS puede desplazar un punto del borde por redondeo.
        if (not math.isfinite(x) or not math.isfinite(y)
                or servicio['area'].distance(Point(x, y)) > TOLERANCIA):
            resultado.update(estado='fuera_del_area', detalle='La ubicación está fuera del área de servicio.')
            return resultado
        region = localizar_region(servicio['regiones'], x, y)
        if region is None:
            resultado.update(estado='sin_region', detalle='La ubicación no tiene una región de Voronoi.')
            return resultado
        hospital = region['hospital']
        punto, _ = kdtree.vecino_mas_cercano(servicio['raiz'], (x, y))
        origen, destino = punto[2], hospital['vertice']
        resultado.update(hospital=hospital, region=region, origen=origen, destino=destino)
        G = servicio['grafo']
        inicio_astar = time.perf_counter()
        try:
            ruta = busquedas.buscar_astar(G, origen, destino)
        finally:
            resultado['tiempo_astar_s'] = time.perf_counter() - inicio_astar
        if ruta is None:
            resultado.update(estado='hospital_inalcanzable', detalle='No existe ruta dirigida al centro asignado por Voronoi.')
        elif not busquedas.ruta_valida(G, ruta, origen, destino):
            resultado.update(estado='ruta_invalida', detalle='La ruta calculada falló la validación.')
        else:
            resultado.update(estado='ok', detalle='', ruta=ruta,
                             longitud_m=busquedas.longitud_ruta(G, ruta))
        return resultado
    except Exception as error:
        resultado.update(estado='error_calculo', detalle=str(error))
        return resultado
    finally:
        resultado['tiempo_calculo_s'] = time.perf_counter() - inicio
