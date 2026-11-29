---
tags: [sistemas, ui, componentes]
actualizado: 2026-11-26
---
# Componentes FolkStudUI

Kit propio en `ReplicatedStorage/FolkStudUI.luau`:
- `H.new`, `H.rect`, `H.text`, `H.button`, `H.shadow`, `H.ink`, `H.studs`, `H.sticker`.
- `M.live(gui, handlers)` despacha botones por atributos `Action` y `Offer`.
- `M.COLOR` tiene los tonos (oro, verde, lima, rojo, rosa, ámbar, morado, azul).
- Cada ventana necesita los atributos `NeedW` y `NeedH` para que el kit calcule su escala.

Animaciones: `TweenService` con Back para entradas, Quad para barras y Quint para efectos de combate.


## Iconos vectoriales nativos (sin pack externo)
El kit ahora puede dibujar iconos dentro de Roblox GUI usando `M.helpers.glyph`:
- `upgrade`: mejoras; `index`: índice; `backpack`: mochila.
- `fruit`: frutas; `modes`: modos; `home`: inicio; `settings`: ajustes.
- `coin` y `gem`: respaldo de las monedas cuando no se ha cargado una imagen.
Los iconos usan contorno oscuro, color del botón y una cuadrícula vectorial escalable. Si se configura un ID real en `UiAssets.luau`, la imagen tiene prioridad sobre el dibujo vectorial.

La implementación está en una rama de trabajo y **todavía requiere abrir Roblox Studio para validar tamaños, capas y lectura en móvil**.
