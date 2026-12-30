# Backlog maestro de EPC-291

Única fuente de los pendientes (ADR-0012): lo que falta, en orden. Los archivos por área (`docs/BACKLOG_*.md`) guardan lo hecho y su contexto.
Actualizado: 2026-11-08.

## Cómo se usa
- Cada tarea tiene un ID estable (`E1-01`, `ILU-05`…) y un estado: `[ ]` pendiente, `[~]` hecho en parte (dice qué falta), `[x]` hecho (con fecha).
- Se trabaja **la primera tarea `[ ]` de «Siguiente»**, salvo que el dueño pida otra cosa. Una tarea por rama (`feat/<id>-<nombre>`), con el gate en verde y merge `--no-ff` a `dev`.
- Al terminar, en el mismo commit: marcar `[x] (AAAA-MM-DD)`, anotar lo que quedó como `[~]` o como un ID nuevo, mover la tarea hecha al historial de su área y correr la cola de «Siguiente».
- Lo que aparezca en el camino se agrega con un ID nuevo al final de su bloque. Un pendiente no se borra sin hacerlo o sin una decisión del dueño (se anota la decisión).
- **(Dueño)** marca lo que el programa no puede hacer (aprobar normas, conseguir archivos reales, decidir): se recuerda al dueño, no se ejecuta.

## Siguiente
1. `E1-10` Factores de demanda por tipo de carga según la norma y fase guardada en el circuito.
2. `E2-04` DXF del unifilar al emitir.
3. `E2-05` Constantes a verificar del motor AEA.
4. `E2-06` Plantillas de circuitos por familia.
5. `E2-07` Un plano por piso en bandejas, fuerza motriz y climatización.

## Disciplina eléctrica: hoja de ruta para terminarla

**Dónde estamos (2026-11-08).** Ya funciona el flujo completo: la lista de cargas del cliente, la declaración de los tableros, el análisis, los listados de tableros y de circuitos, y la memoria de cálculo y la síntesis por tablero. La memoria incluye cortocircuito, curvas, selectividad y diferenciales. Ya funcionan el unifilar y el multifilar editables, con historial y confirmación, y los planos de iluminación y de tomacorrientes con sus motores. También están el diseño automático de recorridos, circuitos y canalizaciones, y las hojas por plano, con un plano por piso.
**Lo que falta:**
- Varios documentos del catálogo se suben a mano (`tool: "files"`), aunque el motor ya sabe calcularlos.
- Quedaron cosas a medias en el cálculo y en el dibujo.
- Dos sistemas del catálogo no tienen motor: fuerza motriz y climatización.
- Faltan puesta a tierra, descargas atmosféricas, compensación de reactiva y respaldo (decisión del dueño del 2026-11-08).
- Faltan los entregables finales: informe, pliego, Word y listado de materiales.

### E1 · Documentos que el motor ya sabe hacer
Cada documento deja de ser `files` en `shared/schemas/document-catalog.json`. Se genera desde el modelo del proyecto, se lee en Markdown en Memorias o se ve como tabla, y se emite en PDF o XLSX desde Emitir.
- [x] **E1-01** (2026-11-08) Estudio de cortocircuito (`short_circuit_study`): documento del proyecto generado en Markdown a partir de las memorias de los tableros (resumen por tablero, hallazgos de poder de corte y de disparo magnético, detalle por circuito y supuestos). Se rehace solo cada vez que se genera una memoria; PDF al emitir. La Icc de barras es la declarada en cada tablero → `E1-07`.
- [x] **E1-02** (2026-11-08) Estudio de selectividad (`selectivity_study`): documento del proyecto generado en Markdown desde los pares de protecciones en serie de las memorias de los tableros (resumen por tablero, pares que no son totales con su nota, tabla de pares con relación térmica y corriente hasta la que son selectivos). Se rehace con cada memoria; PDF al emitir. Las curvas de los fabricantes siguen siendo bandas normativas.
- [x] **E1-03** (2026-11-08) Lista de cables (`cable_list` y los `*_cables` de iluminación, tomacorrientes, climatización y fuerza motriz): una fila por cable (tablero, desde, hasta, sistema, cable como lo escribe el unifilar, sección, conductor, aislación, método, largo que usa —el del plano o el del tablero—, In, Ib, caída y si cumple), generada de las memorias de los tableros; XLSX al emitir. Falta la canalización de cada cable (viene del plano) → `E2-02`.
- [x] **E1-04** (2026-11-08) Planilla de cargas (`load_schedule`): una fila por circuito de cada tablero (carga, fases, tensión, Ib, In y potencia aparente) y un TOTAL por tablero que suma los circuitos con cargas (no el alimentador de un grupo); generada de las memorias de los tableros, XLSX al emitir. Falta el reparto por fase (R/S/T) y los factores de demanda → `E1-08`.
- [x] **E1-05** (2026-11-08) Memoria de cables y canalizaciones (`raceway_memo`, documento nuevo del catálogo): cada vez que el diseño automático dimensiona una hoja se guarda su resultado y se rehace el documento del proyecto (por hoja: cable de cada circuito con el largo del plano y los plenos, y menor conduit o bandeja de cada tramo con su ocupación y los avisos); PDF al emitir.
- [x] **E1-07** (2026-11-08) Icc de barras seguida desde la alimentación: un tablero alimentado por un circuito de otro recibe la Icc de las barras de arriba reducida por el cable que los une (`short_circuit.ik_aguas_abajo`, cobre a 20 °C y X = 0,08 Ω/km, conservador para el aluminio) y el estudio de cortocircuito muestra la tabla declarada/calculada y avisa cuando la Icc declarada es menor que la que llega. El tablero de cabecera usa la declarada. Falta: red y transformador como origen (hoy la cabecera es un dato), Icc mínima por barra, decaimiento y valor de pico → `E1-09`.
- [x] **E1-08** (2026-11-08) Planilla de cargas con reparto por fase y simultaneidad: cada circuito monofásico se propone en la fase menos cargada (el mayor primero) y el trifásico se reparte en tercios; el TOTAL de cada tablero trae R/S/T y el desequilibrio contra el 30 % de la norma (`imbalance_phases`), y una fila DEMAND con el total por el factor de simultaneidad que el tablero declara (campo nuevo `demand_factor`, 1 por defecto, en el formulario del tablero). La fase propuesta no se guarda ni se dibuja en el unifilar; los factores por tipo de carga de la norma no se aplican → `E1-10`.
- [ ] **E1-10** Factores de demanda por tipo de carga (iluminación general, TUG, TUE, motores) con los coeficientes de `aea_demand` y la fase de cada circuito guardada y dibujada en el unifilar.
- [x] **E1-09** (2026-11-08) Cortocircuito desde la red y el transformador: el tablero de cabecera acepta la potencia de cortocircuito de la red (MVA), el transformador (kVA) y su uk (%) y de ahí sale su Icc (`short_circuit.ik_barras`); los tableros de abajo la siguen por sus cables. Para cada tablero el estudio da la máxima (c = 1,05, cobre a 20 °C), la mínima (c = 0,95, cobre a 70 °C) y el pico κ·√2·Ik″, junto a la declarada, y avisa si la declarada es menor. Los factores c, κ, la temperatura y X = 0,08 Ω/km siguen marcados [VERIFICAR]; la mínima de un tablero cuya cabecera solo declara su Icc no se calcula; no se suma el aporte de motores ni el aluminio.
- [x] **E1-06** (2026-11-08) Emitir ofrece generar lo que falte: la pantalla avisa qué documentos de la plataforma (estudios, listas de cables, planilla de cargas, listados) están sin hacer y el botón «Generar lo que falta» calcula los tableros que no tienen memoria o están atrasados y rehace esos documentos antes de armar el transmittal (`POST /issuing/generate`). La memoria de cables y canalizaciones solo se hace desde el diseño automático del plano.

