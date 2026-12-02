# Cambios de UI, pasada 2

Sin probar en Roblox Studio: el entorno no tiene Luau ni Studio, así que no se ha compilado ni visto en pantalla.

## Recompensas diarias (`Ui/RewardsWindow.luau`)
- Banner de racha: "RACHA: N DÍAS · SEMANA x/7".
- Cada día tiene un icono propio según el premio: moneda (oro), gema (gemas), poción (pociones) y corona (llaves).
- Los días ya cogidos en el ciclo se atenúan y ponen "LISTO". El de hoy lleva borde blanco y "HOY".
- Puntos de progreso de la semana encima del botón de reclamar.
- La lógica del servidor no cambia: solo se dibuja distinto el estado que ya enviaba.

## Tienda (`Shared/Definitions/Shop.luau`)
- Dos pases nuevos, con efectos que el servidor ya aplica (`goldMult`, `luck`):
  - Oro x3: 799 R$ (provisional).
  - Suerte Leyenda: +40 % de suerte, 1299 R$ (provisional).
- `gamePassId = 0`: se muestran pero no se venden hasta crearlos en el Creator Hub y pegar sus IDs.
- Usan los iconos vectoriales del kit (moneda y corona). No hay imágenes propias nuevas.
- El Pack del Capitán sigue con los 4 pases originales, así que su ahorro no cambia.

## Decisiones que necesito del dueño del juego
- Oro x3 junto a Oro x2 se multiplican (x6). Si no se quiere, hay que decidir si se excluyen entre sí.
- La suerte total se limita a 0.9 (`Perks.LUCK_CAP`). Con los pases de suerte juntos suman 0.75.
- ¿Entran los pases nuevos en el Pack del Capitán? Si sí, hay que recalcular `oldPrice` (la prueba lo exige).

## No hecho
- Iconos e imágenes de fondo nuevos: hace falta Blender y subirlos al Creator Hub. `UiAssets.luau` sigue vacío.
- Fondos nuevos para las tarjetas de la tienda.
- Resto de ventanas (ver `CAMBIOS_UI_PASADA1.md`).
