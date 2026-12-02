---
tags: [entrega, ui, tienda, pases]
fecha: 2026-12-02
---

# Parte 22: tienda con secciones, pases y guía de inicio

## Qué cambia
- Se integra en `main` la rama `ui/folk-icon-system-v5` (selector visual de modalidades).
- La tienda usa la ventana con secciones del kit (`M.shop`), ampliada con cartera, pociones, cambio y tarjetas de pase en cuadrícula. Las tarjetas de texto largo se ajustan a su caja.
- Nuevos dibujos vectoriales: trébol, corona y poción.
- Pases (provisionales): Oro x2, Gemas x2, Suerte VIP, Suerte Dragón y Pack del Capitán, que incluye los cuatro con 45 % de ahorro. El efecto sigue siendo oro, gemas y suerte, que el servidor ya aplica.
- INICIO deja de ser un aviso y pasa a ser una guía de cuatro pasos.
- Script de Blender para los iconos de la tienda (`ui_iconos_tienda_v1.py`).

## Validación
- Todos los archivos tocados compilan con `luau-compile`. No se ha ejecutado Roblox Studio ni Blender: lo visual y los iconos están sin probar.
- Pendiente: crear los gamepasses en Creator Hub y poner sus IDs en `Shop.luau`.
