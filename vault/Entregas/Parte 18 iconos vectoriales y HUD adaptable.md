---
tags: [entrega, ui, iconos, responsive]
fecha: 2026-11-29
---

# Parte 18: iconos vectoriales y HUD adaptable

## Alcance
No se recibió el ZIP de FOLK Icon Pack. Para no bloquear el HUD, se añadieron recursos vectoriales dibujados con componentes nativos de Roblox GUI.

## Cambios
- `FolkStudUI.luau` incorpora `vectorGlyph`, con dibujos para mejoras, índice, mochila, frutas, modos, inicio, ajustes, moneda y gema.
- `FolkHud.client.luau` usa esos iconos como respaldo cuando no hay un ID de imagen. Si se configura `UiAssets.luau`, la imagen tiene prioridad.
- La tarjeta de monedas también muestra moneda/gema vectoriales si faltan imágenes.
- Progreso, monedas, estadísticas y poción activa se reubican en función del ancho y alto del viewport.
- En pantallas estrechas, las tarjetas se apilan en el centro para dejar libres los dos raíles táctiles.
- El HUD vuelve a calcular su distribución al cambiar la cámara activa o el tamaño del viewport.
- Se añadió la clave `mochila` al registro `UiAssets`.

## Validación
- Revisión estática de nombres de iconos, llamadas al renderer, exportación de helper y uso desde el HUD: correcta.
- La rama se basa en la `main` que ya incluye V37; los cambios permanecen aislados y `main` no se ha modificado.
- No se ejecutó Roblox Studio ni se hizo una captura real; las pruebas visuales, de capas, de toque y de safe areas siguen pendientes.

## Límites
- No se ha añadido una imagen falsa ni se ha afirmado que el pack FOLK esté presente.
- No se han cambiado economía, inventario, remotos ni lógica de juego.

## Ajuste adicional de pantallas bajas
La capa de estadísticas baja su escala hasta ajustarse a la altura real del viewport, incluso en horizontal. Las tarjetas centrales calculan su tamaño a partir del espacio libre entre los raíles y pueden crecer cuando hay anchura suficiente.