### E2 · Cerrar lo que quedó a medias
- [x] **E2-01** (2026-11-09) El unifilar dibuja todas las acometidas del tablero (cada una con su cable de entrada, su Q-GRAL y su texto sobre la misma barra) y las que alimentan juntas (campo nuevo «Alimenta junto con las otras marcadas», cables en paralelo de la misma fuente) se reparten la corriente de la cabecera; las no marcadas (red y grupo) llevan cada una toda. Las acometidas se separan 105 mm: más de tres pueden salir del recuadro.
- [x] **E2-02** (2026-11-09) El agrupamiento se toma del plano: cada circuito tiene un campo «Agrupados» (circuitos tendidos juntos, baja la corriente admisible) y, vacío, usa los que el plano cuenta en su tramo más cargado de bandeja o conduit (el máximo entre las hojas); con valor, manda el valor. Sin plano, ninguno. Se cuenta cada circuito de la canalización por igual: no distingue separación entre cables.
- [x] **E2-03** (2026-11-09) Circuitos entre niveles: los niveles que el cable atraviesa sin hoja propia suman la altura del pleno (una por nivel); un nodo con `enlace` a otro nivel (conducto vertical) encadena las hojas y suma su `altura_m`; el dimensionado de canalizaciones da el mismo cable desde cualquier hoja del circuito (cada hoja muestra su tramo). El largo de cada nivel sin hoja usa la altura del pleno de entrada. Lo que no se hizo → `E2-12`.
- [ ] **E2-04** Los DXF del unifilar y del multifilar se generan al emitir. Hoy se generan junto con el SVG y quedan guardados.
- [ ] **E2-05** Constantes a verificar en la página de normas: las 73 marcas `[VERIFICAR]` del motor AEA. Por ejemplo, la reactancia de 0,08 Ω/km, las resistencias y la sección mínima del aluminio, las temperaturas del conductor, los k térmicos y los tiempos de `cable_thermal`. También los criterios de emergencia antipánico y el factor 0,9 del motor de iluminación, y poder **agregar** medidas a las listas comerciales (hoy solo se corrigen).
- [ ] **E2-06** Plantillas de circuitos por familia (iluminación, tomas, climatización, motores) con cable y protección típicos, en el catálogo de la organización (junto a los circuitos típicos).
- [ ] **E2-07** Un plano por piso (`per_floor`) también para el troncal de bandejas, los planos de bandejas de cada sistema, fuerza motriz y climatización.
- [x] **E2-08** (2026-11-09) Defectos de comportamiento de `docs/refactor/RESULTADOS.md`: F2 (el informe de alimentador aplica «XLPE sin método = B2»), F4 (el analizador de IA ya no fuerza una herramienta: `tool_choice` automático y reintento si no la llama), F6 (la iluminación cae con el 66 % de Ib en el informe, como en el cálculo) y F7 comprobado (los dibujos leen la sensibilidad del criterio; el 30 mA fijo solo queda en las planillas de ejemplo). Quedan F5 y F8 → `E2-13`.
- [x] **E2-09** (2026-11-09) Los factores de la protección de conductores (1,45·Iz, k2 convencional y k1 de no disparo) viven en la sección de constantes de `aea_tables.json` y `policy.py` los entrega con funciones: un valor corregido en la página de normas rige sin reiniciar y se aprueba por valor como las demás constantes.
- [ ] **E2-10** Flujo de gestión:
  - las pruebas de `management/workflow` no corren en el gate (necesitan `90_MANAGEMENT/DELIVERABLES.md`);
  - un proyecto que termina en conceptual o en básica no tiene emisión de cierre al cliente.
