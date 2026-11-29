---
tags: [entrega, ui, accesibilidad, inventario, tienda]
fecha: 2026-11-29
---

# Parte 19: ajustes de accesibilidad y ventanas

## Cambios realizados
- AJUSTES ya no es un aviso: tiene controles para reducir animaciones y activar/desactivar desenfoque durante la sesión.
- El kit respeta `GuiService.ReducedMotionEnabled`, elimina los rebotes y giros decorativos cuando se activa el movimiento reducido y cierra las ventanas sin tween.\n- El mismo ajuste también cubre barras de progreso, actualizaciones de misiones, selección de objetos, scroll de pestañas y efectos hover de tarjetas.
- Si el movimiento reducido se activa durante una pulsación, el botón vuelve a escala normal.\n- El HUD aplica el mismo modo a la animación de la poción activa, avisos de monedas/gemas y barra de XP; los avisos permanecen estáticos y desaparecen tras el tiempo de lectura.
- `M.live` vuelve a vincular el escalado al cambiar la cámara activa y no accede a `CurrentCamera.ViewportSize` cuando la cámara todavía es `nil`.
- El cuerpo de los avisos se muestra en `Label.box`, con ajuste de línea y límite de tamaño, en vez de texto automático de ancho ilimitado.
- Las cinco pestañas de la tienda se reducen y centran dentro de los 640 px de su ventana.
- El inventario pasa a 900 px de ancho, con panel de objetos y panel de detalle recolocados.
- Las descripciones y nombres largos del inventario se ajustan a sus cajas; el mensaje de categoría vacía anterior se destruye antes de crear otro.

## Límites deliberados
- Los ajustes de accesibilidad solo duran durante la sesión actual.
- No se añaden controles de sonido ni calidad gráfica ficticios: el repositorio no contiene aún sistemas de audio/opciones que puedan conectarse.
- MEJORAS y FRUTAS siguen siendo pantallas informativas hasta que existan sus sistemas de juego.

## Validación
- Comprobación estática de los puntos de inserción, nombres de controles, referencias a handlers, tamaños de pestañas y llamadas a `Label.box`.
- No ejecutado en Roblox Studio. La validación de visuales, escalas, interacciones táctiles y comportamiento real sigue pendiente.
