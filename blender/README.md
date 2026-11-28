# Modelos 3D (Blender)

`hub_isla_v2.py` genera la isla central del hub: isla con terrazas y acantilado, plaza con fuente,
cuatro círculos de arena con arco de entrada, casas de modalidad (oeste), tienda con puestos (este),
ruleta (norte), tableros (sur), farolas, cristales, gemas flotantes y bosque.

## Cómo usarlo

1. Abre Blender (5.x) -> pestaña **Scripting** -> **Open** -> `hub_isla_v2.py` -> **Run Script**.
2. Si ya tenías un texto con otro nombre abierto, ciérralo (la X del texto) para no ejecutar uno viejo.
   La escena se borra y se rehace. La vista queda en Material Preview y arriba a la derecha la escena se llama "Hub v2".
3. Los FBX salen en `~/claude-works-blender-out/` (cámbialo con `OUT_DIR` al principio del script):
   `hub_completo.fbx` y uno por zona (`isla`, `plaza`, `modalidades`, `tienda`, `ruleta`, `tableros`, `naturaleza`).

## Ajustes en el script

- `DENSITY`: 1.0 por defecto. Baja a 0.5 si Studio va lento (menos árboles, setos, rocas y flores).
- `ISLAND_R`, `PLAZA_R`, `PATCH_DIST`, `PATCH_R`: tamaños de la isla, la plaza y los círculos de arena.
- `SEED`: misma decoración en cada ejecución. Cámbialo para otra distribución.
- Solo la colección `Hub` se exporta. `Vista` (mar, sol, cámara) es solo para mirar.

## Medidas y orientación

- 1 unidad de Blender = 1 stud. Z es la altura en Blender; el FBX sale con Y de altura.
- Norte (+Y en Blender) es -Z en Roblox: ruleta al norte, tableros al sur, modalidades al oeste, tienda al este,
  igual que `MapLayout.luau`.
- Cada zona es un grupo vacío (Empty) con sus piezas colgando.

## Pendiente de comprobar en Studio

- Orientación de ejes tras importar el FBX.
- Si los colores llegan: Studio puede ignorar los colores de material de un FBX. Si salen grises, el siguiente
  paso es hornear una textura de paleta.
- Rendimiento: cada pieza es una malla suelta. Si va lento, bajar `DENSITY` o fusionar piezas por zona.
- Las cuatro islas pequeñas de las esquinas no están modeladas todavía.
