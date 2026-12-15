from otree.api import *
import csv
import random
import time
from pathlib import Path

doc = """
El margen de la derrota y la decisión de volver a competir
(Mendieta, Morocho y Silva, Universidad de Cuenca).

Pantallas y textos según el anexo D. El investigador controla el paso entre
etapas desde su panel: los participantes que terminan ven una pantalla de
espera y todos inician la siguiente etapa al mismo tiempo cuando el
investigador da la orden.
"""


class C(BaseConstants):
    NAME_IN_URL = 'margen'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 1
    LOTERIAS = [
        (1.20, 1.20),
        (1.00, 1.60),
        (0.85, 1.90),
        (0.70, 2.20),
        (0.50, 2.60),
        (0.10, 3.00),
    ]
    ARCHIVO_PILOTO = Path(__file__).parent / 'piloto.csv'
    # Etapas de la sesión (como en el panel del investigador del anexo).
    ETAPAS = [
        'Registro e instrucciones generales',   # 1
        'Ronda 1: instrucciones',                # 2
        'Ronda 1: sumas',                        # 3
        'Elección inicial y lotería',            # 4
        'Torneo: instrucciones',                 # 5
        'Torneo: sumas',                         # 6
        'Resultados del torneo',                 # 7
        'Elección para la ronda 3 y creencia',   # 8
        'Ronda 3: sumas',                        # 9
        'Cuestionario final',                    # 10
        'Pago',                                  # 11
    ]
    ETAPAS_TAREA = {3: 's1', 6: 's2', 9: 's3'}
    ETAPA_RESULTADOS = 7
    ETAPA_PAGO = 11


def nombre_etapa(k):
    return C.ETAPAS[k - 1] if 1 <= k <= len(C.ETAPAS) else ''


def money(x):
    return f'${float(x):.2f}'.replace('.', ',')


# ---------------------------------------------------------------------------
# Textos que cambian en la variante piloto (anexo, «Variante para el piloto»)
# ---------------------------------------------------------------------------


def textos(session):
    if session.config['piloto']:
        return dict(
            rival='otra persona de esta sala, elegida al azar',
            rival_r3='otra persona de esta sala, elegida al azar',
            personas='las personas de esta sesión',
        )
    return dict(
        rival='una persona que participó en una sesión anterior de este estudio, elegida al azar según una regla fija',
        rival_r3='una nueva persona de una sesión anterior, elegida con la misma regla',
        personas='las personas de las sesiones anteriores',
    )


def duracion_texto(session):
    s = session.config['duracion_ronda']
    if s % 60 == 0:
        m = s // 60
        return f'{m} minuto' if m == 1 else f'{m} minutos'
    return f'{s} segundos'


# ---------------------------------------------------------------------------
# Roles y estado de la sesión
# ---------------------------------------------------------------------------


def control_activo(session):
    return bool(session.config.get('control_investigador', True))


def es_investigador(player):
    if not control_activo(player.session):
        return False
    label = player.participant.label
    if label:
        return label.strip().lower() == 'investigador'
    return player.id_in_subsession == 1


def participantes(subsession):
    return [p for p in subsession.get_players() if not es_investigador(p)]


def cubiculo(player):
    label = player.participant.label
    if label:
        digitos = ''.join(ch for ch in label if ch.isdigit())
        return digitos.zfill(2) if digitos else label
    n = player.id_in_subsession - (1 if control_activo(player.session) else 0)
    return str(n).zfill(2)


def etapa(session):
    return session.vars.get('etapa', 0)


def creating_session(subsession):
    s = subsession.session
    s.vars['etapa'] = 0 if control_activo(s) else 1
    s.vars['ayuda'] = {}
    for p in subsession.get_players():
        p.es_investigador = es_investigador(p)