- [ ] **E2-12** El diseño automático propone el tramo vertical de un circuito que cambia de nivel (hoy solo se dibuja a mano en cada hoja, con el pleno o el conducto vertical) y el dimensionado suma las canalizaciones de todas las hojas en una sola memoria por circuito.
- [ ] **E2-13** F5: la aislación por defecto del motor (PVC) y la del catálogo de criterios (XLPE) deben ser una sola (decidir cuál y moverla a datos); F8: los vocabularios de emisión de `management/workflow` y del backend (`ifa`, `ifc`, `as-built`) son distintos y se unifican en una fuente.
- [ ] **E2-11** Las pestañas de nivel del lienzo (L0, +L1…): decidir si se quitan porque un plano es un piso y los niveles salen del requisito. **(Dueño decide)**

### E3 · Sistemas que faltan
Motores nuevos, o ampliaciones de `epc_aea90364`, con la skill `epc291-engine-builder`: la norma aporta los datos y el motor los algoritmos, cada documento entra al catálogo y cada estimación lleva su `reason` y su `confidence`.
- [x] **E3-01** (2026-11-09) Estudio de fuerza motriz generado (`power_study`, motor nuevo `aea_motor`): cada circuito con arrancador de motor (directo, estrella-triángulo, suave, variador) con su corriente de arranque y la caída de tensión de su cable durante el arranque contra el límite (constante nueva, 15 %), y los que no cumplen. Lo que falta → `E3-09`.
- [ ] **E3-09** Fuerza motriz, lo que quedó: protección propia del motor (relé térmico y magnético), caída de tensión en el arranque sumando los alimentadores aguas arriba, y el plano de fuerza motriz.
- [x] **E3-02** (2026-11-09) Análisis de climatización generado (`hvac_power_study`): circuitos de los equipos cargados como climatización, con potencia instalada por tablero, corriente, cable, caída y arranque de los que llevan arrancador. Lo que falta → `E3-10`.
- [ ] **E3-10** Climatización, lo que quedó: la carga térmica y los caudales de aire (`hvac_airflow.py` sigue sin usarse) y el plano de climatización.
- [x] **E3-03** (2026-11-09) Estudio de puesta a tierra generado (documento nuevo `earthing_study`): esquema, tensión a tierra, tiempos máximos de desconexión y de seccionales, Ra máximo que exige el diferencial en TT, la toma de tierra (la resistencia que se carga en el tablero contra el máximo, o jabalinas propuestas desde la resistividad del suelo) y el PE de cada circuito (`aea_earthing`). Campos nuevos en el tablero: resistencia de la toma y resistividad. Lo que falta → `E3-07`.
- [x] **E3-07** (2026-11-09) Puesta a tierra: el conductor de equipotencialidad principal se dimensiona con la regla de la norma (la mitad del PE más grande, entre 6 y 25 mm², constantes nuevas a confirmar). Falta la verificación de Zs con la impedancia real del lazo y los electrodos que no son jabalinas → `E3-11`.
- [ ] **E3-11** Puesta a tierra, lo que quedó: verificación de Zs de los circuitos TN con la impedancia real del lazo y electrodos distintos de la jabalina (conductor horizontal, placa, malla).
- [x] **E3-04** (2026-11-09) Estudio de compensación de energía reactiva generado (documento nuevo `reactive_study`, motor nuevo `aea_reactive`): P, Q y fp de las cargas de cabecera de cada tablero, reactiva que falta para llegar al fp objetivo (campo nuevo del tablero; vacío, 0,95 de las tablas), banco en escalones comerciales con su corriente y el cable y la protección de la corriente de diseño (1,43·Ic). Los escalones y el 1,43 son constantes típicas a confirmar en la página de normas; sin armónicos, resonancia ni contactor.
- [x] **E3-05** (2026-11-09) Estudio de grupo electrógeno y UPS generado (documento nuevo `backup_study`, motor nuevo `aea_backup`): cada circuito puede marcarse esencial («grupo» o «UPS», hereda el del grupo de arriba); el estudio da el grupo en kVA (marcha y arranque del motor más exigente según su arrancador), la UPS con su reserva, la batería para la autonomía del tablero (campo nuevo, 15 min) y el interruptor de transferencia. Valores típicos en las constantes de normas, a confirmar con el fabricante. Falta dibujar el interruptor de transferencia y la UPS en el unifilar → `E3-08`.
- [x] **E3-08** (2026-11-09) El unifilar dibuja el enclavamiento del interruptor de transferencia entre la red y la acometida del grupo electrógeno, y el by-pass manual de la UPS (se detectan por la fuente de la acometida: «grupo», «generador», «UPS»). Falta el símbolo propio del interruptor de transferencia y de la UPS → `E3-12`.
- [ ] **E3-12** Unifilar con símbolos propios de interruptor de transferencia (ATS) y de UPS, en lugar de texto y línea de enclavamiento.
- [x] **E3-06** (2026-11-09) Motor `aea_lightning` de protección contra descargas atmosféricas: superficie de captación, impactos anuales, frecuencia tolerable, eficiencia requerida, nivel de protección I a IV y sus parámetros (esfera, malla, bajadas). Los valores son típicos y sin revisar (constantes `descargas_atmosfericas`, a revisar por el dueño en `E5-04`). Falta el documento → `E3-13`.
- [x] **E3-13** (2026-11-09) Estudio de protección contra descargas atmosféricas generado (`lightning_study`): dimensiones de la estructura, densidad Ng y factores de riesgo se cargan en el tablero de cabecera (campos `lightning_*`, por la API); el estudio da impactos por año, eficiencia requerida, nivel I a IV, esfera, malla y bajadas. Sin revisar → `E5-04`.
- [ ] **E3-14** Descargas atmosféricas: pantalla para cargar los datos de la estructura (hoy solo por la API) y plano de captores y bajadas.

