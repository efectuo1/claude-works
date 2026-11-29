# Cambios hub_isla_v43 (Blender)

Base: `assets/blender/hub_isla_v42.py`. El archivo v42 no se ha tocado.

## Cambios
- Se quita la torre-hito de v39 en Enies Lobby, Triller Park y Sabaody. Ya se había quitado en Skypiea y Marine Ford. `v39_landmark` queda sin usar.
- Marcadores vacíos (Empty) del diseño v4, sección 6, en las seis islas del primer mundo: `Marcador_<Isla>_<TIPO>` con TIPO = JEFE, FLECHA, RETO, PUZZLE, SECRETO, RAZA.
- Las posiciones son provisionales (coordenadas locales, +X hacia fuera de la isla, puente por -X). Hay que revisarlas en captura antes de darlas por buenas.
- Los marcadores no tienen geometría: no cambian la vista.

## Pendiente de probar en Blender
- Que el script corre sin errores y deja 36 Empties (6 islas × 6 tipos).
- Que la torre de v39 ya no aparece en las tres islas.
- Las alturas de los marcadores: se crean a z = 0.3 y pueden quedar bajo el relieve.

## Pendiente de diseño (diseño v4)
- Reto y secreto de Arenal Carmesí (primera isla).
- Raza y prueba de cada isla.
- Frutas de los jefes de Astilleros Brava, Arrecife Lunar y Bastión Tormenta.
