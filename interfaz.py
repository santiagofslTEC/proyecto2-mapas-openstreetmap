"""Mapa interactivo para planear rutas y consultar centros de salud."""

import math
import multiprocessing
import time
from textwrap import wrap

import matplotlib.pyplot as plt
from matplotlib.backend_bases import MouseButton
from matplotlib.patches import FancyBboxPatch
from matplotlib.text import Text
from matplotlib.widgets import Button
from pyproj.enums import TransformDirection
from shapely.geometry import Point

import busquedas
import emergencias
import kdtree
import visualizacion_emergencias as visual

FONDO = '#0c1525'
PANEL = '#16243a'
BOTON = '#253952'
TEXTO = '#f1f5fb'
SUAVE = '#adbed5'
ACTIVO = '#99e2d6'
ERROR = '#ffb1a8'
ALGORITMOS = {
    'A*': busquedas.buscar_astar,
    'BFS': busquedas.buscar_bfs,
    'DFS': busquedas.buscar_dfs,
    'UCS': busquedas.buscar_ucs,
    'IDDFS': busquedas.buscar_iddfs,
    'Bidireccional': busquedas.buscar_bidireccional,
    'Greedy Best-First': busquedas.buscar_greedy,
}
LIMITE_IDDFS = 5
LIMITE_RUTA = 12
LIMITE_INICIO = 25


def calcular_rutas(G, conexion):
    """Proceso separado para poder detener una búsqueda sin bloquear el mapa."""
    with conexion:
        conexion.send(None)  # El grafo ya está disponible en el proceso.
        while True:
            try:
                algoritmo, origen, destino = conexion.recv()
            except EOFError:
                return
            inicio = time.perf_counter()
            try:
                ruta = ALGORITMOS[algoritmo](G, origen, destino)
                conexion.send(('ok', ruta, time.perf_counter() - inicio))
            except Exception:
                conexion.send(('error', None, time.perf_counter() - inicio))


class BusquedaPlaneador:
    def __init__(self, G):
        self.G = G
        self.proceso = None
        self.conexion = None
        self.pendiente = None
        self.listo = False

    def iniciar(self, algoritmo, origen, destino):
        self.pendiente = (algoritmo, origen, destino)
        if self.listo:
            self.enviar()
            return
        contexto = multiprocessing.get_context('spawn')
        conexion, hija = contexto.Pipe()
        self.conexion = conexion
        self.proceso = contexto.Process(target=calcular_rutas, args=(self.G, hija), daemon=True)
        try:
            self.proceso.start()
        except Exception:
            self.proceso = None
            self.cerrar()
            raise
        finally:
            hija.close()
        self.plazo = time.monotonic() + LIMITE_INICIO

    def enviar(self):
        algoritmo = self.pendiente[0]
        self.limite = LIMITE_IDDFS if algoritmo == 'IDDFS' else LIMITE_RUTA
        self.plazo = time.monotonic() + self.limite
        self.conexion.send(self.pendiente)

    def consultar(self):
        try:
            if self.conexion.poll():
                resultado = self.conexion.recv()
                if not self.listo:
                    self.listo = True
                    self.enviar()
                    return None
                self.pendiente = None
                if resultado[2] > self.limite:
                    return 'limite', None, self.limite
                return resultado
            if not self.proceso.is_alive():
                self.cerrar()
                return 'error', None, None
            if time.monotonic() >= self.plazo:
                resultado = ('limite', None, self.limite) if self.listo else ('inicio', None, None)
                self.cerrar()
                return resultado
        except (EOFError, OSError):
            self.cerrar()
            return 'error', None, None

    def cerrar(self):
        if self.conexion is not None:
            self.conexion.close()
        if self.proceso is not None:
            if self.proceso.is_alive():
                self.proceso.terminate()
            self.proceso.join(timeout=0.1)
            if self.proceso.is_alive():
                self.proceso.kill()
                self.proceso.join(timeout=0.1)
            if not self.proceso.is_alive():
                self.proceso.close()
        self.proceso = self.conexion = self.pendiente = None
        self.listo = False