### E4 · Entregables finales
- [x] **E4-01** (2026-11-09) Informe técnico eléctrico generado (`electrical_report`): alcance, criterios del cálculo, una fila por tablero (circuitos, potencia, sección máxima, cumplimiento y estado) y observaciones (circuitos que no cumplen, tableros sin calcular o desactualizados), con la lista de documentos de respaldo. No incluye texto de criterios de diseño redactado por el agente ni conclusiones → `E4-06`.
- [ ] **E4-06** Informe técnico: capítulo de criterios de diseño y conclusiones redactados (Document Writer) a partir de los resultados.
- [ ] **E4-02** Pliego técnico eléctrico (`electrical_spec`) con el agente Document Writer. Antes hay que elegir una sola estructura de pliego (`PLG-01`).
- [ ] **E4-03** Memorias en Word y logos en el rótulo de las memorias (ver también `ILU-14` e `ILU-22`).
- [ ] **E4-04** Vista de impresión del plano con la lámina IRAM y su rótulo (hoy es una hoja simple con un rótulo básico; es lo mismo que `TRZ-07` y `TRZ-16`).
- [ ] **E4-05** Listado de materiales con el **catálogo de fabricantes y equipos** de la organización: fabricante, modelo, características y precio de referencia de interruptores, tableros, cables, bandejas, luminarias y motores. Los símbolos ya tienen los campos de fabricante y de unidad de disparo.

### E5 · Del dueño (el programa no puede hacerlas)
- [ ] **E5-01** Aprobar los niveles del Decreto 351/79 y los valores típicos de iluminación y de tomacorrientes en la página de normas (`ILU-01`, `ILU-02`, `TOM-01`).
- [ ] **E5-02** Cargar las luminarias y los tomacorrientes reales del proyecto o de la organización (`ILU-03`, `TOM-02`), y la tarifa y el límite de W/m² si se quieren (`ILU-04`).
- [ ] **E5-03** Conseguir planos reales (PDF de CAD con mucho rayado, DXF y PNG de arquitectura) para ajustar el reconocimiento.
- [ ] **E5-04** Revisar las reglas de las normas nuevas que traigan E3-03 a E3-06 antes de que alimenten un cálculo.

## Otras áreas
Van después de la disciplina eléctrica, salvo que una tarea eléctrica las necesite (entonces se nombra en esa tarea).

### Iluminación (`ILU`) · detalle e historial en [BACKLOG_ILUMINACION.md](BACKLOG_ILUMINACION.md)

*Pendientes (lo que quedó sin hacer o sin verificar) › De tu lado (no los puede hacer el programa)*
- [ ] **ILU-01** **Revisar y aprobar los niveles del Decreto 351/79** en la pantalla de normas ("Niveles de iluminación"). Mientras estén pendientes no alimentan ninguna meta.
- [ ] **ILU-02** **Confirmar con la norma vigente** los criterios de emergencia antipánico (0,5 lx y relación máx/mín 40) y el factor 0,9 del chequeo directo: están como valores típicos con confianza 0,5.
- [ ] **ILU-03** **Reemplazar las luminarias de fábrica** por las del proyecto (flujo, potencia, factor de potencia, curva): hoy son valores típicos marcados como ilustrativos.
- [ ] **ILU-04** **Cargar el límite de W/m² y la tarifa por kWh** en las opciones de cada hoja si quieres que la verificación de energía y el costo se calculen: el programa no trae ninguno.

*Pendientes (lo que quedó sin hacer o sin verificar) › Motor*
- [ ] **ILU-05** Filas industriales de la Tabla 2 del Decreto 351/79 (hoy hay una fila marcada "sin cargar").
- [ ] **ILU-06** Reglas de uniformidad y relaciones de luminancia del Decreto: se revisan pero no se usan para verificar.
- [ ] **ILU-07** Otras normas de iluminación (IRAM-AADL J 20-06, EN 12464-1) como paquetes de norma, con el selector de norma (ADR-0028).
- [ ] **ILU-08** Ambientes que no son rectángulos: se calcula sobre el rectángulo envolvente y se descartan las luminarias que caen fuera. Falta calcular sobre el contorno real y los ambientes girados.
- [ ] **ILU-09** Inter-reflexiones en el punto a punto (hoy solo luz directa) y luminarias inclinadas o giradas.
- [ ] **ILU-10** Cálculo propio de UGR (hoy solo se compara un valor calculado afuera).
- [ ] **ILU-11** Áreas exteriores: ubicar los proyectores (hoy solo se calcula la cantidad), tabla de niveles exteriores típicos y aprovechamiento del haz (CBU) desde la curva isocandela.
- [ ] **ILU-12** Emergencia: el motor ya revisa rutas de escape, pero la pantalla no deja dibujarlas ni cargar sus datos; tampoco hay campo para la iluminancia mínima propia del ambiente.
- [ ] **ILU-13** Importar curvas de fabricante (archivos IES y LDT) y tablas de utilización del fabricante. (La planilla del catálogo ya se importa, sin curvas.)

*Pendientes (lo que quedó sin hacer o sin verificar) › Plataforma*
- [~] **ILU-14** El rótulo de la memoria es una tabla de datos: falta el recuadro con los logos que llevan los planos emitidos.
- [ ] **ILU-15** Un solo estudio por hoja (sin historial de estudios anteriores).
- [ ] **ILU-16** La revisión de las reglas de iluminación guarda su estado junto al de AEA 90364 (un solo archivo de revisión): moverlo al motor de iluminación cuando haya más normas.
- [ ] **ILU-17** La pantalla de revisión de normas para reglas de iluminación no se probó en el navegador (sí por API y tipos).
- [ ] **ILU-18** Las pruebas de emergencia tardan unos 6 s (búsqueda de hasta 400 luminarias): acelerar la búsqueda o limitarla.
- [ ] **ILU-19** Las luminarias del grupo `emergency` no se ofrecen al comparar ni al elegir sola; hoy el grupo solo lo trae la de fábrica (las del catálogo propio que sean de emergencia deben llevar ese grupo).

*Mejoras › Pantalla*
- [ ] **ILU-20** Exportar el mapa a DXF. **En espera** (2026-11-01): todo lo que sea optimizar el DXF queda para después. → `ESP-01`.
- [ ] **ILU-21** Arrastrar las luminarias de la vista previa antes de aplicar (hoy se arrastran después, ya como nodos).

