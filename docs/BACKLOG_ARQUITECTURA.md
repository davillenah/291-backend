# Backlog del motor de arquitectura (`epc_arch`)

Lo que queda por hacer después de la línea de trabajo "paridad entre formatos" (PRD `epc-arch Cross-Format Parity`, 3 nov 2026). Estado: `[ ]` pendiente, `[~]` hecho en parte (se dice qué falta), `[x]` hecho.
Cómo medir: `engine/arch/scripts/parity_check.py` (cantidades y métricas por posición contra los planos de prueba de `scripts/planta_prueba.py`) y `scripts/profile_engine.py` (tiempos).

## Reconocimiento
- [ ] Puertas finas del baño en PNG (p1 y p6): 4 de 6. Se ven completas en la imagen; una (0,6 m) no pasa los criterios de `swings.doors_at_wall_ends`. Falta instrumentar arco, espacio libre y hoja para ese caso.
- [ ] IoU de muros en PNG de p1, p3 y p6: 0,50 a 0,70 (meta 0,90). Muros de 12 cm pierden en la lectura de imagen.
- [ ] Escala de los PNG sin unidades: sale de las puertas (0,8 m típicas), con error de 2 a 4 % (p4: 10 %). Con una referencia en la imagen (escala gráfica, cota, o que el usuario la diga) se resuelve; el ajuste a anchos estándar empeoró y se descartó.
- [ ] Área de ambientes: 3 a 5 % de error contra una meta de 3 %. Pide cuadrícula más fina o calcular el polígono exacto.
- [ ] p2: cocina y estar son un solo espacio abierto para el motor (el tabique no cierra); la verdad los separa.
- [ ] Filtro de etiquetas antes de buscar puertas (R3.4): círculos, hexágonos, rombos y directrices a 45°.
- [ ] Huecos anchos (R3.7): portón de 3 m y corrediza de 1,2 m están en la verdad y se detectan en los planos de prueba; falta descartar huecos falsos por etiquetas en láminas reales.
- [ ] Espesores por familia (R3.3): vectorial ya da error de 0 cm; en imágenes depende de la escala.
- [ ] Verdad con coordenadas para láminas reales (A-201): hoy solo hay conteos; hace falta etiquetar a mano para medir F1 y `wall_iou` ahí.
- [ ] Planta alta de A-201: espesor 40 cm contra 30 cm de la baja y 45 muros; sospechoso.

## Salida (dibujo)
- [ ] Escala automática que llene mejor la lámina (hoy 1:100 por defecto; una casa de 14 m queda chica en A1). Cambia el comportamiento por defecto del PRD: decidir antes.
- [ ] Nombre del ambiente que no cabe en una sala angosta: escribirlo más pequeño en vez de omitirlo.
- [ ] Etiqueta redonda P-02 del estudio de A-201 no se mueve.
- [ ] Cajas rectangulares de etiquetas de la fuente (PB-01 · 16,00 m²) pueden caer sobre un borde: son anotaciones del original.
- [ ] Muro marcado en gris oscuro y trazos extra en ventanas de la parte central de A-201.
- [ ] DXF sin logos del rótulo (el DXF no guarda imágenes aquí).
- [ ] PDF con Helvetica estándar (no lleva fuente embebida) y PNG con Arial del sistema: no se redistribuye `arial.ttf`.
- [ ] Renderizador de SVG (PNG vs SVG no se compara: la app no tiene ninguno).
- [ ] Empaquetado: agregar `epc_style.json` al `package-data` de `pyproject.toml` (hoy funciona con `PYTHONPATH=src`).

## Calidad y rendimiento
- [ ] Rendimiento: un PNG de 2340×1740 tarda 15 s (meta 10 s por plano en A3): 26 lecturas de muros, huecos y ambientes, búsqueda de puertas (3,6 s) y relleno de ambientes (2 s). Posible mejora: evitar la segunda pasada completa de escala.
- [ ] Caché de máscaras repetidas (R4.8): no hecha porque el cuello de botella resultó ser el cálculo.
- [ ] CI propio de `epc_arch` (R4.9): hoy lo cubre el gate completo.
- [ ] Regresión visual PNG contra SVG (falta renderizador) y contra imágenes guardadas.

## Integración
- [ ] El backend debe componer la lámina IRAM (`epc_titleblock.service.render` con los datos del proyecto) y dársela al motor (`sheets.iram_template` o `--sheet-svg`): hoy el comando v2 la genera él mismo por línea de comando.
- [ ] Cambios del PRD que modifican código existente y esperan aprobación: unificar los dibujantes antiguos (`svgout.py`, `planta_prueba`) con el modelo común `drawing.py` (fase de unificación, "primero sube todo al dev").
- [ ] Editor del Layout: verificar visualmente el cambio de capas ocultables tras las anotaciones y la separación de láminas.

