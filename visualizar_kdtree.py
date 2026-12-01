# Figuras del árbol KD sobre el mapa (aquí no se miden tiempos)

import os

import matplotlib.pyplot as plt
import osmnx as ox
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Patch, Rectangle

import kdtree
import mapa
from componente1_kdtree import generar_coordenadas

COORDENADA = 18      # coordenada de la figura de búsqueda (1 a 20)
NIVELES_ARBOL = 4    # niveles de la figura del árbol (4 niveles = 16 regiones)

COLORES_CORTE = ['#4a3aa7', '#1baf7a']    # cortes en x (morado) y en y (verde)
ROJO, AZUL, GRIS = '#e34948', '#2a78d6', '#777777'
AMARILLO = '#f2a600'
AZUL_CLARO, GRIS_CALLE = '#cfe3f8', '#c4c4c4'


# Rectángulo (xmin, xmax, ymin, ymax) del mapa con 200 m de margen
def region_del_mapa(puntos):
    xs = [p[0] for p in puntos]
    ys = [p[1] for p in puntos]
    return min(xs) - 200, max(xs) + 200, min(ys) - 200, max(ys) + 200


# Divide una región en dos con el corte del nodo
def partir_region(nodo, region):
    xmin, xmax, ymin, ymax = region
    if nodo.eje == 0:
        return (xmin, nodo.corte, ymin, ymax), (nodo.corte, xmax, ymin, ymax)
    return (xmin, xmax, ymin, nodo.corte), (xmin, xmax, nodo.corte, ymax)


def dibujar_mapa(G, ax, puntos, region, ancho_calle, tam_punto):
    ox.plot_graph(G, ax=ax, show=False, close=False, node_size=0,
                  edge_color=GRIS_CALLE, edge_linewidth=ancho_calle, bgcolor='white')
    ax.scatter([p[0] for p in puntos], [p[1] for p in puntos],
               s=tam_punto, color=GRIS, zorder=3)
    ax.set_xlim(region[0], region[1])
    ax.set_ylim(region[2], region[3])


# La línea solo cruza la región del nodo, no todo el mapa
def dibujar_corte(ax, nodo, region, ancho):
    xmin, xmax, ymin, ymax = region
    color = COLORES_CORTE[nodo.eje]
    if nodo.eje == 0:
        ax.plot([nodo.corte, nodo.corte], [ymin, ymax], color=color, linewidth=ancho)
    else:
        ax.plot([xmin, xmax], [nodo.corte, nodo.corte], color=color, linewidth=ancho)


def dibujar_cortes(ax, nodo, region, niveles, ancho):
    if niveles == 0 or nodo.es_hoja():
        return
    dibujar_corte(ax, nodo, region, ancho)
    izquierda, derecha = partir_region(nodo, region)
    dibujar_cortes(ax, nodo.izquierda, izquierda, niveles - 1, ancho)
    dibujar_cortes(ax, nodo.derecha, derecha, niveles - 1, ancho)


# Igual que kdtree.buscar, pero guarda los nodos visitados y sus regiones.
# Está aparte para no afectar los tiempos del experimento.
def buscar_con_registro(nodo, q, region, mejor, mejor_d2, visitados):
    visitados.append((nodo, region))
    if nodo.es_hoja():
        d2 = kdtree.distancia2(q, nodo.punto)
        if d2 < mejor_d2:
            return nodo.punto, d2
        return mejor, mejor_d2

    izquierda, derecha = partir_region(nodo, region)
    diferencia = q[nodo.eje] - nodo.corte
    if diferencia <= 0:
        cercana, region_c = nodo.izquierda, izquierda
        lejana, region_l = nodo.derecha, derecha
    else:
        cercana, region_c = nodo.derecha, derecha
        lejana, region_l = nodo.izquierda, izquierda

    mejor, mejor_d2 = buscar_con_registro(cercana, q, region_c, mejor, mejor_d2, visitados)
    if diferencia ** 2 < mejor_d2:
        mejor, mejor_d2 = buscar_con_registro(lejana, q, region_l, mejor, mejor_d2, visitados)
    return mejor, mejor_d2