*Mejoras › Entregables*
- [ ] **ILU-22** Versión en Word de la memoria, si el cliente la pide.

### Tomacorrientes (`TOM`) · detalle e historial en [BACKLOG_TOMACORRIENTES.md](BACKLOG_TOMACORRIENTES.md)

*Pendiente › De tu lado*
- [ ] **TOM-01** **Confirmar en la página de normas los valores típicos** de «Tomacorrientes · valores típicos»: solo el depósito (un tomacorriente cada 9 m de perímetro, mínimo 2) viene de una cláusula; el resto es práctica habitual con confianza 0,4.
- [ ] **TOM-02** **Reemplazar los tomacorrientes de fábrica** por los del proyecto (potencia, corriente, IP).

*Pendiente › Motor*
- [ ] **TOM-03** Cantidades por cláusula de la norma para viviendas (770) y locales (771) cuando se carguen y aprueben las reglas.
- [ ] **TOM-04** Posición según puertas, muebles y puestos de trabajo (hoy se reparte parejo por las paredes); ambientes que no son rectángulos (hoy se usa el rectángulo envolvente).
- [ ] **TOM-05** Reglas especiales ya cargadas en las reglas de AEA que aún no se verifican: aulas con tomacorrientes junto al pizarrón, jardines infantiles a 1,7 m, tomas accesibles a niños (2x10+T con pantalla), circuitos ATE en rojo, carga de vehículos eléctricos.
- [ ] **TOM-06** Tomacorrientes de uso especial: un circuito por cada uno, con su destino.

*Pendiente › Plataforma*
- [ ] **TOM-07** Mapa del plano en el informe (la memoria de iluminación lo trae; esta aún no).
- [ ] **TOM-08** Exportar a DXF queda **en espera** con todo lo de optimizar el DXF.
- [ ] **TOM-09** La pantalla de normas con la unidad nueva no se probó en el navegador (sí por API y pruebas).

### Trazado (editor de planos) (`TRZ`) · detalle e historial en [BACKLOG_TRAZADO.md](BACKLOG_TRAZADO.md)

*Prioridad alta (orden sugerido)*
- [ ] **TRZ-01** Imán (snap) a nodos, puntos medios y grilla opcional; Mayús bloquea a ortogonal.
- [ ] **TRZ-02** Línea continua: el siguiente tramo arranca en el último nodo; Esc o doble clic corta.
- [ ] **TRZ-03** Barra de coordenadas abajo: X, Y en metros, escala y zoom.
- [ ] **TRZ-04** Colorear por circuito o tipo de bandeja, con leyenda, y rótulos de longitud en cada tramo.
- [ ] **TRZ-05** Selección rectangular por arrastre (además de Mayús+clic).
- [ ] **TRZ-06** Menú contextual (clic derecho): propiedades, borrar, asignar circuito y tipo.

*Salida*
- [~] **TRZ-07** Vista previa de impresión (hoja y rótulo) antes de generar. — Hoja simple con un rótulo básico; no es la lámina IRAM. → se hace en `E4-04`.

*Según la especialidad*
- [~] **TRZ-08** Modos por disciplina: la botonera y la paleta se adaptan (eléctrica, cloacas, etc.). — La paleta sale del perfil; la herramienta Ruta solo aparece en eléctrica.
- [~] **TRZ-09** Pendiente automática en cloacas con aviso si queda fuera de norma. — El motor ya calcula las cotas y avisa; ahora se ven sobre los nodos. Los valores de la norma siguen pendientes de confirmar.
- [~] **TRZ-10** Biblioteca de símbolos del catálogo, con rotación. — Hecho: giro del símbolo (también en el DXF). Falta: elegir el símbolo con una vista previa.

*Varios niveles*
- [x] **TRZ-11** Conectar nodos entre niveles (sube/baja) y ruta entre niveles por plenos. — Hecho: el enlace `nivel:nodo` de un conducto vertical y su comprobación (existe, cae en el mismo lugar, apunta de vuelta). Falta: medir un circuito que cruza niveles. → se hace en `E2-03`.

*Aspecto de escritorio y táctil*
- [~] **TRZ-12** Pellizco para zoom, dos dedos para panear, asas grandes de arrastre. — Hecho en el código; falta probarlo en una pantalla táctil real.

*Para hacer luego (lo que quedó incompleto o sin verificar) › Lo que no está completo*
- [x] **TRZ-13** Ruta de un circuito entre niveles: hoy solo se comprueban los enlaces de los conductos verticales; no se mide un circuito que cruza niveles (por plenos o por conductos verticales). → se hace en `E2-03`.
- [ ] **TRZ-14** Valores típicos, no de norma: tamaños de cada tipo, separaciones mínimas entre disciplinas y límites de ocupación son valores típicos; confirmarlos para cada proyecto contra su norma.
- [ ] **TRZ-15** Alineación entre disciplinas: dos disciplinas de un mismo nivel deben compartir el punto 0,0; avisar o alinear automáticamente.
- [ ] **TRZ-16** Vista de impresión: es una hoja simple; llevarla a la lámina IRAM con su rótulo. → se hace en `E4-04`.
- [ ] **TRZ-17** Táctil: pellizco y arrastre con dos dedos probados en pantalla táctil real; imán a vértices del fondo probado con un DXF real.
- [ ] **TRZ-18** Teléfono: el encabezado del trazado ocupa casi toda la primera pantalla; plegarlo para que el editor quede a la vista.
- [ ] **TRZ-19** Elegir símbolo con vista previa (biblioteca) y modos por disciplina (botonera propia de cada una).

