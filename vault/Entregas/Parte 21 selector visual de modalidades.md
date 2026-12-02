---
tags: [entrega, ui, modalidades, accesibilidad]
fecha: 2026-11-29
---

# Parte 21: selector visual de modalidades

## Rediseño de las tarjetas
- El encabezado del panel MODALIDADES se ha colocado dentro del lienzo; el anterior se situaba en el borde superior y podía quedar recortado.
- Oleadas y Jefes ahora tienen emblemas vectoriales distintos, dibujados por el propio kit FolkStudUI. No dependen de IDs de imágenes externas.
- Cada tarjeta presenta su finalidad y un botón explícito: IR A OLEADAS o IR A JEFES.
- La paleta de cada modalidad se mantiene coherente en tarjeta, emblema y botón.

## Integración con el servidor
- Los botones utilizan el RemoteEvent GoToMode existente y cierran la ventana después de solicitar la entrada; los errores del servidor siguen llegando por WaveFx.
- BossList se consulta al abrir MODALIDADES y cuando cambia el nivel mientras la ventana permanece abierta.
- Las consultas se agrupan si hay una petición en curso, evitando llamadas simultáneas al RemoteFunction.
- La lista se ordena por nivel requerido y presenta el nombre, el estado bloqueado/desbloqueado y el nivel mínimo procedentes de la respuesta del servidor.
- La pantalla distingue una lista vacía de un error al consultar el remoto; no inventa jefes ni requisitos.

## Validación
- Comprobación estática de las referencias de los dos glifos, sus llamadas desde FolkHud, el destino de las etiquetas del panel Jefes, el cierre al solicitar la entrada y el refresco condicionado a la ventana abierta.
- La respuesta de BossList se contrastó con el contrato del servidor en Bootstrap.server.luau.
- No se ejecutó Roblox Studio en esta sesión. El resultado visual, las interacciones reales y las pruebas táctiles siguen pendientes de validación en Studio.
- La rama se creó a partir del main actual (incluida la V42 de Blender) y solo añade cambios de UI/documentación; no modifica ni sustituye scripts de Blender.
