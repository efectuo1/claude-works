# Cambios hub_isla_v44 (Blender)

Base: `assets/blender/hub_isla_v43.py`. v42 y v43 no se han tocado.

## Idea
Cada isla se construye igual que en v43 y despues recibe una capa nueva. Antes de añadir nada, el script
escanea lo que ya hay en el suelo (edificios, plazas, agua, marcadores) en una cuadricula de 6 studs, asi que
lo nuevo solo cae en huecos libres. Todo lo añadido se llama `V44_*`.

## Que añade
- **Relieve alto** de 40 a 60 studs (colinas suaves o terrazas segun la isla). Cada colina se parte en cuatro
  objetos por altura y pendiente: base, media, cima y roca (cuatro tonos, no un color plano).
- **Acantilados**: espolones de roca pegados a la costa (30 a 46 por isla).
- **Olas**: tres anillos de espuma rotos alrededor de cada isla, a nivel del mar (z = -47).
- **Tono por objeto**: tres niveles de brillo (-6 %, 0, +6 %) repartidos al azar para que no se vea de plastico.
- **Identidad**:
  - Arabasta: dunas, mesas de roca, oasis nuevo con palmeras, ruinas con piramide y obeliscos, remolino de arena, caravana de camellos, cactus.
  - Skypiea: lomas de nube con arboles, arcoiris sobre el lago, islotes flotantes, nubes altas, cascadas por el borde.
  - Enies Lobby: terrazas con pinos y arboles calidos, cascadas de la justicia, dos faros, tres baterias de canones, estandartes.
  - Triller Park: cerros oscuros, arboles muertos, lapidas, niebla, fuegos fatuos, calabazas, cristales morados.
  - Sabaody: montículos de arrecife, manglares con raices, burbujas dentro y fuera de la isla, coral en la costa.
  - Marine Ford: terrazas con pinos y estandartes, tres atalayas, cuatro baterias, estatuas de justicia, estandartes.
- Los marcadores de jugabilidad de v43 usan ahora la constante `V44_SLOTS` y su zona queda reservada.

## Validado y no validado
- Validado sin Blender (`assets/blender/tools/simular_v44.py`): el codigo corre sin errores en las seis islas, ningun vertice de relieve cae fuera de la costa, las cimas llegan a 42-60 studs y no hay espolones fuera de la costa.
- **No probado en Blender.** El simulador usa obstaculos falsos. Falta ver capturas reales.
- Si una isla real tiene pocos huecos libres, saldran menos colinas de las esperadas (el script prueba un tamaño de reserva mas pequeño).

## Que mirar al ejecutar
- La consola imprime por isla: objetos escaneados, triangulos añadidos y cuantas piezas de cada tipo.
- Si Blender va lento: bajar `DENSITY` (arriba del script). Reduce arboles, rocas y adornos nuevos.
- La variacion de tono triplica los materiales. Si molesta al exportar, quitar la linea `_v44_jitter[0] = random.Random(...)` en `v44_wrap`.
- La espuma esta dentro de cada isla (z = -47). Si el agua de Roblox esta a otra altura, borrar los objetos `V44_Espuma*`.
- Las cascadas siguen la pared de la isla con medidas fijas del perfil de costa. Mirar que no queden dentro de la roca.