*Para hacer luego (lo que quedó incompleto o sin verificar) › Otras cosas sin hacer o sin verificar*
- [ ] **TRZ-20** Probar a mano en el navegador lo que solo tiene prueba automática: matriz de copias, plantillas, copiar a otros niveles, reservar espacio, comentarios fijados, herramienta Ruta, alinear y recortar el fondo, exportar PNG e imprimir, historial con comparar.
- [ ] **TRZ-21** Reglas de separación de la empresa: hay API y panel dentro del proyecto, falta la pantalla en Datos de la consola.
- [ ] **TRZ-22** Más disciplinas con perfil propio (comunicaciones, climatización, civil, incendio): hoy solo hay eléctrica y cloacas, así que reglas como "fuerza y datos" no tienen con qué probarse.
- [ ] **TRZ-23** Pasos y aberturas coordinadas: hoy son un pedido con medidas; falta que aparezcan como marca en el plano de las dos disciplinas.
- [ ] **TRZ-24** Pendientes de antes: curvas en cables, elegir nodo intermedio de una ruta, desempate entre rutas iguales, valores de pendiente de cloacas de la norma, verificar el DXF en AutoCAD, GitHub Actions / Docker / migraciones, cobertura baja de los generadores por subproceso (sld, titleblock, mld, dxf).
- [ ] **TRZ-25** Subir `dev` a GitHub (solo cuando el responsable lo pida).

*Para hacer luego (lo que quedó incompleto o sin verificar) › Servicio de reconocimiento de arquitectura*
- [~] **TRZ-26** Fase 2, imágenes y PDF escaneado: paredes horizontales y verticales y huecos; sin arcos de puerta.
- [ ] **TRZ-27** Probarlo con planos reales de arquitectura y ajustar los umbrales (`params.json`): hasta ahora solo hay pruebas con planos sintéticos.
- [ ] **TRZ-28** Aceptar, corregir o borrar cada elemento reconocido (hoy se reconoce todo o nada); mostrar la confianza en el editor.
- [ ] **TRZ-29** Imágenes: paredes en diagonal, arcos de puerta (visión clásica) y planos fotografiados o torcidos.
- [ ] **TRZ-30** PDF de varias páginas y formularios anidados; rotación de página.
- [ ] **TRZ-31** Planos con mucho detalle: el fondo que dibuja el motor es simplificado (sin textos ni sombreados); ofrecer mantener el fondo fiel y superponer lo reconocido.
- [ ] **TRZ-32** Reglas de arquitectura para el trazado: avisar si una bandeja atraviesa una pared fuera de una puerta o ventana.

### Arquitectura (`epc_arch`) (`ARQ`) · detalle e historial en [BACKLOG_ARQUITECTURA.md](BACKLOG_ARQUITECTURA.md)

*Reconocimiento*
- [ ] **ARQ-01** Puertas finas del baño en PNG (p1 y p6): 4 de 6. Se ven completas en la imagen; una (0,6 m) no pasa los criterios de `swings.doors_at_wall_ends`. Falta instrumentar arco, espacio libre y hoja para ese caso.
- [ ] **ARQ-02** IoU de muros en PNG de p1, p3 y p6: 0,50 a 0,70 (meta 0,90). Muros de 12 cm pierden en la lectura de imagen.
- [ ] **ARQ-03** Escala de los PNG sin unidades: sale de las puertas (0,8 m típicas), con error de 2 a 4 % (p4: 10 %). Con una referencia en la imagen (escala gráfica, cota, o que el usuario la diga) se resuelve; el ajuste a anchos estándar empeoró y se descartó.
- [ ] **ARQ-04** Área de ambientes: 3 a 5 % de error contra una meta de 3 %. Pide cuadrícula más fina o calcular el polígono exacto.
- [ ] **ARQ-05** p2: cocina y estar son un solo espacio abierto para el motor (el tabique no cierra); la verdad los separa.
- [ ] **ARQ-06** Filtro de etiquetas antes de buscar puertas (R3.4): círculos, hexágonos, rombos y directrices a 45°.
- [ ] **ARQ-07** Huecos anchos (R3.7): portón de 3 m y corrediza de 1,2 m están en la verdad y se detectan en los planos de prueba; falta descartar huecos falsos por etiquetas en láminas reales.
- [ ] **ARQ-08** Espesores por familia (R3.3): vectorial ya da error de 0 cm; en imágenes depende de la escala.
- [ ] **ARQ-09** Verdad con coordenadas para láminas reales (A-201): hoy solo hay conteos; hace falta etiquetar a mano para medir F1 y `wall_iou` ahí.
- [ ] **ARQ-10** Planta alta de A-201: espesor 40 cm contra 30 cm de la baja y 45 muros; sospechoso.

*Salida (dibujo)*
- [ ] **ARQ-11** Escala automática que llene mejor la lámina (hoy 1:100 por defecto; una casa de 14 m queda chica en A1). Cambia el comportamiento por defecto del PRD: decidir antes.
- [ ] **ARQ-12** Nombre del ambiente que no cabe en una sala angosta: escribirlo más pequeño en vez de omitirlo.
- [ ] **ARQ-13** Etiqueta redonda P-02 del estudio de A-201 no se mueve.
- [ ] **ARQ-14** Cajas rectangulares de etiquetas de la fuente (PB-01 · 16,00 m²) pueden caer sobre un borde: son anotaciones del original.
- [ ] **ARQ-15** Muro marcado en gris oscuro y trazos extra en ventanas de la parte central de A-201.
- [ ] **ARQ-16** DXF sin logos del rótulo (el DXF no guarda imágenes aquí).
- [ ] **ARQ-17** PDF con Helvetica estándar (no lleva fuente embebida) y PNG con Arial del sistema: no se redistribuye `arial.ttf`.
- [ ] **ARQ-18** Renderizador de SVG (PNG vs SVG no se compara: la app no tiene ninguno).
- [ ] **ARQ-19** Empaquetado: agregar `epc_style.json` al `package-data` de `pyproject.toml` (hoy funciona con `PYTHONPATH=src`).