def abrir_etapa(session, subsession, nueva):
    """Pasa la sesión a la etapa `nueva` y ejecuta lo que corresponde a ese paso."""
    if nueva == C.ETAPA_RESULTADOS and not session.vars.get('resultados_listos'):
        resultados_torneo(subsession)
        session.vars['resultados_listos'] = True
    if nueva == C.ETAPA_PAGO and not session.vars.get('pagos_listos'):
        calcular_pagos(subsession)
        session.vars['pagos_listos'] = True
    if nueva in C.ETAPAS_TAREA:
        session.vars[f'inicio_{nueva}'] = time.time()
    session.vars['etapa'] = nueva


def terminaron(subsession, k):
    return [p for p in participantes(subsession) if p.en_espera >= k]


# ---------------------------------------------------------------------------
# Datos del piloto y emparejamiento
# ---------------------------------------------------------------------------

_cache_piloto = {}


def leer_piloto_archivo():
    if 'filas' not in _cache_piloto:
        filas = []
        with open(C.ARCHIVO_PILOTO, newline='', encoding='utf-8-sig') as f:
            for fila in csv.DictReader(f):
                try:
                    filas.append((int(fila['r1']), int(fila['torneo'])))
                except (KeyError, ValueError):
                    continue
        _cache_piloto['filas'] = filas
    return _cache_piloto['filas']


def filas_piloto(session):
    subidas = session.vars.get('piloto_subido')
    if subidas:
        return [tuple(x) for x in subidas]
    return leer_piloto_archivo()


def pool_rivales(player):
    if player.session.config['piloto']:
        return [
            (p.s1, p.s2)
            for p in participantes(player.subsession)
            if p.id_in_subsession != player.id_in_subsession
        ]
    return filas_piloto(player.session)


def candidatos(player):
    pool = pool_rivales(player)
    v = player.session.config['ventana']
    minimo = min(player.session.config['min_rivales'], len(pool))
    while True:
        c = [p for p in pool if abs(p[0] - player.s1) <= v]
        if len(c) >= minimo or v > 40:
            return c, v
        v += 1


def cortes_cuartiles(player):
    puntajes = sorted(t for _, t in pool_rivales(player)) or [0]
    n = len(puntajes)
    return [puntajes[int(q * (n - 1))] for q in (0.25, 0.5, 0.75)]


def supera(propio, rival):
    if propio != rival:
        return propio > rival, False
    return random.random() < 0.5, True


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


class Player(BasePlayer):
    es_investigador = models.BooleanField(initial=False)
    en_espera = models.IntegerField(initial=-1, doc='Última pantalla de espera alcanzada')
    err_actual = models.IntegerField(initial=0)
    errores_comprension = models.IntegerField(initial=0)

    sexo = models.StringField(choices=['Mujer', 'Hombre', 'Prefiero no responder'])

    comp_r1 = models.IntegerField(blank=True)
    comp_inicial = models.IntegerField(blank=True)
    comp_torneo = models.IntegerField(blank=True)

    s1 = models.IntegerField(initial=0, doc='Sumas correctas en la ronda 1')
    s2 = models.IntegerField(initial=0, doc='Sumas correctas en el torneo')
    s3 = models.IntegerField(initial=0, doc='Sumas correctas en la ronda 3')
    intentos1 = models.IntegerField(initial=0)
    intentos2 = models.IntegerField(initial=0)
    intentos3 = models.IntegerField(initial=0)
    problema = models.StringField(blank=True)
    solucion = models.IntegerField(blank=True)

    eleccion_inicial = models.StringField(choices=['pieza', 'comparar'])
    loteria = models.IntegerField(choices=[1, 2, 3, 4, 5, 6])

    ventana_usada = models.IntegerField()
    n_candidatos = models.IntegerField()
    rival_inicial = models.IntegerField()
    rival_torneo = models.IntegerField()
    rival_r3 = models.IntegerField()
    margen = models.IntegerField(doc='Puntaje del rival menos puntaje propio en el torneo')
    gano = models.BooleanField()
    empate = models.BooleanField()
    tipo = models.StringField(doc='gana, empate, estrecha o amplia')
    bloque = models.StringField()
    tratamiento = models.IntegerField(doc='0 = T0 solo resultado; 1 = T1 resultado y margen')

    eleccion_r3 = models.StringField(choices=['pieza', 'torneo'])
    creencia = models.IntegerField(choices=[1, 2, 3, 4])
    cuartil_real = models.IntegerField()

    edad = models.IntegerField(min=15, max=99)
    carrera = models.StringField()
    semestre = models.IntegerField(min=1, max=20)
    atrib_habilidad = models.IntegerField(choices=[1, 2, 3, 4, 5])
    margen_recordado = models.StringField(choices=['gane', 'perdi', 'empate', 'no'])
    margen_recordado_num = models.IntegerField(blank=True, min=0, max=99)

    pago_r1 = models.CurrencyField()
    pago_inicial = models.CurrencyField()
    pago_torneo = models.CurrencyField()
    pago_r3 = models.CurrencyField()
    decision_pagada = models.StringField()
    pago_decision = models.CurrencyField()
    moneda = models.StringField()
    pago_loteria = models.CurrencyField()
    pago_creencia = models.CurrencyField()