def punto_leyenda(color, texto):
    return Line2D([], [], marker='o', linestyle='', color=color, markersize=8, label=texto)


# Marca el centro del mapa con una estrella
def marcar_city_hall(ax, centro):
    ax.scatter(centro[0], centro[1], marker='*', s=330, color=AMARILLO,
               edgecolors='black', zorder=7)


def estrella_leyenda():
    return Line2D([], [], marker='*', linestyle='', color=AMARILLO, markeredgecolor='black',
                  markersize=15, label='City Hall (centro del mapa)')


def lineas_leyenda():
    return [Line2D([], [], color=COLORES_CORTE[0], linewidth=2,
                   label='Corte en x: izquierda = oeste, derecha = este'),
            Line2D([], [], color=COLORES_CORTE[1], linewidth=2,
                   label='Corte en y: izquierda = sur, derecha = norte')]


def guardar(fig, nombre):
    os.makedirs('resultados', exist_ok=True)
    fig.savefig('resultados/' + nombre, dpi=150, facecolor='white')
    print('Figura guardada: resultados/' + nombre)


# Figura 1: cómo se va dividiendo el mapa hasta tener un vértice por región
def figura_construccion(G, raiz, puntos, consultas, centro, region):
    fig, cuadros = plt.subplots(3, 2, figsize=(13, 20.5))
    cuadros = cuadros.flat

    for i, niveles in enumerate([1, 2, 4, 6]):
        dibujar_mapa(G, cuadros[i], puntos, region, ancho_calle=0.4, tam_punto=1)
        dibujar_cortes(cuadros[i], raiz, region, niveles, ancho=2)
        cuadros[i].set_title(f'Niveles de cortes: {niveles}   Regiones: {2 ** niveles}', fontsize=14)

    # Árbol completo (100 alcanza para todos los niveles)
    dibujar_mapa(G, cuadros[4], puntos, region, ancho_calle=0.1, tam_punto=0)
    dibujar_cortes(cuadros[4], raiz, region, 100, ancho=0.3)
    cuadros[4].set_title(f'Árbol completo   Regiones: {len(puntos):,}', fontsize=14)

    # Acercamiento de 1 km x 1 km al árbol completo
    vista = (centro[0] - 500, centro[0] + 500, centro[1] - 500, centro[1] + 500)
    dibujar_mapa(G, cuadros[5], puntos, vista, ancho_calle=4, tam_punto=40)
    dibujar_cortes(cuadros[5], raiz, region, 100, ancho=1.2)
    cuadros[5].set_title('Acercamiento al City Hall: un vértice por región', fontsize=14)

    for i in range(6):
        if i < 4:
            cuadros[i].scatter([q[0] for q in consultas], [q[1] for q in consultas],
                               s=45, color=ROJO, edgecolors='white', zorder=4)
        marcar_city_hall(cuadros[i], centro)

    fig.suptitle('Construcción del árbol KD en el mapa de Los Ángeles', fontsize=19)
    fig.legend(handles=lineas_leyenda() + [
        punto_leyenda(GRIS, 'Vértice del mapa (está en el árbol)'),
        punto_leyenda(ROJO, 'Coordenada GPS (no está en el árbol)'),
        estrella_leyenda(),
    ], loc='lower center', ncol=2, fontsize=13, frameon=False)
    fig.subplots_adjust(left=0.02, right=0.98, bottom=0.07, top=0.94, wspace=0.04, hspace=0.08)
    guardar(fig, 'kdtree_construccion.png')


def contar_vertices(nodo):
    if nodo.es_hoja():
        return 1
    return contar_vertices(nodo.izquierda) + contar_vertices(nodo.derecha)