*Calidad y rendimiento*
- [ ] **ARQ-20** Rendimiento: un PNG de 2340×1740 tarda 15 s (meta 10 s por plano en A3): 26 lecturas de muros, huecos y ambientes, búsqueda de puertas (3,6 s) y relleno de ambientes (2 s). Posible mejora: evitar la segunda pasada completa de escala.
- [ ] **ARQ-21** Caché de máscaras repetidas (R4.8): no hecha porque el cuello de botella resultó ser el cálculo.
- [ ] **ARQ-22** CI propio de `epc_arch` (R4.9): hoy lo cubre el gate completo.
- [ ] **ARQ-23** Regresión visual PNG contra SVG (falta renderizador) y contra imágenes guardadas.

*Integración*
- [ ] **ARQ-24** El backend debe componer la lámina IRAM (`epc_titleblock.service.render` con los datos del proyecto) y dársela al motor (`sheets.iram_template` o `--sheet-svg`): hoy el comando v2 la genera él mismo por línea de comando.
- [ ] **ARQ-25** Cambios del PRD que modifican código existente y esperan aprobación: unificar los dibujantes antiguos (`svgout.py`, `planta_prueba`) con el modelo común `drawing.py` (fase de unificación, "primero sube todo al dev").
- [ ] **ARQ-26** Editor del Layout: verificar visualmente el cambio de capas ocultables tras las anotaciones y la separación de láminas.

*Hallazgos del proyecto 13 (hospital de tres niveles, `engine/arch/scripts/proyecto_13.py`)*
- [ ] **ARQ-27** El DXF ignora `CIRCLE` ("not read: 12 circle"): las burbujas de los ejes se pierden y la lámina sale sin ejes dibujados, solo con las letras. Leerlos como arcos de 360° y mandarlos a anotaciones.
- [ ] **ARQ-28** Los códigos de rótulo con dígito en la sigla (`N1-01`, `P1-02`) no se reconocen: quedan pegados al nombre ("HABITACIÓN 101 N1-01") y no se lee la superficie escrita (`written_m2` vacío). `TAG_CODE` y `TAG` de `room_names.py` aceptan solo letras antes del guion.
- [ ] **ARQ-29** Puertas de 1,40 m (de camilla): 4 de 4 en el nivel de quirófanos y la de acceso de la planta baja no se reconocen; salen como hueco o como ventana "de un trazo". Revisar los rangos de ancho de `swings` (`width_spread`) y el cálculo del ancho usual.
- [ ] **ARQ-30** Una puerta que abre hacia un pasillo lo parte: aparecen dos ambientes sin nombre de 4 a 10 m² por nivel y el pasillo principal pierde el 25 % de su área medida. Descontar las hojas y arcos de giro al cerrar ambientes.
- [ ] **ARQ-31** Ventanas en PNG (tres trazos de 1 px en muros de 12 a 30 cm a 60 px/m): 16 de 35. Es la misma debilidad de las ventanas finas de los PNG ya anotada arriba.
- [ ] **ARQ-32** Área medida de los locales: 5 a 9 % de error medio (máximo 26 % en pasillos) contra la verdad calculada con shapely; la meta es 3 %.
- [ ] **ARQ-33** Una ventana falsa de "2 paneles dentro del muro" en la planta de internación, junto a una puerta de 0,90 m.
- [ ] **ARQ-34** PNG de 2940 × 2220: 16 a 21 s por plano (ya anotado en rendimiento).

*Láminas y estilo de la organización*
- [ ] **ARQ-35** Falta verificar con un proyecto real que la lámina propia (márgenes, rótulo) sale bien en los unifilares y multifilares: la configuración ya viaja en `titleblock.sheet_config`.
- [ ] **ARQ-36** La franja de coordenadas se escribe en mm (es demasiado angosta para arrastrarla); los márgenes sí se arrastran en la vista de toda la lámina.
- [ ] **ARQ-37** `epc_plan` (DXF de las disciplinas) y los generadores de unifilares dibujan con sus propias plumas: no leen todavía las de la organización.

### Pliegos técnicos (`PLG`) · detalle e historial en [BACKLOG_PLIEGOS.md](BACKLOG_PLIEGOS.md)

*Pendientes*
- [ ] **PLG-01** **Tres convenciones de estructura conviven.** El agente nuevo usa 16 secciones en un solo archivo; el skill y el agente anterior usaban 9 capítulos (Alcance, Informe descriptivo, Normas, Materiales y equipos, Ejecución, Controles de calidad, Documentación de entrega, Garantías, Responsabilidades) y el verificador espera 10 archivos `NN_Nombre.md` con `00_Index_and_Control.md`. Decidir una sola y alinear las otras dos. Correspondencia aproximada del modelo de 9 capítulos al nuevo: Alcance y generalidades → Objetivo + Alcance; Informe descriptivo → Memoria Descriptiva; Normas → Marco Normativo; Materiales y equipos + Ejecución → Condiciones Generales de Ejecución + Requisitos Técnicos; Controles de calidad → Ensayos + Criterios de Aceptación; Documentación de entrega → Documentación Técnica; Garantías y Responsabilidades → Responsabilidades del Contratista + Recepción Provisoria y Final.
- [ ] **PLG-02** **El verificador no revisa el archivo único.** `specification_verifier` lista `NN_Nombre.md` y marca como fuera de patrón cualquier otro archivo; hace falta un modo para un pliego en un solo archivo (las comprobaciones de obligaciones, normas repetidas, comerciales y formato Pandoc sirven igual).
- [ ] **PLG-03** **Pasos 2, 5 y 6 del skill** (puerta por capítulo, guardado por capítulo, autocontrol por capítulo) a reescribir según la estructura que se elija.
- [ ] **PLG-04** **Probar el agente con un pliego real**: el HVAC de `incoming/` (Parte 4, Especificaciones Particulares) como caso de comparación.
- [ ] **PLG-05** **Modo de guardado**: el agente puede escribir en el proyecto; confirmar que solo lo haga en `02-engineering/TECHNICAL_SPECS/` y nunca sobrescriba (hoy lo dice su prompt, no hay una restricción técnica).

