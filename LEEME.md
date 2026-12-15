# El margen de la derrota: experimento en oTree

Mendieta, Morocho y Silva. Universidad de Cuenca.

Este proyecto programa la sesión descrita en la propuesta. Las pantallas y sus textos son los del anexo D.

## 1. Contenido

| Archivo | Qué es |
|---|---|
| `settings.py` | Configuraciones de sesión, pagos, idioma y sala del laboratorio |
| `margen/__init__.py` | Lógica: control del investigador, emparejamiento, asignación por bloques, pagos y exportación |
| `margen/Panel.html` | Panel del investigador (anexo D.1) |
| `margen/*.html` | Pantallas de los participantes (anexo D.2) |
| `_static/global/margen.css` | Diseño de las pantallas |
| `margen/piloto.csv` | Puntajes del piloto (columnas `r1` y `torneo`). **Por ahora son simulados** |
| `_rooms/laboratorio.txt` | Etiquetas de la sala: `investigador` y `cubiculo01` a `cubiculo26` |

## 2. El investigador controla el avance

Cada sesión tiene un **panel del investigador**. En la demostración es el enlace **P1**; en el laboratorio, la computadora que entra a la sala con la etiqueta `investigador`. Por eso cada sesión necesita **un participante más** que el número de asistentes.

1. Al conectarse, los participantes ven «La sesión aún no comienza». El panel muestra **Preparar la sesión** con los cubículos conectados. El investigador pulsa **Iniciar sesión**.
2. En cada etapa, quien termina ve «Por favor, espere». El panel muestra cuántos terminaron y en qué está cada cubículo (Trabajando, Espera, Pide ayuda).
3. Cuando todos terminaron, se activa **Avanzar a: siguiente etapa**. Al pulsarlo, todos pasan a la vez a la siguiente pantalla. En las rondas de sumas el cronómetro empieza para todos en el mismo momento.
4. **Avanzar a los rezagados** (pide un segundo clic para confirmar) libera la etapa aunque falte alguien. Quien estaba atrasado sigue a su ritmo y pasa la espera sin detenerse.
5. Si alguien falla dos veces una pregunta de comprensión, su cubículo se pone en rojo («Pide ayuda»). Tras acercarse a explicarle la regla, haga clic en el cubículo para marcarlo como atendido.
6. Al pasar a **Resultados del torneo** el programa sortea los rivales, calcula el margen y asigna T0 o T1 por bloques. Al pasar a **Pago** calcula los pagos.
7. Las pestañas **Datos**, **Asignación**, **Resumen de pagos** y **Datos del piloto** muestran los registros de la sesión. En **Datos del piloto** se puede subir el CSV real del piloto antes del torneo.

Para que avance solo, sin panel, cambie `control_investigador` a `False` al crear la sesión. En ese caso cada etapa empieza cuando el último participante termina la anterior.

## 3. Configuraciones de sesión

| Nombre | Para qué sirve |
|---|---|
| `margen_principal` | Estudio principal. Rondas de 3 minutos. El rival se sortea del piloto |
| `margen_piloto` | Sesiones piloto. Rivales de la misma sala, textos de la variante piloto y todos ven T0 |
| `margen_demo` | Demostración: rondas de 40 segundos, investigador (P1) y 4 participantes |

Parámetros (en `settings.py` o al crear la sesión): `ventana = 2`, `min_rivales = 5`, `corte_estrecha = 2`, `participation_fee = 3`, `pago_pieza = 0.50`, `pago_torneo = 1.00`, `pago_creencia = 1.00`, `control_investigador = True`.

## 4. Probarlo en su computadora

```
pip install otree
cd margen_derrota
otree devserver
```

Abra `http://localhost:8000`, elija **Demostración (rondas de 40 segundos)** y luego **Split-screen view**. El primer recuadro es el panel del investigador y los otros cuatro son los participantes.

## 5. Publicarlo en internet

### Render (gratis)

1. Suba **el contenido** de la carpeta `margen_derrota` a un repositorio público de GitHub (**Add file → Upload files**).
2. En Render cree un **Web Service** con ese repositorio: Build Command `pip install -r requirements.txt`, Start Command `otree prodserver1of2`, plan **Free**, y las variables `PYTHON_VERSION=3.12.8`, `OTREE_PRODUCTION=1`, `OTREE_AUTH_LEVEL=DEMO` y `OTREE_ADMIN_PASSWORD`.
3. Cada vez que cambie archivos en GitHub, Render se actualiza solo en unos minutos.

El plan gratuito se duerme tras 15 minutos sin uso y borra los datos al dormirse. Sirve para revisar y presentar el prototipo, no para sesiones reales.

### oTree Hub y Heroku (de pago)

Para sesiones reales por internet. Cree una cuenta en oTree Hub (https://www.otreehub.com), conecte Heroku y suba `margen_derrota.otreezip`.

### Servidor en el laboratorio (gratis)

En la computadora del investigador:

```
pip install otree
cd margen_derrota
set OTREE_PRODUCTION=1
set OTREE_ADMIN_PASSWORD=unaclave
otree prodserver 8000
```

Con `ipconfig` obtenga la dirección IPv4, por ejemplo `192.168.1.20`.

## 6. Uso en el laboratorio

1. En `http://localhost:8000` vaya a **Rooms → Laboratorio de computación** y cree una sesión `margen_principal` con el número de asistentes **más uno**.
2. Computadora del investigador: `http://192.168.1.20:8000/room/laboratorio?participant_label=investigador`.
3. Cada cubículo: `http://192.168.1.20:8000/room/laboratorio?participant_label=cubiculo07` (con su número). Puede guardarse como favorito en cada máquina.
4. Conduzca la sesión desde el panel del investigador, siguiendo el guion del anexo C.
5. Al terminar, en **Data** descargue `margen (custom export)`: una fila por participante con la variable `volver_a_competir`. El investigador no aparece en esa base.

## 7. Del piloto al estudio principal

1. Corra las sesiones piloto con `margen_piloto`.
2. Arme `piloto.csv` con dos columnas: `r1` (variable `s1`) y `torneo` (variable `s2`).
3. Reemplace `margen/piloto.csv` o súbalo desde la pestaña **Datos del piloto** del panel, y revise cuántos puntajes tienen menos de 5 rivales.

## 8. Variables principales de la exportación

| Variable | Significado |
|---|---|
| `cubiculo`, `sexo` | Cubículo y sexo |
| `s1`, `s2`, `s3` | Sumas correctas en la ronda 1, el torneo y la ronda 3 |
| `eleccion_inicial` | `pieza` o `comparar` |
| `loteria` | Lotería elegida, de 1 (más segura) a 6 (más riesgosa) |
| `rival_torneo`, `margen` | Puntaje del rival y margen (rival menos propio) |
| `tipo` | `gana`, `empate`, `estrecha` o `amplia` |
| `bloque`, `tratamiento` | Bloque de aleatorización y condición (0 = T0, 1 = T1) |
| `volver_a_competir` | 1 si eligió torneo en la ronda 3 (variable dependiente) |
| `creencia`, `cuartil_real` | Cuartil que cree y cuartil real |
| `atrib_habilidad` | Atribución del resultado a la habilidad, de 1 a 5 |
| `margen_recordado`, `margen_recordado_num` | Verificación de la manipulación |
| `errores_comprension` | Respuestas incorrectas en las preguntas de comprensión |
| `pago_total` | Total en efectivo, incluida la asistencia |