# Dibuja cada corte en el mapa y en el árbol con el mismo número.
# La raíz es 1 y los hijos del nodo i son 2i y 2i + 1.
def dibujar_arbol(ax_mapa, ax_arbol, nodo, region, numero, nivel, x):
    xmin, xmax, ymin, ymax = region
    cantidad = contar_vertices(nodo)

    # En el último nivel se pone la letra de la región (el árbol real sigue)
    if nivel == NIVELES_ARBOL:
        letra = chr(ord('A') + numero - 2 ** NIVELES_ARBOL)
        ax_mapa.text((xmin + xmax) / 2, (ymin + ymax) / 2, letra, fontsize=20,
                     fontweight='bold', ha='center', va='center', zorder=5,
                     bbox=dict(facecolor='white', edgecolor='none', alpha=0.8))
        ax_arbol.text(x, -nivel, f'{letra}\n{cantidad}\nvértices\n⋮', fontsize=13,
                      ha='center', va='center', bbox=dict(facecolor='#f0f0f0', edgecolor='none'))
        return

    # Corte en el mapa
    dibujar_corte(ax_mapa, nodo, region, ancho=2.5)
    color = COLORES_CORTE[nodo.eje]
    if nodo.eje == 0:
        x_mapa, y_mapa = nodo.corte, ymin + (ymax - ymin) / 4
    else:
        x_mapa, y_mapa = (xmin + xmax) / 2, nodo.corte
    ax_mapa.text(x_mapa, y_mapa, str(numero), fontsize=13, fontweight='bold',
                 ha='center', va='center', zorder=6,
                 bbox=dict(boxstyle='circle', facecolor='white', edgecolor=color, linewidth=2))

    # El mismo corte en el árbol
    nombre_eje = 'xy'[nodo.eje]
    ax_arbol.text(x, -nivel, f'Corte {numero}\n{nombre_eje} = {nodo.corte:,.1f}\n{cantidad:,} vértices',
                  fontsize=12, ha='center', va='center', zorder=3,
                  bbox=dict(boxstyle='round', facecolor='white', edgecolor=color, linewidth=2))

    separacion = 1 / 2 ** (nivel + 2)
    izquierda, derecha = partir_region(nodo, region)
    for hijo, region_hijo, num_hijo, x_hijo in [
            (nodo.izquierda, izquierda, 2 * numero, x - separacion),
            (nodo.derecha, derecha, 2 * numero + 1, x + separacion)]:
        ax_arbol.plot([x, x_hijo], [-nivel, -nivel - 1], color='#999999', zorder=1)
        dibujar_arbol(ax_mapa, ax_arbol, hijo, region_hijo, num_hijo, nivel + 1, x_hijo)


# Figura 2: los mismos cortes en el mapa y en el árbol
def figura_arbol(G, raiz, puntos, centro, region):
    fig, (ax_mapa, ax_arbol) = plt.subplots(2, 1, figsize=(17, 22), height_ratios=[1.75, 1])
    dibujar_mapa(G, ax_mapa, puntos, region, ancho_calle=0.4, tam_punto=1)
    dibujar_arbol(ax_mapa, ax_arbol, raiz, region, numero=1, nivel=0, x=0.5)
    marcar_city_hall(ax_mapa, centro)

    ax_mapa.set_title('En el mapa de Los Ángeles: cada corte divide una región', fontsize=17)
    ax_arbol.set_title('En el árbol: cada corte es un nodo interno', fontsize=17)
    ax_arbol.set_xlim(0, 1)
    ax_arbol.set_ylim(-NIVELES_ARBOL - 0.45, 0.35)
    ax_arbol.axis('off')

    fig.suptitle(f'Los primeros {NIVELES_ARBOL} niveles del árbol KD: '
                 f'{2 ** NIVELES_ARBOL - 1} cortes y {2 ** NIVELES_ARBOL} regiones', fontsize=21)
    fig.legend(handles=lineas_leyenda() + [estrella_leyenda()], loc='lower center', ncol=3, fontsize=15, frameon=False)
    fig.subplots_adjust(left=0.03, right=0.97, bottom=0.04, top=0.93, hspace=0.07)
    guardar(fig, 'kdtree_arbol.png')