## Harness de disciplina (`HAR`) · [ADR-0033](architecture/decisions/ADR-0033-discipline-harnesses.md)
- [x] (2026-12-22) **HAR-01** Backend: proyectos en carpeta única por cliente, disciplinas, cargas hacia `low-voltage`, cálculo, resultados y publicación.
- [ ] **HAR-02** Unifilar, iluminación, tomacorrientes y planos calculados por los harness (`low-voltage`, `lighting`, `drawing`) en lugar de los motores de la plataforma.
- [x] (2026-12-23) **HAR-03** Frontend: directorio y disciplinas en «Nuevo proyecto», alimentación de cada tablero y pestaña «Cálculos» con datos que faltan, cálculo, resultados, memorias y publicación del harness.
- [ ] **HAR-07** Rótulos en español de los campos de `inputs` de las disciplinas que no son baja tensión ni climatización: hoy la pestaña «Cálculos» los muestra con su nombre en inglés, porque los esquemas de los harness no traen título.
- [x] (2026-12-27) **HAR-04** Publicar todas las disciplinas desde la plataforma: lo hace el coordinador (`pipeline`), que convierte a Word las memorias de las que no lo hacen solas.
- [x] (2026-12-23) **HAR-08** Lo que la consola `291-console-ui` mostraba de los harness: estado de la instalación (consola técnica › Harness), preguntas entre disciplinas y pendientes del proyecto, y el plan de datos de cada disciplina (pestaña «Cálculos»).
- [x] (2026-12-23) **HAR-09** De `291-console-ui`: cronograma de todos los proyectos en una sola pantalla (Proyectos › Cronograma) y actualización sola cada 30 s. El avance es el del estado de cada proyecto; no se cambia arrastrando la barra, como en la consola.
- [ ] **HAR-10** De `291-console-ui`: solicitudes de proyecto. Un miembro pide un proyecto y el administrador de la organización lo aprueba o lo rechaza. Hoy cualquier miembro crea proyectos directamente. **(Dueño decide)** si se le quita ese permiso.
- [ ] **HAR-11** De `291-console-ui`: biblioteca de símbolos con propuestas de las organizaciones y revisión de la plataforma. Los símbolos de la consola ya están en `engine/symbols`, la única biblioteca (ADR-0012), que es código versionado con sus bloques DXF. **(Dueño decide)** cómo entra en ella un símbolo aprobado.
- [x] (2026-12-23) **HAR-12** De `291-console-ui`: comentarios en lo que envía el cliente (Datos de entrada) y descarga de sus adjuntos.
- [x] (2026-12-23) **HAR-13** Retirar `291-console-ui`. Su código queda guardado en un paquete de git en el equipo del dueño, por si hace falta para `HAR-10` y `HAR-11`. Sus cuentas, empresas y registro de actividad no se pasan: la plataforma ya los tiene.
- [x] (2026-12-22) **HAR-05** Completar desde la plataforma los datos que faltan en los `inputs` de cada harness: `GET` y `PUT` de `/harness/{discipline}/inputs/{module}` (qué falta y dónde, el esquema del harness, y nunca pisa lo que cambió otro). La pantalla va en `HAR-03`.
- [x] (2026-12-22) **HAR-06** Complejidad de `projects/service.py` (`catalog`, `_scope_errors`, `_validate`, `create`) y regenerar el plugin `plan-drawing`: el gate ya fallaba antes de HAR-01.
- [x] (2026-12-27) **HAR-14** Proyecto completo desde la web: «Nuevo proyecto» ofrece también las disciplinas que no están en el catálogo (planos, 3D, pliego, compras...), el pipeline corre siempre entero con entrega progresiva (`/harness/pipeline`), el estado de los resultados se mantiene solo (`/harness/status`) y se conectan disciplinas desde la pantalla (`/harness/links`).
- [ ] **HAR-15** Mostrar en la web la comparación entre dos corridas del pipeline (qué documentos cambiaron y por qué).
- [x] (2026-12-27) **HAR-16** Asistente del proyecto: un chat que cumple lo que se pide en palabras con las acciones del harness y nada más (sin consola, sin editor, sin scripts), con opciones para permitirle cambiar datos, calcular y consultar servicios externos. Usa Claude Code de la computadora (ADR-0034).
- [ ] **HAR-17** Adjuntar archivos desde el chat: hoy se dejan en la carpeta de información de entrada del proyecto.
- [x] (2026-12-30) **HAR-18** Estado «emitido para licitar, en espera del cliente», con la fecha, la revisión y lo enviado; el proyecto propone la última revisión que emitieron los harness. Pantallas en `291-frontend`.

## En espera / más adelante
Nada de esto se hace hasta que el dueño lo pida.
- [ ] **ARQ-38** **Fotos con OpenCV** (Apache-2.0, `opencv-python-headless`): corregir la perspectiva marcando 4 puntos, detectar líneas en cualquier ángulo (hoy una imagen solo lee muros horizontales, verticales y a 45°), normalizar sombras e iluminación. La escala de una foto sin escala escrita sale de una calibración manual (dos puntos y la distancia real). OCR opcional con Tesseract (Apache-2.0) para cotas y escala escrita. Los clientes entregan fotos, PDF o DWG, casi nunca IFC. (Arquitectura (`epc_arch`))
- [ ] **ESP-01** Exportar a DXF los mapas de lux y el plano de tomacorrientes, y todo lo de optimizar el DXF (decidido el 2026-11-01; ver `ILU-20`).
- [ ] **ESP-02** Modelo único 2D/3D con exportación IFC ([ADR-0032](architecture/decisions/ADR-0032-single-2d-3d-model.md)), fases 1 a 5. DWG no se necesita.
- [ ] **ESP-03** Subir `dev` a GitHub (solo cuando el dueño lo pida).
