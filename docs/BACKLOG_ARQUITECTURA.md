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