# Figura 3: acercamiento a una búsqueda
def figura_busqueda(G, raiz, puntos, q, region):
    visitados = []
    cercano, d2 = buscar_con_registro(raiz, q, region, None, float('inf'), visitados)
    radio = d2 ** 0.5
    hojas = [(nodo.punto, reg) for nodo, reg in visitados if nodo.es_hoja()]

    # Tamaño del acercamiento para que quepan todos los puntos revisados
    lado = radio
    for punto, _ in hojas:
        lado = max(lado, abs(punto[0] - q[0]), abs(punto[1] - q[1]))
    lado = lado * 1.5
    vista = (q[0] - lado, q[0] + lado, q[1] - lado, q[1] + lado)

    fig, ax = plt.subplots(figsize=(13, 14.5))
    # Calles anchas para que se vean debajo de los cortes
    dibujar_mapa(G, ax, puntos, vista, ancho_calle=7, tam_punto=40)
    dibujar_cortes(ax, raiz, region, niveles=100, ancho=1)    # 100 = todos los niveles

    for punto, (xmin, xmax, ymin, ymax) in hojas:
        ax.add_patch(Rectangle((xmin, ymin), xmax - xmin, ymax - ymin,
                               color=AZUL_CLARO, zorder=0))
        ax.scatter(punto[0], punto[1], s=80, color='black', edgecolors='white', zorder=4)
    ax.add_patch(Circle(q, radio, fill=False, linestyle='--', linewidth=1.5, zorder=4))
    ax.plot([q[0], cercano[0]], [q[1], cercano[1]], color='black', zorder=4)
    ax.scatter(cercano[0], cercano[1], s=150, color=AZUL, edgecolors='white', zorder=5)
    ax.scatter(q[0], q[1], s=150, color=ROJO, edgecolors='white', zorder=5)

    ax.set_title(f'Los Ángeles, coordenada {COORDENADA}: se revisaron {len(hojas)} de '
                 f'{len(puntos):,} hojas; las demás se podaron', fontsize=15)
    fig.legend(handles=[
        punto_leyenda(ROJO, 'Coordenada GPS'),
        punto_leyenda(AZUL, f'Vértice más cercano ({radio:.1f} m)'),
        punto_leyenda('black', 'Otro vértice revisado'),
        punto_leyenda(GRIS, 'Vértice no revisado (podado)'),
        Patch(color=AZUL_CLARO, label='Región de una hoja revisada'),
        Line2D([], [], color='black', linestyle='--', label='Círculo hasta el más cercano'),
        Line2D([], [], color=COLORES_CORTE[0], label='Corte en x'),
        Line2D([], [], color=COLORES_CORTE[1], label='Corte en y'),
        Line2D([], [], color=GRIS_CALLE, linewidth=7, label='Calle'),
    ], loc='lower center', ncol=3, fontsize=12, frameon=False)
    fig.subplots_adjust(left=0.03, right=0.97, bottom=0.10, top=0.95)
    guardar(fig, 'kdtree_busqueda.png')


def main():
    G = mapa.cargar_grafo()
    puntos = mapa.puntos_del_grafo(G)
    conversor = mapa.crear_conversor(G)
    consultas = [mapa.latlon_a_xy(conversor, lat, lon) for lat, lon in generar_coordenadas(G)]
    centro = mapa.latlon_a_xy(conversor, mapa.CENTRO[0], mapa.CENTRO[1])
    raiz = kdtree.construir_kd(puntos)
    region = region_del_mapa(puntos)

    figura_construccion(G, raiz, puntos, consultas, centro, region)
    figura_arbol(G, raiz, puntos, centro, region)
    figura_busqueda(G, raiz, puntos, consultas[COORDENADA - 1], region)
    plt.show()    # abre las figuras en ventanas donde se puede hacer zoom


if __name__ == '__main__':
    main()
