---
tags: [sistemas, ui, hud]
actualizado: 2026-11-29
---
# Pantallas del HUD

Dos barras de botones, con cinco accesos cada una:
- Izquierda: TIENDA, RANGO, MEJORAS, ÍNDICE y MOCHILA.
- Derecha: FRUTAS, MODOS, PREMIOS, INICIO y AJUSTES.

## Ventanas principales
- TIENDA: ventana con secciones del kit y pestañas laterales PACK, PASES, POCIONES y CAMBIO. Arriba, oro y gemas del jugador. PACK es el Pack del Capitán (todos los pases con descuento), PASES son tarjetas de Robux (ACTIVO si ya se tiene), POCIONES se pagan con gemas y CAMBIO convierte oro↔gemas (x1, x10, MÁX).
- RANGO: ventana del kit con los datos del sistema de progresión.
- MEJORAS: panel que muestra rango actual, suerte y multiplicadores, coste/requisitos del siguiente rango y potenciador de XP activo. Incluye accesos a RANGO y TIENDA.
- ÍNDICE: lanzador visual para abrir las demás ventanas registradas.
- MOCHILA: inventario con cuadrícula, detalle y categorías.
- FRUTAS: compendio de las cuatro habilidades definidas en Abilities.luau. El orden de teclas 1–4 coincide con CombatClient. El equipamiento de frutas aún no está activo y se indica en pantalla.
- MODOS: tarjetas de oleadas y jefes con información recibida del servidor.
- PREMIOS: recompensas diarias y por tiempo, si están disponibles los remotos.
- INICIO: guía de cuatro pasos (combate, subir de nivel, oleadas y jefes, tienda) con botón A JUGAR.
- AJUSTES: preferencias locales de reducir animaciones y desenfoque de fondo. No incluye controles ficticios de audio o gráficos.

## Ventanas y lectura
- Los avisos compartidos usan cajas de texto que envuelven y reducen el tamaño para evitar desbordamientos.
- El inventario usa un marco más compacto, nombres/descripciones ajustados y un único mensaje de categoría vacía.
- El modo de movimiento reducido también evita rebotes, giros, scroll animado y otros efectos decorativos del kit y del HUD.

## Distribución adaptable
Progreso, monedas, estadísticas y poción activa comparten una capa lógica de 1080 unidades de alto:
- En escritorio, las tarjetas se desplazan hacia el interior de los raíles para dejar espacio a los botones.
- En pantallas estrechas, progreso y monedas se apilan en el centro superior; estadísticas y poción activa se apilan abajo.
- La escala y la distribución se recalculan al cambiar cámara, orientación o tamaño de pantalla. La capa de estadísticas cabe también en pantallas bajas en horizontal y el tamaño de las tarjetas se calcula con el corredor libre entre los raíles.

## Validación
Las modificaciones están en ui/folk-icon-system-v3. La revisión estática confirma las referencias y los destinos del índice, pero las pruebas visuales y táctiles reales siguen pendientes de Roblox Studio.
