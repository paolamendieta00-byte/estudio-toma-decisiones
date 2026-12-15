from os import environ

# Configuraciones de sesión.
# Con control_investigador=True, el participante 1 (o el que entra a la sala con la
# etiqueta «investigador») ve el panel del investigador y los demás son participantes.
# Por eso cada sesión necesita un participante más que el número de asistentes.
# - margen_principal: estudio principal. Los rivales salen de margen/piloto.csv.
# - margen_piloto: sesiones piloto. Los rivales salen de los demás participantes
#   de la misma sesión; sus datos (r1 y torneo) forman después piloto.csv.
# - margen_demo: demostración con rondas de 40 segundos y el piloto simulado.

SESSION_CONFIGS = [
    dict(
        name='margen_principal',
        display_name='Estudio principal (rondas de 3 minutos)',
        app_sequence=['margen'],
        num_demo_participants=27,
        piloto=False,
        duracion_ronda=180,
    ),
    dict(
        name='margen_piloto',
        display_name='Sesión piloto (rivales de la misma sesión)',
        app_sequence=['margen'],
        num_demo_participants=27,
        piloto=True,
        duracion_ronda=180,
    ),
    dict(
        name='margen_demo',
        display_name='Demostración (rondas de 40 segundos)',
        app_sequence=['margen'],
        num_demo_participants=5,
        piloto=False,
        duracion_ronda=40,
    ),
]

SESSION_CONFIG_DEFAULTS = dict(
    real_world_currency_per_point=1.00,
    participation_fee=3.00,          # tarifa de presentación
    control_investigador=True,       # el investigador da la orden de pasar a cada etapa
    ventana=2,                       # diferencia admitida en la ronda 1 para sortear al rival
    min_rivales=5,                   # si hay menos, la ventana se amplía solo para ese puntaje
    corte_estrecha=2,                # derrota estrecha: margen de 1 a corte_estrecha sumas
    pago_pieza=0.50,
    pago_torneo=1.00,
    pago_creencia=1.00,
    doc="",
)

PARTICIPANT_FIELDS = []
SESSION_FIELDS = []

LANGUAGE_CODE = 'es'
REAL_WORLD_CURRENCY_CODE = 'USD'
USE_POINTS = False

ROOMS = [
    dict(
        name='laboratorio',
        display_name='Laboratorio de computación',
        participant_label_file='_rooms/laboratorio.txt',
    ),
]

ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')

DEMO_PAGE_INTRO_HTML = """
<p>Prototipo del experimento <b>El margen de la derrota y la decisión de volver a competir</b>
(Mendieta, Morocho y Silva). Elija una configuración para probar la sesión.</p>
<p>El primer enlace (P1) es el <b>panel del investigador</b>, desde donde se da la orden de pasar a cada etapa.
Los demás enlaces son los participantes. En la demostración, use «Split-screen view» para ver todo a la vez.</p>
"""

SECRET_KEY = '7310582946613'
