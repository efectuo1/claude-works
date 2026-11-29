# Documento de diseño del juego: v4

**Versión del documento:** v4
**Versión anterior:** diseno_juego_v3.md
**Script base:** hub_isla_v14.py (Blender 5.x, 1 unidad = 1 stud)
**Próxima versión del script:** hub_isla_v15.py

Leyenda de estado:
- **[DEFINIDO]**: decidido.
- **[PROPUESTO]**: propuesta, pendiente de aprobación.
- **[POR CONFIRMAR]**: decisión abierta o ambigua.
- **[PENDIENTE]**: aún no diseñado.

---

## 0. Protocolo de entrega [DEFINIDO]

En cada entrega: nuevo archivo versionado (nunca sobrescribir), trabajo realizado con referencia a secciones, trabajo faltante sin omitir nada, y próximo paso.

---

## 1. Concepto [DEFINIDO]

Juego de aventura y combate estilo One Piece para Roblox. La progresión combina **oleadas** (modalidad principal, de ritmo diario) con **islas** (hitos con jefe, secreto, raza y pieza de historia). Sesiones cortas, recompensas claras, meta siempre visible.

- Ninguna fruta ni habilidad debe romper el PvP ni el progreso.
- La diferencia frente a Blox Fruits está en las islas: cosas importantes que no se consiguen en las oleadas.

---

## 2. Calidad gráfica [DEFINIDO]

Ajustes del juego: Ultra low, Low, Medium, High. Estilo de referencia high poly, con versiones de menor detalle para niveles bajos.

---

## 3. Flujo de producción [DEFINIDO]

1. Diseño en Blender mediante script de Python.
2. Revisión de capturas.
3. Pase a Roblox Studio.

---

## 4. Estructura general

| Parte | Descripción | Estado |
|---|---|---|
| **Isla inicial (hub)** | Elemento verde del centro. Tutorial corto (movimiento, combate básico, barco). No se modifica por ahora. Es el TP base. | [DEFINIDO] |
| **Primer mundo** | Seis islas en círculo alrededor del hub, sin puentes. Cada isla es un mapa de oleadas y un hito. | [DEFINIDO] |
| **Segundo mundo** | Se abre con la llave del primer mundo (sección 7). Aquí están los hakis de armamento y de observación. Diseño completo pendiente. | [PENDIENTE] |
| **Mapas en espera** | Wano y Punk Hazard se guardan para futuros mundos. No se eliminan. | [DEFINIDO] |

---

## 5. Modalidad principal: oleadas [DEFINIDO en principio]

- Es la progresión diaria: se avanza haciendo oleadas y el jugador mejora al hacerlas.
- Para **cambiar de mapa** hay que ir a la isla correspondiente y completar su misión (sección 6).
- **Recompensas:** oro y gemas. Pueden soltar frutas.
- **[PENDIENTE]** Uso de las gemas.
- **[PENDIENTE]** Número de oleadas por mapa, dificultad y duración.

---

## 6. Islas: estructura de cada una [DEFINIDO en principio]

Cada isla del primer mundo sigue esta secuencia:

1. **Jefe.** Batalla contra el jefe de la isla, con una animación 3D de presentación.
2. **Flecha de guía.** Al vencer al jefe aparece una flecha que señala un lugar concreto de la isla.
3. **Animación.** Al llegar a ese lugar hay una animación.
4. **Reto.** Hay que superar un reto para llegar al final. El parkour de Arenal Carmesí es solo un ejemplo; cada isla tendrá un reto propio, que no tiene por qué ser parkour.
5. **Pieza de puzzle.** Al llegar al final del reto, el jugador obtiene una pieza de puzzle.
6. **Secreto.** Cada isla tiene además un secreto: tesoros o zonas escondidas.
7. **Raza del jefe.** Se puede obtener la raza del jefe vencido (sección 9.2).

**[POR CONFIRMAR]** Si la misión para cambiar de mapa y el reto son la misma cosa o dos cosas distintas.

---

## 7. Puzzle y llave [DEFINIDO]

- Hay **seis piezas de puzzle**, una por cada isla del primer mundo.
- Al completar el puzzle, el jugador canjea una **llave**.
- La llave lleva al **segundo mundo**.

---

## 8. Jefes [DEFINIDO]

### 8.1 Principio
- Cada isla tiene un jefe que usa la **fruta que representa a su personaje**.
- Habilidades parecidas a las del anime, pero claramente cambiadas.
- Dificultad según la habilidad del jugador:
  - Jugador flojo al nivel mínimo: casi imposible ganar por su manejo, no por los números.
  - Jugador con fruta buena o muy buena: debe poder ganar, con dificultad media.
