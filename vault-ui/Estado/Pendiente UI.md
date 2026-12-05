---
tags: [estado, ui]
actualizado: 2026-12-05
---
# Pendiente UI

## Implementado (pendiente de validación en Studio)
- Iconos vectoriales propios para mejoras, índice, mochila, frutas, modos, inicio y ajustes; monedas y gemas tienen respaldo vectorial.
- Distribución adaptable del progreso, monedas, estadísticas y poción activa entre escritorio y pantallas estrechas.
- MEJORAS muestra los multiplicadores del rango actual, requisitos del siguiente rango y estado del potenciador de XP, con accesos a RANGO y TIENDA.
- FRUTAS Y HABILIDADES muestra las cuatro habilidades existentes, su tecla 1–4, daño, alcance, recarga y desbloqueo por nivel. No simula el equipamiento de frutas, que sigue pendiente.
- ÍNDICE funciona como lanzador de las ventanas existentes.
- AJUSTES tiene controles de sesión para reducir animaciones y activar/desactivar el desenfoque; respeta el movimiento reducido del dispositivo.
- El modo de movimiento reducido alcanza los efectos del kit y del HUD: barras, avisos, scroll y animaciones decorativas.
- Los avisos y descripciones largas se ajustan a cajas con límite de tamaño.
- Las cinco pestañas de tienda caben dentro de la ventana.
- Inventario más compacto, con descripciones ajustadas y estados vacíos sin duplicados.
- El escalado del kit vuelve a enlazarse cuando cambia la cámara activa.

## Parte 22 (en main, sin validar en Studio)
- Tienda nueva sobre `M.shop` del kit: cartera, Pack del Capitán, pases en cuadrícula, pociones y cambio. Quita los textos "Próximamente" de Códigos y Frutas.
- Catálogo de pases en `Shop.luau`: Oro x2, Gemas x2, Suerte VIP, Suerte Dragón y el paquete que los incluye (`includes`). Precios provisionales y sin `gamePassId` hasta crearlos en Creator Hub.
- `GamePassService`: un paquete cuenta como tener los pases que incluye, sin duplicar efectos. Pruebas nuevas en `GamePassService.spec`.
- INICIO pasa de aviso de texto a guía de cuatro pasos.
- Script de Blender `assets/blender/ui_iconos_tienda_v1.py` para los iconos de pases, pociones y cofre; claves nuevas en `UiAssets`.

## Estado tras la Parte 22
- PREMIOS, MEJORAS, ÍNDICE, INICIO, TIENDA, FRUTAS, AJUSTES y MODOS ya tienen ventana propia (no son placeholders).
- Pendiente de validar en Studio: tarjeta de progreso y barra de estadísticas frente a la barra de Roblox; tamaño de las etiquetas de mobs a 40 studs.
- Pendiente del usuario: IDs de los gamepasses en Shop.luau y los PNG de los iconos.

## Pasada 3 (rama ui/pasada-1, commits 6b20983 y 34b651e)
- Ventana RANGOS (`FolkRangos`): 10 rangos con estado, requisitos con descuento y bonos. MEJORAS (`FolkMejoras`) es ahora una tienda de 6 mejoras permanentes con oro o gemas.
- Tarjeta de poción del HUD usa `PotionKind/PotionMult/PotionEnd/PotionQueue`; regalo diario muestra "REGALO x2" con el pase Regalo Doble.
- Empaquetado: `tools/build_bundle.py` genera `dist/FolkStud_UI_completa.luau` (un LocalScript) y `tools/make_rbxlx.py` genera `dist/FolkStud_UI_Baseplate.rbxlx` (Baseplate + LocalScript). Sin RemoteFunction falsas: el HUD arranca sin datos del servidor.
- Verificado en Studio (salida de Play con el repo completo): las suites nuevas salen en OK y aparece `[Tests] todas las suites pasaron`. Con el .rbxlx de Baseplate solo se ha visto `[FolkHud] iniciando`; **falta confirmar `[FolkHud] lista` y que la UI se ve**.
- Pendiente: IDs de los pases nuevos (`gamePassId = 0`), iconos/fondos nuevos (UiAssets vacío), precios provisionales, XP x2 pase + poción se multiplican.

## Pendiente
- Ejecutar en Roblox Studio las pruebas visuales, funcionales y táctiles en móvil vertical/horizontal, tableta y escritorio.
- Revisar safe areas y tamaños táctiles de todas las ventanas; algunos paneles siguen usando escalado uniforme y necesitan pruebas en móviles pequeños.
- Completar equipamiento y uso de frutas cuando exista el sistema de juego correspondiente.
- Añadir audio o calidad gráfica a AJUSTES solo cuando existan sistemas reales que controlar.
- Cargar los IDs de imagen de Creator Hub en UiAssets si se reciben recursos gráficos adecuados; los iconos vectoriales ya funcionan sin ellos.

## Restricción de entrega
Los cambios están en la rama ui/folk-icon-system-v3. No se han ejecutado dentro de Roblox Studio y no deben considerarse visualmente validados.