def tipo_visible(centro):
    # La ficha local de New Horizon conserva la etiqueta OSM de hospital.
    # Su proveedor describe un consultorio de terapias de hidratación.
    if centro['id'] == 'node/12545765303':
        return 'Clínica de hidratación'
    return emergencias.tipo_centro(centro)


class Interfaz:
    def __init__(self, servicio):
        self.servicio = servicio
        self.servicios = {'todos': servicio}
        self.filtro = 'todos'
        self.G = servicio['grafo']
        self.busqueda = BusquedaPlaneador(self.G)
        self.modo = 'planeador'
        self.algoritmo = 'A*'
        self.origen = self.destino = None
        self.artistas = []
        self.botones = []
        self.destacada = None

        self.fig = plt.figure(figsize=(12.4, 8.8), facecolor=FONDO)
        self.fig.canvas.manager.set_window_title('Rutas y centros de salud · Los Ángeles')
        self.ax = self.fig.add_axes((0.03, 0.115, 0.565, 0.79), anchor='W')
        visual.mapa_base(self.ax, self.G, servicio['area'])
        self.limites = self.ax.get_xlim(), self.ax.get_ylim()
        self.voronoi = visual.capa_voronoi(self.ax, servicio['regiones'], alpha=0.23)
        self.voronoi.set_visible(False)
        self.centros = visual.marcar_centros(self.ax, servicio['centros'], tipo_visible)

        self.fig.text(0.031, 0.95, 'Rutas y centros de salud', color=TEXTO,
                      fontsize=23, fontweight='bold')
        self.fig.text(0.033, 0.922, 'LOS ÁNGELES  /  RED VIAL DE OPENSTREETMAP',
                      color=SUAVE, fontsize=8)
        self.ax.legend(handles=visual.simbolos_leyenda(True, ruta_label='Ruta calculada'),
                       loc='lower left', bbox_to_anchor=(0, -0.094), frameon=False,
                       labelcolor=TEXTO, fontsize=8.2, ncol=3, borderaxespad=0,
                       handlelength=1.35, columnspacing=1.4)
        self.fig.text(0.033, 0.022, '© OpenStreetMap contributors', color=SUAVE, fontsize=8)
        self.fig.text(0.234, 0.022, 'Rueda para zoom · Barra de Matplotlib para desplazar',
                      color=SUAVE, fontsize=8)

        panel = self.fig.add_axes((0.612, 0.115, 0.358, 0.79), facecolor=PANEL)
        panel.set(xticks=[], yticks=[])
        for borde in panel.spines.values():
            borde.set_visible(False)

        def texto(x, y, contenido, tamano=9, color=SUAVE, peso='normal'):
            return panel.text(x, y, contenido, transform=panel.transAxes,
                              color=color, fontsize=tamano, va='top', fontweight=peso)

        self.control_titulo = texto(.05, .81, 'ALGORITMO DEL PLANEADOR', 8, SUAVE, 'bold')
        self.instruccion = texto(.05, .63, '')
        self.estado = texto(.05, .585, '', 13, ACTIVO, 'bold')
        self.detalle = texto(.05, .53, '', 9.5, TEXTO)
        self.aviso = texto(.05, .097,
                           'Proximidad geométrica. La capacidad de atención\nde urgencias queda fuera del cálculo.',
                           8.2)
        self.tarjetas = {}
        for clave, etiqueta, x, y in [
            ('distancia', 'DISTANCIA', .05, .298), ('calculo', 'TIEMPO DE CÁLCULO', .515, .298),
            ('algoritmo', 'ALGORITMO', .05, .167), ('vertices', 'VÉRTICES DE LA RUTA', .515, .167),
        ]:
            panel.add_patch(FancyBboxPatch((x, y), .435, .112, transform=panel.transAxes,
                                          boxstyle='round,pad=0.007,rounding_size=0.013',
                                          facecolor=BOTON, linewidth=0))
            texto(x + .028, y + .092, etiqueta, 7.6, SUAVE, 'bold')
            self.tarjetas[clave] = texto(x + .028, y + .056, '—', 12, TEXTO, 'bold')
        self.traslado = texto(.05, .027, '', 8.2)

        self.boton_planeador = self.crear_boton((.63, .839, .151, .046), 'Planeador',
                                               lambda _: self.cambiar_modo('planeador'))
        self.boton_emergencias = self.crear_boton((.792, .839, .159, .046), 'Emergencias',
                                                 lambda _: self.cambiar_modo('emergencias'))
        self.boton_voronoi = self.crear_boton((.63, .786, .19, .042), 'Mostrar Voronoi',
                                             self.alternar_voronoi)
        self.boton_limpiar = self.crear_boton((.832, .786, .119, .042), 'Limpiar', self.limpiar)
        self.botones_algoritmos = {}
        for i, nombre in enumerate(ALGORITMOS):
            etiqueta = 'Greedy' if nombre == 'Greedy Best-First' else nombre
            self.botones_algoritmos[nombre] = self.crear_boton(
                (.63 + (i % 4) * .0815, .691 - (i // 4) * .044, .0765, .037),
                etiqueta, lambda _, n=nombre: self.elegir_algoritmo(n), tamano=8.4)
        self.botones_filtro = {}
        for filtro, etiqueta, x, ancho in [('todos', 'Todos los centros', .63, .16),
                                           ('hospitales', 'Solo hospitales', .8, .151)]:
            self.botones_filtro[filtro] = self.crear_boton(
                (x, .679, ancho, .047), etiqueta, lambda _, f=filtro: self.elegir_filtro(f))
        for x, ancho, etiqueta, accion in [
            (.716, .045, '+', lambda _: self.escalar_vista(0.8)),
            (.772, .045, '−', lambda _: self.escalar_vista(1.25)),
            (.828, .142, 'Restablecer vista', self.restablecer_vista),
        ]:
            self.crear_boton((x, .927, ancho, .039), etiqueta, accion)

        self.reloj = self.fig.canvas.new_timer(interval=50)
        self.reloj.add_callback(self.revisar_busqueda)
        self.cambiar_modo('planeador')
        self.fig.canvas.mpl_connect('button_press_event', self.clic_mapa)
        self.fig.canvas.mpl_connect('scroll_event', self.zoom)
        self.fig.canvas.mpl_connect('close_event', self.cerrar)
        self.fuentes = [(t, t.get_fontsize()) for t in self.fig.findobj(Text)]
        self.fig.canvas.mpl_connect('resize_event', self.ajustar_textos)

    def crear_boton(self, posicion, etiqueta, accion, tamano=9):
        ax = self.fig.add_axes(posicion)
        ax.set_navigate(False)
        for borde in ax.spines.values():
            borde.set_visible(False)
        boton = Button(ax, etiqueta, color=BOTON, hovercolor='#36536d')
        boton.label.set(color=TEXTO, fontsize=tamano)
        boton.on_clicked(accion)
        # Los controles de navegación necesitan conservar su callback.
        self.botones.append(boton)
        return boton

    def ajustar_textos(self, evento):
        ancho, alto = self.fig.get_size_inches()
        escala = min(ancho / 12.4, alto / 8.8, 1.2)
        for texto, tamano in self.fuentes:
            texto.set_fontsize(tamano * escala)

    def estado_boton(self, boton, activo):
        boton.color = ACTIVO if activo else BOTON
        boton.hovercolor = '#b8f3e8' if activo else '#36536d'
        boton.ax.set_facecolor(boton.color)
        boton.label.set_color(FONDO if activo else TEXTO)

    def cambiar_modo(self, modo):
        anterior = self.modo
        self.modo = modo
        emergencia = modo == 'emergencias'
        if anterior != modo:
            self.voronoi.set_visible(emergencia)
        self.aviso.set_visible(emergencia)
        self.estado_boton(self.boton_planeador, not emergencia)
        self.estado_boton(self.boton_emergencias, emergencia)
        self.control_titulo.set_text('ESTABLECIMIENTOS ACTIVOS' if emergencia else 'ALGORITMO DEL PLANEADOR')
        self.limpiar()

    def elegir_algoritmo(self, nombre):
        if self.modo != 'planeador' or nombre == self.algoritmo:
            return
        self.algoritmo = nombre
        self.limpiar()

    def elegir_filtro(self, filtro):
        if self.modo != 'emergencias' or filtro == self.filtro:
            return
        if filtro not in self.servicios:
            centros = [c for c in self.servicios['todos']['centros'] if tipo_visible(c) == 'Hospital']
            if not centros:
                self.mostrar_estado('Sin hospitales en el mapa', error=True)
                return
            regiones = emergencias.construir_voronoi(centros, self.servicio['area'])
            self.servicios[filtro] = dict(self.servicio, centros=centros, regiones=regiones)
        self.filtro = filtro
        self.servicio = self.servicios[filtro]
        visible = self.voronoi.get_visible()
        self.voronoi.remove()
        for artista in self.centros:
            artista.remove()
        self.voronoi = visual.capa_voronoi(self.ax, self.servicio['regiones'], alpha=.23)
        self.voronoi.set_visible(visible)
        self.centros = visual.marcar_centros(self.ax, self.servicio['centros'], tipo_visible)
        self.limpiar()

    def alternar_voronoi(self, evento=None):
        self.voronoi.set_visible(not self.voronoi.get_visible())
        self.actualizar_controles()
        self.fig.canvas.draw_idle()

    def actualizar_controles(self):
        visible = self.voronoi.get_visible()
        self.boton_voronoi.label.set_text('Ocultar Voronoi' if visible else 'Mostrar Voronoi')
        if self.destacada is not None:
            self.destacada.set_visible(visible)
        emergencia = self.modo == 'emergencias'
        for nombre, boton in self.botones_algoritmos.items():
            boton.ax.set_visible(not emergencia)
            boton.set_active(not emergencia)
            self.estado_boton(boton, nombre == self.algoritmo)
        for filtro, boton in self.botones_filtro.items():
            boton.ax.set_visible(emergencia)
            boton.set_active(emergencia)
            self.estado_boton(boton, filtro == self.filtro)
        cantidad = len(self.servicio['centros'])
        self.instruccion.set_text(f'{cantidad} activos · Haz clic en el mapa.' if emergencia
                                  else 'Elige dos puntos consecutivos sobre el mapa.')

    def limpiar(self, evento=None, dibujar=True):
        self.reloj.stop()
        if self.busqueda.pendiente is not None:
            self.busqueda.cerrar()
        for artista in self.artistas:
            artista.remove()
        self.artistas.clear()
        if self.destacada is not None:
            self.destacada.remove()
            self.destacada = None
        self.origen = self.destino = None
        self.actualizar_controles()
        self.actualizar_tarjetas()
        self.mostrar_estado('Selecciona una ubicación' if self.modo == 'emergencias'
                            else 'Selecciona el origen', dibujar=dibujar)

    def cerrar(self, evento=None):
        self.reloj.stop()
        self.busqueda.cerrar()

    def mostrar_estado(self, estado, detalle='', error=False, dibujar=True):
        self.estado.set_text(estado)
        self.estado.set_color(ERROR if error else ACTIVO)
        lineas = [r for linea in detalle.splitlines() for r in wrap(linea, width=47)]
        self.detalle.set_text('\n'.join(lineas))
        if dibujar:
            self.fig.canvas.draw_idle()

    def actualizar_tarjetas(self, ruta=None, tiempo=None):
        datos = dict.fromkeys(self.tarjetas, '—')
        datos['algoritmo'] = self.algoritmo if self.modo == 'planeador' else 'A*'
        if tiempo is not None:
            datos['calculo'] = f'{tiempo * 1000:.2f} ms' if tiempo < 1 else f'{tiempo:.2f} s'
        traslado = ''
        if ruta is not None:
            metros = busquedas.longitud_ruta(self.G, ruta)
            datos['distancia'] = f'{metros:.0f} m' if metros < 1000 else f'{metros / 1000:.2f} km'
            datos['vertices'] = str(len(ruta))
            tiempos = [datos_arista.get('travel_time') for _, _, datos_arista
                       in visual.aristas_ruta(self.G, ruta)]
            if all(t is not None and math.isfinite(t) and t >= 0 for t in tiempos):
                segundos = round(sum(tiempos))
                min_, seg = divmod(segundos, 60)
                traslado = f'Traslado estimado · {min_} min {seg:02d} s · Sin tráfico en vivo'
        for clave, texto in self.tarjetas.items():
            texto.set_text(datos[clave])
        self.traslado.set_text(traslado)

    def navegando(self):
        barra = self.fig.canvas.toolbar
        return bool(barra and getattr(barra, 'mode', ''))

    def clic_mapa(self, evento):
        if (evento.inaxes != self.ax or evento.button != MouseButton.LEFT or self.navegando()
                or evento.xdata is None or evento.ydata is None):
            return
        if self.busqueda.pendiente is not None:
            return
        x, y = evento.xdata, evento.ydata
        if not self.servicio['area'].covers(Point(x, y)):
            self.limpiar(dibujar=False)
            self.mostrar_estado('Fuera del área de servicio', 'Elige un punto dentro del mapa.', error=True)
        elif self.modo == 'emergencias':
            self.consultar_emergencia(x, y)
        else:
            self.seleccionar_vertice(x, y)

    def zoom(self, evento):
        if (evento.inaxes != self.ax or self.navegando()
                or evento.xdata is None or evento.ydata is None or not evento.step):
            return
        self.escalar_vista(1.25 if evento.step < 0 else 0.8, (evento.xdata, evento.ydata))

    def escalar_vista(self, factor, centro=None):
        xmin, xmax = self.ax.get_xlim()
        ymin, ymax = self.ax.get_ylim()
        x, y = centro if centro is not None else ((xmin + xmax) / 2, (ymin + ymax) / 2)
        self.ax.set_xlim(x + (xmin - x) * factor, x + (xmax - x) * factor)
        self.ax.set_ylim(y + (ymin - y) * factor, y + (ymax - y) * factor)
        self.registrar_vista()

    def restablecer_vista(self, evento=None):
        self.ax.set_xlim(*self.limites[0])
        self.ax.set_ylim(*self.limites[1])
        self.registrar_vista()

    def registrar_vista(self):
        barra = self.fig.canvas.toolbar
        if barra:
            barra.push_current()
        self.fig.canvas.draw_idle()

    def marcar_vertice(self, vertice, color, marca='o'):
        nodo = self.G.nodes[vertice]
        self.artistas.append(visual.marcador(self.ax, nodo['x'], nodo['y'], color, marca))

    def seleccionar_vertice(self, x, y):
        if self.destino is not None:
            self.limpiar(dibujar=False)
        punto, _ = kdtree.vecino_mas_cercano(self.servicio['raiz'], (x, y))
        vertice = punto[2]
        if self.origen is None:
            self.origen = vertice
            self.marcar_vertice(vertice, visual.ORIGEN)
            self.mostrar_estado('Selecciona el destino')
            return
        self.destino = vertice
        self.marcar_vertice(vertice, visual.DESTINO, 'D')
        self.mostrar_estado('Calculando ruta', 'Pulsa Limpiar para cancelar la búsqueda.')
        try:
            self.busqueda.iniciar(self.algoritmo, self.origen, self.destino)
        except (OSError, RuntimeError):
            self.busqueda.cerrar()
            self.mostrar_estado('Error de búsqueda', 'No se pudo iniciar el cálculo.', error=True)
            return
        self.reloj.start()

    def revisar_busqueda(self):
        if self.busqueda.pendiente is None:
            return
        resultado = self.busqueda.consultar()
        if resultado is None:
            return
        self.reloj.stop()
        estado, ruta, tiempo = resultado
        if estado == 'ok' and busquedas.ruta_valida(self.G, ruta, self.origen, self.destino):
            self.artistas.extend(visual.dibujar_ruta(self.ax, self.G, ruta))
            self.actualizar_tarjetas(ruta, tiempo)
            self.mostrar_estado('Ruta encontrada')
            return
        self.actualizar_tarjetas(tiempo=tiempo)
        if estado == 'limite':
            self.mostrar_estado('Tiempo de búsqueda agotado', f'Límite de cálculo de {tiempo:g} s.',
                                error=True)
        elif estado == 'ok' and ruta is None:
            self.mostrar_estado('Sin ruta vial', 'El destino es inalcanzable desde el origen.',
                                error=True)
        else:
            self.mostrar_estado('Error de búsqueda', 'No se pudo completar el cálculo.', error=True)

    def consultar_emergencia(self, x, y):
        self.limpiar(dibujar=False)
        lon, lat = self.servicio['conversor'].transform(x, y, direction=TransformDirection.INVERSE)
        resultado = emergencias.atender_emergencia(self.servicio, lat, lon)
        centro = resultado['hospital']
        self.actualizar_tarjetas(resultado['ruta'], resultado['tiempo_calculo_s'])
        if centro is None:
            self.mostrar_estado('Consulta sin asignación', resultado['detalle'], error=True)
            return
        self.origen, self.destino = resultado['origen'], resultado['destino']
        self.destacada = visual.capa_voronoi(self.ax, [resultado['region']], alpha=.70, destacar=True)
        self.destacada.set_visible(self.voronoi.get_visible())
        hospital = tipo_visible(centro) == 'Hospital'
        self.artistas.append(visual.marcador(self.ax, centro['x'], centro['y'],
                                             visual.HOSPITAL if hospital else visual.CENTRO,
                                             'P' if hospital else 'o'))
        self.marcar_vertice(self.origen, visual.ORIGEN)
        self.marcar_vertice(self.destino, visual.DESTINO, 'D')
        texto = f'{centro["nombre"]}\n{tipo_visible(centro)}'
        if resultado['estado'] == 'ok':
            self.artistas.extend(visual.dibujar_ruta(self.ax, self.G, resultado['ruta']))
            self.mostrar_estado('Ruta de emergencia encontrada', texto)
        else:
            titulo = ('Centro inalcanzable' if resultado['estado'] == 'hospital_inalcanzable'
                      else 'Error al calcular la ruta')
            self.mostrar_estado(titulo, texto, error=True)


def main():
    # La interfaz utiliza el conjunto evaluado y guardado localmente.
    if not emergencias.ARCHIVO_CENTROS.is_file():
        raise FileNotFoundError(f'Falta el archivo local {emergencias.ARCHIVO_CENTROS}.')
    servicio = emergencias.preparar_servicio()
    G = servicio['grafo']
    nodo = next(iter(G))
    busquedas.ProblemaRuta(G, nodo, nodo).heuristic(nodo)
    interfaz = Interfaz(servicio)
    if interfaz.fig.canvas.toolbar:
        interfaz.fig.canvas.toolbar.push_current()
    try:
        plt.show()
    finally:
        interfaz.cerrar()


if __name__ == '__main__':
    multiprocessing.freeze_support()
    main()
