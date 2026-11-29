---
tags: [estado, ui]
actualizado: 2026-11-29
---
# Pendiente UI

## Implementado (pendiente de validación en Studio)
- Iconos vectoriales propios para mejoras, índice, mochila, frutas, modos, inicio y ajustes; ahora Oleadas y Jefes también tienen emblemas vectoriales distintos; monedas y gemas tienen respaldo vectorial.
- Distribución adaptable del progreso, monedas, estadísticas y poción activa entre escritorio y pantallas estrechas.
- MODOS distingue Oleadas y Jefes con tarjetas específicas, botones de entrada y lista de jefes desde el servidor.
- MEJORAS muestra los multiplicadores del rango actual, requisitos del siguiente rango y estado del potenciador de XP, con accesos a RANGO y TIENDA.
- FRUTAS Y HABILIDADES muestra las cuatro habilidades existentes, su tecla 1–4, daño, alcance, recarga y desbloqueo por nivel. No simula el equipamiento de frutas, que sigue pendiente.
- ÍNDICE funciona como lanzador de las ventanas existentes.
- AJUSTES tiene controles de sesión para reducir animaciones y activar/desactivar el desenfoque; respeta el movimiento reducido del dispositivo.
- El modo de movimiento reducido alcanza los efectos del kit y del HUD: barras, avisos, scroll y animaciones decorativas.
- Los avisos y descripciones largas se ajustan a cajas con límite de tamaño.
- Las cinco pestañas de tienda caben dentro de la ventana.
- Inventario más compacto, con descripciones ajustadas y estados vacíos sin duplicados.
- El escalado del kit vuelve a enlazarse cuando cambia la cámara activa.

## Mejora adicional de Modalidades
- Modalidades rediseñadas con emblemas vectoriales propios para Oleadas y Jefes; el selector se cierra al solicitar la entrada y actualiza la lista de jefes únicamente mientras está abierto.
- La consulta a BossList se agrupa para evitar llamadas simultáneas; los requisitos de nivel y el estado bloqueado se presentan desde la respuesta del servidor.

## Pendiente
- Ejecutar en Roblox Studio las pruebas visuales, funcionales y táctiles en móvil vertical/horizontal, tableta y escritorio.
- Revisar safe areas y tamaños táctiles de todas las ventanas; algunos paneles siguen usando escalado uniforme y necesitan pruebas en móviles pequeños.
- Completar equipamiento y uso de frutas cuando exista el sistema de juego correspondiente.
- Añadir audio o calidad gráfica a AJUSTES solo cuando existan sistemas reales que controlar.
- Cargar los IDs de imagen de Creator Hub en UiAssets si se reciben recursos gráficos adecuados; los iconos vectoriales ya funcionan sin ellos.

## Restricción de entrega
Los cambios están en la rama ui/folk-icon-system-v5, basada en la main que contiene V42. No se han ejecutado dentro de Roblox Studio y no deben considerarse visualmente validados.