- No es un one shot para jugadores de la zona.

### 8.2 Frutas por isla

| Isla | Fruta del jefe | Estado |
|---|---|---|
| Arenal Carmesí (Arabasta) | Arena | [DEFINIDO] |
| Altonube (Skypiea) | Trueno | [DEFINIDO] |
| Bosque Espectral (Thriller Park) | Sombra | [DEFINIDO] |
| Astilleros Brava (Water 7 / Enies Lobby) | Pendiente | [PENDIENTE] |
| Arrecife Lunar (Sabaody) | Pendiente | [PENDIENTE] |
| Bastión Tormenta (Marineford) | Pendiente | [PENDIENTE] |

### 8.3 Daño y one shot [DEFINIDO]
- Escala de stats: 1 punto de vida = 10 HP. 1 punto de daño cuerpo a cuerpo = 3 de daño por golpe. Stat máxima = 100 puntos.
- El one shot depende del **daño total del jugador**, que sale de sus **stats, buffs, accesorios y demás equipamiento**, comparado con la **vida del jefe**.
- Ejemplo: jefe con 100 puntos de vida = 1000 HP. Un jugador con 100 puntos de daño cuerpo a cuerpo hace 300 por golpe, así que necesita al menos 4 golpes. Con buffs o accesorios que suban ese daño, el one shot se vuelve posible.
- No hay regla especial de habilidad. Todo se resuelve con números.
- Esto aplica igual a jugadores del segundo mundo: pueden matar al jefe de Bastión Tormenta si su daño total lo permite. **[DEFINIDO]**

---

## 9. Stats, razas y progresión

### 9.1 Stats [DEFINIDO en principio]
- Cada nivel da **1 punto**, para repartir entre: **espada, fruta, vida, stamina y pistola**.
- Stat máxima: **100 puntos** (vida máxima de humano: 1000 HP).
- Si se gastan sin criterio, en nivel máximo solo se llega a **3 stats al tope**.
- **Nivel máximo del primer mundo: 300** [PROPUESTO]. Seis islas × 50 niveles, y justo lo necesario para llenar 3 stats de 100 puntos.

### 9.2 Razas [DEFINIDO en principio]
- Se incluyen **todas las razas de One Piece**.
- **Obtención:** en cada isla del primer mundo se puede obtener la **raza del jefe vencido**. Para ello hay que:
  1. Superar una **prueba**.
  2. Tener **oro y gemas suficientes** para comprarla.
- Cada raza puede dar un bono inicial en una stat. Ejemplo: gigante empieza con 15% de vida (15 puntos, 150 HP) y al final le sobran 15 puntos para repartir en otras stats.
- **[PENDIENTE]** Qué raza tiene cada jefe.
- **[PENDIENTE]** Lista completa de razas, buffs y costes de oro y gemas.
- **[PENDIENTE]** Naturaleza de la prueba de cada isla.

---

## 10. Niveles y misiones [DEFINIDO]

- **50 niveles por isla.**
- Tres misiones de entrada, con requisito de nivel: misión 1 en nivel 0, misión 2 en nivel 15, misión 3 en nivel 35.
- Entre misión 1 y 2: unas 6 misiones de mobs nivel 1.
- Entre misión 2 y 3: unas 9 misiones de mobs nivel 2, más fuertes.
- De misión 3 a la siguiente isla: unas 5 misiones, la última de jefe.
- **[PENDIENTE]** Tabla de XP por misión.
- **[PENDIENTE]** Cómo encaja el reto de la sección 6 con estas misiones.

### 10.1 Tipo de misión [PROPUESTO]
- Misiones parecidas a los viajes de Luffy: escoltas, rescates, cruces de territorios, engaños a guarniciones.
- Cada isla tiene su propio tipo de misión.
- **[PENDIENTE]** Lista concreta por isla.

---

## 11. Haki [DEFINIDO en parte]

- **Haki de armamento y haki de observación:** se obtienen en el **segundo mundo**. [DEFINIDO]
- **[PENDIENTE]** Ubicación exacta dentro del segundo mundo.
- **[PENDIENTE]** Ubicación del haki del rey.

---

## 12. Muerte y respawn [DEFINIDO]

| Situación | Resultado |
|---|---|
| Muere en una isla | Reaparece en esa misma isla. |
| Muere en el mar | Reaparece en la isla más cercana. |
| Menos de 10.000 de oro | No pierde dinero. |
| Desde 10.000 de oro | Pierde el 5% del dinero, con tope de 500.000. |
| Recompensa de pirata | Pierde parte. |