# ---------------------------------------------------------------------------
# Tarea de sumas
# ---------------------------------------------------------------------------


def nuevo_problema(player):
    numeros = [random.randint(10, 99) for _ in range(5)]
    player.problema = ' + '.join(str(n) for n in numeros)
    player.solucion = sum(numeros)


def tarea(player, data, campo, intentos):
    if data.get('tipo') == 'respuesta':
        try:
            r = int(data.get('valor'))
        except (TypeError, ValueError):
            r = None
        setattr(player, intentos, getattr(player, intentos) + 1)
        if r is not None and r == player.solucion:
            setattr(player, campo, getattr(player, campo) + 1)
        nuevo_problema(player)
    elif not player.field_maybe_none('problema'):
        nuevo_problema(player)
    return {player.id_in_group: dict(problema=player.problema, correctas=getattr(player, campo))}


def live_r1(player, data):
    return tarea(player, data, 's1', 'intentos1')


def live_torneo(player, data):
    return tarea(player, data, 's2', 'intentos2')


def live_r3(player, data):
    return tarea(player, data, 's3', 'intentos3')


def registrar_error(player, data):
    """Las pantallas con pregunta de comprensión avisan cada respuesta incorrecta."""
    if data.get('tipo') == 'error':
        player.errores_comprension += 1
        player.err_actual += 1
    return {player.id_in_group: dict(ok=True)}


def limpiar_ayuda(player):
    player.err_actual = 0
    ayuda = dict(player.session.vars.get('ayuda', {}))
    ayuda.pop(str(player.id_in_subsession), None)
    player.session.vars['ayuda'] = ayuda


# ---------------------------------------------------------------------------
# Resultados del torneo y asignación por bloques
# ---------------------------------------------------------------------------


def resultados_torneo(subsession):
    session = subsession.session
    corte = session.config['corte_estrecha']
    players = participantes(subsession)
    for p in players:
        c, v = candidatos(p)
        if not c:
            c, v = [(p.s1, p.s2)], v
        p.ventana_usada = v
        p.n_candidatos = len(c)
        rival = random.choice(c)
        p.rival_torneo = rival[1]
        p.rival_inicial = random.choice(c)[0]
        otros = [x for x in c if x is not rival] or c
        p.rival_r3 = random.choice(otros)[1]
        p.margen = p.rival_torneo - p.s2
        p.gano, p.empate = supera(p.s2, p.rival_torneo)
        if p.empate:
            p.tipo = 'empate'
        elif p.gano:
            p.tipo = 'gana'
        else:
            p.tipo = 'estrecha' if p.margen <= corte else 'amplia'
        cortes = cortes_cuartiles(p)
        p.cuartil_real = 1 + sum(1 for x in cortes if p.s2 > x)

    bloques = {}
    for p in players:
        grupo = p.tipo if p.tipo in ('estrecha', 'amplia') else 'gana_o_empata'
        p.bloque = f"{p.field_maybe_none('sexo') or 'Sin dato'} | {grupo}"
        bloques.setdefault(p.bloque, []).append(p)
    for miembros in bloques.values():
        random.shuffle(miembros)
        mitad = len(miembros) // 2
        for i, p in enumerate(miembros):
            if i < 2 * mitad:
                p.tratamiento = 1 if i < mitad else 0
            else:
                p.tratamiento = random.randint(0, 1)
    if session.config['piloto']:
        # En el piloto todos ven la versión T0 (anexo, variante para el piloto).
        for p in players:
            p.tratamiento = 0