## Hallazgos del proyecto 13 (hospital de tres niveles, `engine/arch/scripts/proyecto_13.py`)
Plano de autoría propia (L de 36 × 24 m, 50 locales en 3 niveles, muros de 30/15/12 cm, puertas de 0,80 a 1,40 m, ejes, cotas y rótulos); el script dibuja DXF y PNG, los pasa por el motor y compara con lo dibujado.
Resultado con el motor actual (reconocido/dibujado): DXF puertas 43/48, ventanas 39/35, ambientes 57/50; PNG puertas 48/48, ventanas 16/35.
- [ ] El DXF ignora `CIRCLE` ("not read: 12 circle"): las burbujas de los ejes se pierden y la lámina sale sin ejes dibujados, solo con las letras. Leerlos como arcos de 360° y mandarlos a anotaciones.
- [ ] Los códigos de rótulo con dígito en la sigla (`N1-01`, `P1-02`) no se reconocen: quedan pegados al nombre ("HABITACIÓN 101 N1-01") y no se lee la superficie escrita (`written_m2` vacío). `TAG_CODE` y `TAG` de `room_names.py` aceptan solo letras antes del guion.
- [ ] Puertas de 1,40 m (de camilla): 4 de 4 en el nivel de quirófanos y la de acceso de la planta baja no se reconocen; salen como hueco o como ventana "de un trazo". Revisar los rangos de ancho de `swings` (`width_spread`) y el cálculo del ancho usual.
- [ ] Una puerta que abre hacia un pasillo lo parte: aparecen dos ambientes sin nombre de 4 a 10 m² por nivel y el pasillo principal pierde el 25 % de su área medida. Descontar las hojas y arcos de giro al cerrar ambientes.
- [ ] Ventanas en PNG (tres trazos de 1 px en muros de 12 a 30 cm a 60 px/m): 16 de 35. Es la misma debilidad de las ventanas finas de los PNG ya anotada arriba.
- [ ] Área medida de los locales: 5 a 9 % de error medio (máximo 26 % en pasillos) contra la verdad calculada con shapely; la meta es 3 %.
- [ ] Una ventana falsa de "2 paneles dentro del muro" en la planta de internación, junto a una puerta de 0,90 m.
- [ ] PNG de 2940 × 2220: 16 a 21 s por plano (ya anotado en rendimiento).

## Láminas y estilo de la organización
- [ ] Falta verificar con un proyecto real que la lámina propia (márgenes, rótulo) sale bien en los unifilares y multifilares: la configuración ya viaja en `titleblock.sheet_config`.
- [ ] La franja de coordenadas se escribe en mm (es demasiado angosta para arrastrarla); los márgenes sí se arrastran en la vista de toda la lámina.
- [ ] `epc_plan` (DXF de las disciplinas) y los generadores de unifilares dibujan con sus propias plumas: no leen todavía las de la organización.

## Más adelante (decidido el 5 nov 2026)
Lo que el dueño del proyecto anotó para después; nada de esto se hace ahora.
- [ ] **Fotos con OpenCV** (Apache-2.0, `opencv-python-headless`): corregir la perspectiva marcando 4 puntos, detectar líneas en cualquier ángulo (hoy una imagen solo lee muros horizontales, verticales y a 45°), normalizar sombras e iluminación. La escala de una foto sin escala escrita sale de una calibración manual (dos puntos y la distancia real). OCR opcional con Tesseract (Apache-2.0) para cotas y escala escrita. Los clientes entregan fotos, PDF o DWG, casi nunca IFC.
- **DWG: no se necesita** (decisión del dueño). Si algún día hiciera falta, no existe un lector abierto de licencia permisiva: se convertiría a DXF con un programa externo que instala el usuario (ODA File Converter, o LibreDWG, que es GPL), nunca empaquetado ni enlazado.
- Evitar: PyMuPDF (AGPL), potrace (GPL) y cualquier librería GPL enlazada al motor.

### Modelo único 2D/3D con exportación a IFC (propuesta: [ADR-0032](architecture/decisions/ADR-0032-single-2d-3d-model.md))
La idea: el motor lee la arquitectura que llega, se muestra en el navegador y se trabaja siempre en 2D (plantas, vistas, cortes y secciones); el 3D se puede ver en cualquier momento. Sobre ese modelo se incrustan canalizaciones, bandejas, cables y motores, y al exportar sale un IFC final.
- **La fuente es el modelo propio, en texto, versionado en git** (un JSON por nivel, claves ordenadas, identificadores estables). El IFC es una salida generada, no la fuente: un IFC regenerado cambia sus números internos y llenaría git de ruido. Los GlobalId del IFC se derivan de forma determinista de los identificadores estables del modelo, para que dos exportaciones iguales den el mismo archivo.
- **El 3D no necesita IFC para verse:** Three.js (MIT) o R3F (MIT) leen el mismo modelo y extruyen muros, losas y locales. web-ifc (MPL-2.0) solo haría falta para abrir IFC de terceros.
- **Alturas:** un plano 2D no trae cotas; el modelo pide la cota de cada nivel, la altura de muros y las alturas de aberturas (con valores por defecto editables), y lo eléctrico usa las alturas de montaje de los criterios de diseño.
- Fases: (1) modelo de arquitectura v1 en texto, con identificadores estables y aceptación de lo reconocido antes de guardarlo; (2) visor 3D en el navegador; (3) elementos eléctricos con su cota (bandejas, canalizaciones, cables, tableros, motores); (4) cortes, secciones y elevaciones obtenidos del modelo; (5) exportación IFC4 con IfcOpenShell (LGPL, en el servidor), con IfcCableCarrierSegment, IfcElectricDistributionBoard, IfcLightFixture, IfcMotor y sus conjuntos de propiedades.
- Decisiones del dueño: las alturas (cota de cada nivel, altura de muros y de aberturas) las establece él; las secciones y los cortes se dibujan a escala sobre la lámina de la organización (no se trabaja un modelo a tamaño real en pantalla); en git se ve el modelo en JSON y una vista previa SVG generada de cada nivel. No se agrega ninguna dependencia hasta que su fase la necesite.