- **[PENDIENTE]** Cantidad exacta de recompensa de pirata perdida.

---

## 13. Teletransporte [DEFINIDO]

- NPC en cada isla donde se guarda un **punto de spawn**. Solo hay uno activo; guardar otro lo reemplaza.
- **Botón 1:** ir al punto guardado. Sin punto, cae en la isla inicial.
- **Botón 2:** ir a la isla inicial. Siempre disponible.
- Ambos gratis.

---

## 14. Transporte entre islas [DEFINIDO]

| Medio | Cuándo |
|---|---|
| Barco | Medio principal del primer mundo. |
| Nadar | Sin fruta. Muy lento. |
| Volar | Solo con frutas concretas. Recompensa rara. |
| Sin barco | Jugadores avanzados con stats suficientes. |

---

## 15. Nombres [DEFINIDO]

Nombres aprobados por el usuario:

| Original | Nombre |
|---|---|
| Arabasta | Arenal Carmesí |
| Skypiea | Altonube |
| Water 7 / Enies Lobby | Astilleros Brava |
| Thriller Bark | Bosque Espectral |
| Sabaody | Arrecife Lunar |
| Marineford | Bastión Tormenta |
| Impel Down | Abismo Carcelario |

- **Riesgo:** las frutas de los jefes son las mismas de los originales (arena, trueno, sombra). Sumado a los nombres cercanos, aumenta el riesgo de copia. Revisar antes de publicar.

---

## 16. Enganche y sesión [DEFINIDO en principio]

- Sesiones cortas con recompensa clara cada pocos minutos.
- Razones para volver: oleadas diarias, progreso de poder o fruta, cosméticos, razas.
- Co-op en oleadas grandes.

---

## 17. Escala de poder y frutas [PENDIENTE]

- Ninguna fruta debe romper el PvP. Balance antes de añadir cada una.
- Las frutas nuevas no deben ser mucho más fuertes que las del primer mundo.
- **[PENDIENTE]** Balance detallado.
- **[PENDIENTE]** Despertar de frutas: cómo se consigue (en la idea inicial, en Wano, con las espadas de Zoro o algo similar).

---

## 18. Cambios respecto a v3

- Sección 8.3: el one shot ya no depende de una regla de habilidad. Depende del daño total del jugador frente a la vida del jefe. Se aplica igual a jugadores del segundo mundo.
- Sección 11: los hakis de armamento y observación van en el segundo mundo.
- Sección 9.2: cada isla del primer mundo permite obtener la raza de su jefe, tras una prueba y pagando oro y gemas.
- Sección 4: el segundo mundo contiene los hakis.

---

## 19. Trabajo realizado (v4)

- Resueltas las dudas de one shot y de jugadores del segundo mundo (sección 8.3).
- Hakis de armamento y observación ubicados en el segundo mundo (secciones 4 y 11).
- Obtención de razas por isla con prueba y coste en oro y gemas (sección 9.2).
- Modelo mixto de oleadas e islas, puzzle y llave (secciones 5, 6 y 7).

---

## 20. Trabajo faltante

**Oleadas**
- Uso de las gemas.
- Número de oleadas, dificultad y duración por mapa.

**Islas**
- Reto propio de cada isla.
- Secretos concretos de cada isla.
- Tipo de misión concreto por isla.
- Frutas de los jefes de Astilleros Brava, Arrecife Lunar y Bastión Tormenta.
- Raza de cada jefe.
- Naturaleza de la prueba para obtener cada raza.
- Animación 3D de cada jefe.
- Aclarar si la misión para cambiar de mapa y el reto son lo mismo.

**Razas y stats**
- Lista completa de razas, buffs y costes de oro y gemas.
- Tabla de XP por misión.
- Cantidad exacta de recompensa de pirata perdida al morir.

**Segundo mundo**
- Diseño completo.
- Ubicación exacta de los hakis.

**Haki del rey**
- Ubicación.

**Combate**
- Balance detallado de frutas y escala de poder.
- Despertar de frutas.

**Script**
- Geometría del hub con las seis islas del primer mundo, según el Blender adjunto (hub_isla_v15.py).

---

## 21. Próximo paso

1. Definir el reto y el secreto de Arenal Carmesí, la primera isla.
2. Definir la raza y la prueba de la primera isla.
3. Generar `hub_isla_v15.py` con la distribución del Blender.