def lineas_resultado(player):
    s = lambda n: 'suma' if abs(n) == 1 else 'sumas'
    lineas = [
        'Ganó esta ronda.' if player.gano else 'No ganó esta ronda.',
        f'Usted resolvió {player.s2} {s(player.s2)} correctamente.',
    ]
    if player.tratamiento == 1:
        d = abs(player.margen)
        if d == 0:
            quien = 'le favoreció a usted.' if player.gano else 'favoreció a su rival.'
            lineas.append(f'Su rival resolvió {player.rival_torneo}. Empataron y el sorteo {quien}')
        else:
            verbo = 'ganó' if player.gano else 'perdió'
            lineas.append(f'Su rival resolvió {player.rival_torneo}. Usted {verbo} por {d} {s(d)}.')
    return lineas


# ---------------------------------------------------------------------------
# Pagos (si alguien no respondió por un problema técnico se usa la opción segura)
# ---------------------------------------------------------------------------


def calcular_pagos(subsession):
    cfg = subsession.session.config
    pieza, torneo = cfg['pago_pieza'], cfg['pago_torneo']
    for p in participantes(subsession):
        if p.field_maybe_none('rival_torneo') is None:
            continue
        p.pago_r1 = cu(pieza * p.s1)
        if (p.field_maybe_none('eleccion_inicial') or 'pieza') == 'pieza':
            p.pago_inicial = cu(pieza * p.s1)
        else:
            gana, _ = supera(p.s1, p.rival_inicial)
            p.pago_inicial = cu(torneo * p.s1 if gana else 0)
        p.pago_torneo = cu(torneo * p.s2 if p.gano else 0)
        if (p.field_maybe_none('eleccion_r3') or 'pieza') == 'pieza':
            p.pago_r3 = cu(pieza * p.s3)
        else:
            gana, _ = supera(p.s3, p.rival_r3)
            p.pago_r3 = cu(torneo * p.s3 if gana else 0)
        opciones = [
            ('Ronda 1', p.pago_r1),
            ('Elección inicial', p.pago_inicial),
            ('Torneo', p.pago_torneo),
            ('Ronda 3', p.pago_r3),
        ]
        p.decision_pagada, p.pago_decision = random.choice(opciones)
        p.moneda = random.choice(['cara', 'sello'])
        lot = p.field_maybe_none('loteria') or 1
        a, b = C.LOTERIAS[lot - 1]
        p.pago_loteria = cu(a if p.moneda == 'cara' else b)
        p.pago_creencia = cu(cfg['pago_creencia'] if p.field_maybe_none('creencia') == p.cuartil_real else 0)
        p.payoff = p.pago_decision + p.pago_loteria + p.pago_creencia


def total_pago(p):
    return p.session.config['participation_fee'] + float(p.payoff)


# ---------------------------------------------------------------------------
# Páginas base
# ---------------------------------------------------------------------------


class Pantalla(Page):
    """Pantalla de participante con el diseño del anexo."""
    use_blank_layout = True
    etapa_pantalla = 1

    @classmethod
    def is_displayed(cls, player):
        return not es_investigador(player)

    @classmethod
    def vars_for_template(cls, player):
        d = dict(
            cub='Cubículo ' + cubiculo(player),
            etapa_nombre=nombre_etapa(cls.etapa_pantalla),
            dur=duracion_texto(player.session),
        )
        d.update(textos(player.session))
        d.update(cls.extra(player))
        return d

    @staticmethod
    def extra(player):
        return {}


