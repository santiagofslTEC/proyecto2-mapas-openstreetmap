"""Mapa interactivo para planear rutas y consultar el centro asignado por Voronoi."""

import time
from textwrap import fill

import matplotlib.pyplot as plt
from matplotlib.backend_bases import MouseButton
from matplotlib.widgets import Button
from pyproj.enums import TransformDirection
from shapely.geometry import Point

import busquedas
import emergencias
import kdtree
import visualizacion_emergencias as visual

FONDO = '#0c1525'
PANEL = '#16243a'
TEXTO = '#f1f5fb'
SUAVE = '#adbed5'
ACTIVO = '#99e2d6'
ERROR = '#ffb1a8'


class Interfaz:
    def __init__(self, servicio):
        self.servicio = servicio
        self.G = servicio['grafo']
        self.modo = 'planeador'
        self.origen = None
        self.destino = None
        self.artistas = []

        self.fig = plt.figure(figsize=(11.4, 8), facecolor=FONDO)
        self.fig.canvas.manager.set_window_title('Rutas y centros de salud · Los Ángeles')
        self.ax = self.fig.add_axes((0.042, 0.1, 0.585, 0.77), anchor='W')
        visual.mapa_base(self.ax, self.G, servicio['area'])
        self.voronoi = visual.capa_voronoi(self.ax, servicio['regiones'])
        self.voronoi.set_visible(False)
        visual.marcar_centros(self.ax, servicio['centros'])

        self.fig.text(0.042, 0.93, 'Rutas y centros de salud', color=TEXTO,
                      fontsize=25, fontweight='bold')
        self.fig.text(0.044, 0.89, 'LOS ÁNGELES  /  RED VIAL DE OPENSTREETMAP',
                      color=SUAVE, fontsize=9)
        self.fig.text(0.044, 0.062, 'Rueda para acercar · Barra de herramientas para desplazar y restablecer',
                      color=SUAVE, fontsize=9)
        self.fig.text(0.044, 0.037, '© OpenStreetMap contributors', color=SUAVE, fontsize=8)

        panel = self.fig.add_axes((0.635, 0.1, 0.325, 0.77), facecolor=PANEL)
        panel.set(xticks=[], yticks=[])
        for borde in panel.spines.values():
            borde.set_visible(False)
        self.instruccion = panel.text(0.055, 0.76, '', transform=panel.transAxes,
                                      color=SUAVE, fontsize=10, va='top', linespacing=1.5)
        self.estado = panel.text(0.055, 0.63, '', transform=panel.transAxes,
                                 color=TEXTO, fontsize=12, va='top', fontweight='bold')
        self.detalle = panel.text(0.055, 0.55, '', transform=panel.transAxes,
                                  color=TEXTO, fontsize=10, va='top', linespacing=1.55)
        self.aviso = panel.text(0.055, 0.30,
                                'Asignación por proximidad geométrica.\nLa capacidad médica queda fuera\ndel cálculo.',
                                transform=panel.transAxes, color=SUAVE,
                                fontsize=9, va='top', linespacing=1.5, visible=False)
        leyenda = panel.legend(handles=visual.simbolos_leyenda(True), loc='lower left',
                               bbox_to_anchor=(0.045, 0.018), frameon=False,
                               labelcolor=TEXTO, fontsize=9, ncol=2,
                               handlelength=1.4, columnspacing=0.7, borderaxespad=0)
        leyenda.set_in_layout(False)

        self.boton_planeador = self.crear_boton((0.651, 0.808, 0.14, 0.043),
                                               'Planeador', lambda evento: self.cambiar_modo('planeador'))
        self.boton_emergencias = self.crear_boton((0.804, 0.808, 0.14, 0.043),
                                                 'Emergencias', lambda evento: self.cambiar_modo('emergencias'))
        self.boton_voronoi = self.crear_boton((0.651, 0.752, 0.175, 0.04),
                                              'Mostrar Voronoi', self.alternar_voronoi)
        self.boton_limpiar = self.crear_boton((0.839, 0.752, 0.105, 0.04),
                                             'Limpiar', self.limpiar)
        self.cambiar_modo('planeador')
        self.fig.canvas.mpl_connect('button_press_event', self.clic_mapa)
        self.fig.canvas.mpl_connect('scroll_event', self.zoom)

    def crear_boton(self, posicion, etiqueta, accion):
        ax = self.fig.add_axes(posicion)
        boton = Button(ax, etiqueta, color='#263952', hovercolor='#38506e')
        boton.label.set(color=TEXTO, fontsize=9)
        boton.on_clicked(accion)
        return boton

    def cambiar_modo(self, modo):
        self.modo = modo
        emergencia = modo == 'emergencias'
        self.voronoi.set_visible(emergencia)
        self.aviso.set_visible(emergencia)
        for boton, activo in [(self.boton_planeador, not emergencia),
                               (self.boton_emergencias, emergencia)]:
            boton.color = ACTIVO if activo else '#263952'
            boton.hovercolor = '#b1f1e6' if activo else '#38506e'
            boton.ax.set_facecolor(boton.color)
            boton.label.set_color(FONDO if activo else TEXTO)
        self.instruccion.set_text('Haz clic para localizar el centro\ny calcular la ruta.' if emergencia
                                  else 'Haz clic para elegir el origen\ny después el destino.')
        self.actualizar_boton_voronoi()
        self.limpiar()

    def actualizar_boton_voronoi(self):
        self.boton_voronoi.label.set_text('Ocultar Voronoi' if self.voronoi.get_visible()
                                          else 'Mostrar Voronoi')

    def alternar_voronoi(self, evento=None):
        self.voronoi.set_visible(not self.voronoi.get_visible())
        self.actualizar_boton_voronoi()
        self.fig.canvas.draw_idle()

    def limpiar(self, evento=None):
        for artista in self.artistas:
            artista.remove()
        self.artistas.clear()
        self.origen = self.destino = None
        self.mostrar_estado('Selecciona una ubicación' if self.modo == 'emergencias'
                            else 'Selecciona el origen')

    def mostrar_estado(self, estado, detalle='', error=False):
        self.estado.set_text(estado)
        self.estado.set_color(ERROR if error else ACTIVO)
        self.detalle.set_text('\n'.join(fill(linea, width=34) for linea in detalle.splitlines()))
        self.fig.canvas.draw_idle()

    def navegando(self):
        barra = self.fig.canvas.toolbar
        return bool(barra and getattr(barra, 'mode', ''))

    def clic_mapa(self, evento):
        if (evento.inaxes != self.ax or evento.button != MouseButton.LEFT or self.navegando()
                or evento.xdata is None or evento.ydata is None):
            return
        x, y = evento.xdata, evento.ydata
        if not self.servicio['area'].covers(Point(x, y)):
            self.limpiar()
            self.mostrar_estado('Fuera del área de servicio', 'Elige una ubicación dentro del mapa.',
                                error=True)
        elif self.modo == 'emergencias':
            self.consultar_emergencia(x, y)
        else:
            self.seleccionar_vertice(x, y)

    def zoom(self, evento):
        if (evento.inaxes != self.ax or self.navegando()
                or evento.xdata is None or evento.ydata is None or not evento.step):
            return
        factor = 1.25 if evento.step < 0 else 0.8
        xmin, xmax = self.ax.get_xlim()
        ymin, ymax = self.ax.get_ylim()
        x, y = evento.xdata, evento.ydata
        self.ax.set_xlim(x + (xmin - x) * factor, x + (xmax - x) * factor)
        self.ax.set_ylim(y + (ymin - y) * factor, y + (ymax - y) * factor)
        barra = self.fig.canvas.toolbar
        if barra:
            barra.push_current()
        self.fig.canvas.draw_idle()

    def marcar_vertice(self, vertice, color, marca='o'):
        nodo = self.G.nodes[vertice]
        self.artistas.append(visual.marcador(self.ax, nodo['x'], nodo['y'], color, marca))

    def seleccionar_vertice(self, x, y):
        if self.destino is not None:
            self.limpiar()
        punto, _ = kdtree.vecino_mas_cercano(self.servicio['raiz'], (x, y))
        vertice = punto[2]
        if self.origen is None:
            self.origen = vertice
            self.marcar_vertice(vertice, visual.ORIGEN)
            self.mostrar_estado('Selecciona el destino')
            return
        self.destino = vertice
        self.marcar_vertice(vertice, visual.DESTINO, 'D')
        inicio = time.perf_counter()
        ruta = busquedas.buscar_astar(self.G, self.origen, self.destino)
        tiempo_ms = (time.perf_counter() - inicio) * 1000
        if busquedas.ruta_valida(self.G, ruta, self.origen, self.destino):
            self.artistas.extend(visual.dibujar_ruta(self.ax, self.G, ruta))
            longitud = busquedas.longitud_ruta(self.G, ruta)
            self.mostrar_estado('Ruta encontrada', f'{longitud:,.0f} m de recorrido\nA* · {tiempo_ms:.2f} ms')
        else:
            self.mostrar_estado('Sin ruta vial', f'A* · {tiempo_ms:.2f} ms', error=True)

    def consultar_emergencia(self, x, y):
        self.limpiar()
        lon, lat = self.servicio['conversor'].transform(x, y,
                                                       direction=TransformDirection.INVERSE)
        resultado = emergencias.atender_emergencia(self.servicio, lat, lon)
        centro = resultado['hospital']
        if centro is None:
            self.mostrar_estado('Consulta sin asignación', resultado['detalle'], error=True)
            return
        self.origen, self.destino = resultado['origen'], resultado['destino']
        color = visual.HOSPITAL if emergencias.tipo_centro(centro) == 'Hospital' else visual.CENTRO
        self.artistas.append(visual.marcador(self.ax, centro['x'], centro['y'], color, '*'))
        self.marcar_vertice(self.origen, visual.ORIGEN)
        self.marcar_vertice(self.destino, visual.DESTINO, 'D')
        texto = f'{centro["nombre"]}\n{emergencias.tipo_centro(centro)}'
        tiempo = f'Consulta · {1000 * resultado["tiempo_calculo_s"]:.2f} ms'
        if resultado['estado'] == 'ok':
            self.artistas.extend(visual.dibujar_ruta(self.ax, self.G, resultado['ruta']))
            self.mostrar_estado('Centro asignado',
                                f'{texto}\n{resultado["longitud_m"]:,.0f} m de recorrido\n{tiempo}')
        else:
            titulo = ('Centro inalcanzable' if resultado['estado'] == 'hospital_inalcanzable'
                      else 'Error al calcular la ruta')
            self.mostrar_estado(titulo, f'{texto}\n{tiempo}', error=True)


def main():
    servicio = emergencias.preparar_servicio()
    G = servicio['grafo']
    nodo = next(iter(G))
    busquedas.ProblemaRuta(G, nodo, nodo).heuristic(nodo)
    interfaz = Interfaz(servicio)
    if interfaz.fig.canvas.toolbar:
        interfaz.fig.canvas.toolbar.push_current()
    plt.show()


if __name__ == '__main__':
    main()