def live_espera(player, data, k):
    if player.en_espera < k:
        player.en_espera = k
    session = player.session
    if not control_activo(session) and etapa(session) == k:
        todos = participantes(player.subsession)
        if all(p.en_espera >= k for p in todos):
            abrir_etapa(session, player.subsession, k + 1)
    return {player.id_in_group: dict(liberar=etapa(session) > k)}


def hacer_espera(k):
    def live(player, data):
        return live_espera(player, data, k)

    class Espera(Pantalla):
        template_name = 'margen/Espera.html'
        live_method = staticmethod(live)
        etapa_pantalla = max(k, 1)

        @classmethod
        def is_displayed(cls, player):
            if es_investigador(player):
                return False
            if k == 0 and not control_activo(player.session):
                return False
            return True

        @staticmethod
        def extra(player):
            if k == 0:
                return dict(
                    inicio=True,
                    cub='Cubículo ' + cubiculo(player) if player.participant.label else 'Cubículo por asignar',
                    etapa_nombre='',
                )
            return dict(inicio=False)

    Espera.__name__ = f'Espera{k}'
    Espera.__qualname__ = f'Espera{k}'
    return Espera


class Tarea(Pantalla):
    template_name = 'margen/Tarea.html'
    etapa_pantalla = 3

    @classmethod
    def get_timeout_seconds(cls, player):
        inicio = player.session.vars.get(f'inicio_{cls.etapa_pantalla}', time.time())
        return max(1, inicio + player.session.config['duracion_ronda'] - time.time())


# ---------------------------------------------------------------------------
# Pantallas del participante (anexo D.2)
# ---------------------------------------------------------------------------


class Bienvenida(Pantalla):
    etapa_pantalla = 1
    form_model = 'player'
    form_fields = ['sexo']


class InstruccionesGenerales(Pantalla):
    etapa_pantalla = 1


class InstruccionesR1(Pantalla):
    etapa_pantalla = 2
    form_model = 'player'
    form_fields = ['comp_r1']
    live_method = staticmethod(registrar_error)

    @staticmethod
    def before_next_page(player, timeout_happened):
        limpiar_ayuda(player)


class TareaR1(Tarea):
    etapa_pantalla = 3
    live_method = staticmethod(live_r1)

    @staticmethod
    def extra(player):
        return dict(titulo='Ronda 1', regla='Pago por pieza: $0,50 por suma correcta.')


class EleccionInicial(Pantalla):
    etapa_pantalla = 4
    form_model = 'player'
    form_fields = ['eleccion_inicial', 'comp_inicial']
    live_method = staticmethod(registrar_error)

    @staticmethod
    def before_next_page(player, timeout_happened):
        limpiar_ayuda(player)


class Loteria(Pantalla):
    etapa_pantalla = 4
    form_model = 'player'
    form_fields = ['loteria']

    @staticmethod
    def extra(player):
        return dict(filas=[dict(n=k + 1, cara=money(a), sello=money(b)) for k, (a, b) in enumerate(C.LOTERIAS)])


class InstruccionesTorneo(Pantalla):
    etapa_pantalla = 5
    form_model = 'player'
    form_fields = ['comp_torneo']
    live_method = staticmethod(registrar_error)

    @staticmethod
    def before_next_page(player, timeout_happened):
        limpiar_ayuda(player)


class TareaTorneo(Tarea):
    etapa_pantalla = 6
    live_method = staticmethod(live_torneo)

    @staticmethod
    def extra(player):
        return dict(titulo='Torneo', regla='Torneo: $1 por suma correcta si supera a la otra persona.')


class Resultado(Pantalla):
    etapa_pantalla = 7

    @staticmethod
    def extra(player):
        if player.field_maybe_none('rival_torneo') is None:
            return dict(lineas=['Usted resolvió %s sumas correctamente.' % player.s2])
        return dict(lineas=lineas_resultado(player))


class EleccionR3(Pantalla):
    etapa_pantalla = 8
    form_model = 'player'
    form_fields = ['eleccion_r3']


class Creencia(Pantalla):
    etapa_pantalla = 8
    form_model = 'player'
    form_fields = ['creencia']


class TareaR3(Tarea):
    etapa_pantalla = 9
    live_method = staticmethod(live_r3)

    @staticmethod
    def extra(player):
        if player.field_maybe_none('eleccion_r3') == 'torneo':
            regla = 'Torneo: $1 por suma correcta si supera a la otra persona.'
        else:
            regla = 'Pago por pieza: $0,50 por suma correcta.'
        return dict(titulo='Ronda 3', regla=regla)


class Cuestionario(Pantalla):
    etapa_pantalla = 10
    form_model = 'player'
    form_fields = ['edad', 'carrera', 'semestre', 'atrib_habilidad', 'margen_recordado', 'margen_recordado_num']


class Pago(Pantalla):
    etapa_pantalla = 11

    @staticmethod
    def extra(player):
        if player.field_maybe_none('decision_pagada') is None:
            return dict(listo=False)
        return dict(
            listo=True,
            asistencia=money(player.session.config['participation_fee']),
            decision=player.decision_pagada,
            pago_decision=money(player.pago_decision),
            loteria=player.field_maybe_none('loteria') or 1,
            moneda=player.moneda,
            pago_loteria=money(player.pago_loteria),
            pago_creencia=money(player.pago_creencia),
            total=money(total_pago(player)),
        )


# ---------------------------------------------------------------------------
# Panel del investigador (anexo D.1)
# ---------------------------------------------------------------------------


def estado_panel(player):
    session = player.session
    sub = player.subsession
    e = etapa(session)
    ps = participantes(sub)
    ayuda = session.vars.get('ayuda', {})
    hechos = terminaron(sub, e) if e >= 1 else []
    ids_hechos = {p.id_in_subsession for p in hechos}

    celdas = []
    for p in ps:
        pide = p.err_actual >= 2 and not ayuda.get(str(p.id_in_subsession))
        if e == 0:
            estado, texto = ('ok', 'Conectado') if p.en_espera >= 0 else ('', 'Sin conectar')
        elif e == C.ETAPA_PAGO:
            estado, texto = 'fin', money(total_pago(p)) if p.field_maybe_none('decision_pagada') else '—'
        elif pide:
            estado, texto = 'help', 'Pide ayuda'
        elif p.id_in_subsession in ids_hechos:
            estado, texto = 'ok', 'Espera'
        elif e in C.ETAPAS_TAREA:
            estado, texto = '', f"{getattr(p, C.ETAPAS_TAREA[e])} sumas"
        else:
            estado, texto = '', 'Trabajando'
        celdas.append(dict(id=p.id_in_subsession, cub=cubiculo(p), estado=estado, texto=texto))

    reloj = None
    if e in C.ETAPAS_TAREA:
        inicio = session.vars.get(f'inicio_{e}')
        if inicio:
            reloj = max(0, int(round(inicio + session.config['duracion_ronda'] - time.time())))

    def val(p, f):
        v = p.field_maybe_none(f)
        return '' if v is None else v

    tipo_txt = {'gana': 'Gana', 'empate': 'Empate', 'estrecha': 'Pierde por poco', 'amplia': 'Pierde por mucho'}
    datos = []
    for p in ps:
        t = p.field_maybe_none('tratamiento')
        datos.append(dict(
            cub=cubiculo(p), sexo=val(p, 'sexo'),
            s1=p.s1 if e > 3 else '', ch1=val(p, 'eleccion_inicial'), lot=val(p, 'loteria'),
            s2=p.s2 if e > 6 else '', rival=val(p, 'rival_torneo'), margen=val(p, 'margen'),
            tipo=tipo_txt.get(p.field_maybe_none('tipo'), ''), tipo_cod=val(p, 'tipo'),
            cond='' if t is None else ('T1' if t else 'T0'),
            ch3=val(p, 'eleccion_r3'), bel=val(p, 'creencia'), s3=p.s3 if e > 9 else '',
        ))

    asig = None
    if e >= C.ETAPA_RESULTADOS:
        filas = []
        for sx in ['Mujer', 'Hombre', 'Prefiero no responder', 'Sin dato']:
            for g, lab in [('estrecha', 'Pierde por poco'), ('amplia', 'Pierde por mucho'), ('gana_o_empata', 'Gana o empata')]:
                m = [p for p in ps if p.field_maybe_none('bloque') == f'{sx} | {g}']
                if m:
                    filas.append(dict(sexo=sx, bloque=lab, t0=sum(1 for p in m if not p.tratamiento), t1=sum(1 for p in m if p.tratamiento)))
        t1 = sum(1 for p in ps if p.field_maybe_none('tratamiento') == 1)
        asig = dict(
            t0=len(ps) - t1, t1=t1,
            estrecha=sum(1 for p in ps if p.field_maybe_none('tipo') == 'estrecha'),
            amplia=sum(1 for p in ps if p.field_maybe_none('tipo') == 'amplia'),
            filas=filas, piloto=session.config['piloto'],
        )

    pagos = None
    if e == C.ETAPA_PAGO:
        filas = []
        for p in ps:
            if p.field_maybe_none('decision_pagada') is None:
                continue
            filas.append(dict(
                cub=cubiculo(p), dn=p.decision_pagada, dv=float(p.pago_decision),
                asis=session.config['participation_fee'], lot=val(p, 'loteria') or 1, coin=p.moneda,
                lv=float(p.pago_loteria), bv=float(p.pago_creencia), tot=total_pago(p),
            ))
        pagos = filas

    # Datos del piloto (anexo D.1, parte 4)
    R = filas_piloto(session)
    v = session.config['ventana']
    puntajes = sorted({a for a, _ in R})
    barras = [[s, sum(1 for a, _ in R if abs(a - s) <= v)] for s in puntajes]
    L = N = 0
    for a in R:
        for b in R:
            if a is not b and abs(a[0] - b[0]) <= v and b[1] > a[1]:
                L += 1
                if b[1] - a[1] <= session.config['corte_estrecha']:
                    N += 1
    piloto = dict(
        n=len(R), pct=round(100 * N / L) if L else 0, ventana=v,
        pocos=sum(1 for b in barras if b[1] < 5), barras=barras,
        fuente='subido' if session.vars.get('piloto_subido') else 'archivo',
        nombre=session.vars.get('piloto_nombre', ''),
        modo_piloto=session.config['piloto'],
    )

    return dict(
        etapa=e, etapas=C.ETAPAS, n=len(ps), hechos=len(hechos),
        ayuda=sum(1 for c in celdas if c['estado'] == 'help'),
        tarea=e in C.ETAPAS_TAREA, reloj=reloj, celdas=celdas,
        datos=datos, asig=asig, pagos=pagos, piloto=piloto,
        config=dict(
            duracion=duracion_texto(session), ventana=v, n=len(ps),
            modo='Piloto: rivales de la misma sesión' if session.config['piloto'] else 'Rivales del piloto',
        ),
    )


def live_panel(player, data):
    session = player.session
    sub = player.subsession
    tipo = data.get('tipo')
    e = etapa(session)
    if tipo == 'iniciar' and e == 0:
        abrir_etapa(session, sub, 1)
    elif tipo in ('avanzar', 'forzar') and 1 <= e < C.ETAPA_PAGO:
        if data.get('desde') == e:
            listos = len(terminaron(sub, e)) == len(participantes(sub))
            if tipo == 'forzar' or listos:
                abrir_etapa(session, sub, e + 1)
    elif tipo == 'atender':
        ayuda = dict(session.vars.get('ayuda', {}))
        ayuda[str(data.get('id'))] = True
        session.vars['ayuda'] = ayuda
    elif tipo == 'piloto':
        filas = []
        texto = data.get('texto', '')
        lineas = [l for l in texto.replace('\r', '').split('\n') if l.strip()]
        error = ''
        if lineas:
            sep = ';' if ';' in lineas[0] else ','
            cab = [x.strip().strip('"').lower() for x in lineas[0].split(sep)]
            if 'r1' in cab and 'torneo' in cab:
                a, b = cab.index('r1'), cab.index('torneo')
                for l in lineas[1:]:
                    c = l.split(sep)
                    try:
                        filas.append([int(c[a]), int(c[b])])
                    except (ValueError, IndexError):
                        pass
                if len(filas) < 4:
                    error = 'No se encontraron suficientes filas válidas. Revise que r1 y torneo sean números enteros.'
            else:
                error = 'El archivo debe tener una fila de encabezado con las columnas r1 y torneo.'
        else:
            error = 'No se pudo leer el archivo.'
        if error:
            return {player.id_in_group: dict(error=error, estado=estado_panel(player))}
        if etapa(session) >= C.ETAPA_RESULTADOS:
            return {player.id_in_group: dict(error='Los rivales ya se sortearon en esta sesión; el archivo se usará en la próxima.', estado=estado_panel(player))}
        session.vars['piloto_subido'] = filas
        session.vars['piloto_nombre'] = data.get('nombre', '')
    elif tipo == 'usar_archivo':
        session.vars.pop('piloto_subido', None)
        session.vars.pop('piloto_nombre', None)
    return {player.id_in_group: dict(estado=estado_panel(player))}


class Panel(Page):
    use_blank_layout = True
    live_method = staticmethod(live_panel)

    @staticmethod
    def is_displayed(player):
        return es_investigador(player)


# ---------------------------------------------------------------------------
# Secuencia
# ---------------------------------------------------------------------------

E = [hacer_espera(k) for k in range(11)]

page_sequence = [
    Panel,
    E[0],
    Bienvenida, InstruccionesGenerales, E[1],
    InstruccionesR1, E[2],
    TareaR1, E[3],
    EleccionInicial, Loteria, E[4],
    InstruccionesTorneo, E[5],
    TareaTorneo, E[6],
    Resultado, E[7],
    EleccionR3, Creencia, E[8],
    TareaR3, E[9],
    Cuestionario, E[10],
    Pago,
]


# ---------------------------------------------------------------------------
# Reporte de oTree y exportación
# ---------------------------------------------------------------------------


def vars_for_admin_report(subsession):
    ps = participantes(subsession)
    return dict(
        etapa=nombre_etapa(etapa(subsession.session)) or 'Sin iniciar',
        n=len(ps),
        t1=sum(1 for p in ps if p.field_maybe_none('tratamiento') == 1),
        total=money(sum(total_pago(p) for p in ps if p.field_maybe_none('decision_pagada'))),
    )


def custom_export(players):
    campos = [
        'sexo', 's1', 'eleccion_inicial', 'loteria', 's2', 'rival_torneo', 'margen',
        'gano', 'empate', 'tipo', 'bloque', 'tratamiento', 'ventana_usada', 'n_candidatos',
        'eleccion_r3', 'creencia', 'cuartil_real', 'edad', 'carrera', 'semestre',
        'atrib_habilidad', 'margen_recordado', 'margen_recordado_num', 'errores_comprension',
        'decision_pagada', 'pago_decision', 'pago_loteria', 'pago_creencia',
    ]
    yield ['sesion', 'participante', 'cubiculo', 'piloto'] + campos + ['volver_a_competir', 'pago_total']
    for p in players:
        if p.es_investigador:
            continue
        fila = [p.session.code, p.participant.code, cubiculo(p), int(p.session.config['piloto'])]
        fila += [p.field_maybe_none(c) for c in campos]
        r3 = p.field_maybe_none('eleccion_r3')
        fila.append('' if r3 is None else int(r3 == 'torneo'))
        fila.append(round(total_pago(p), 2) if p.field_maybe_none('decision_pagada') else '')
        yield fila
