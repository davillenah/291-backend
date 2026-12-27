# Dependencias e impacto

> Archivo generado por `python tools/build/impact_map.py` a partir del código (importaciones y referencias a módulos del motor). No se edita a mano: el gate avisa si quedó desactualizado.

Cómo leerlo: **Usa** = de qué depende la unidad; **Lo usan** = quién se rompe o cambia si esta unidad cambia; **Impacto** = todo lo que alcanza, directa o indirectamente.

## Motores

| Unidad | Usa | Lo usan | Impacto si la modificas |
|---|---|---|---|
| `aea90364` | — | `backend.catalogs`, `backend.engineering`, `backend.lighting`, `backend.norms`, `backend.receptacles`, `backend.sld`, `drawing`, `lighting`, `mld`, `sld`, `standards` | `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.core`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.identity`, `backend.intake`, `backend.issuing`, `backend.knowledge`, `backend.layout`, `backend.legacy`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sheets`, `backend.sld`, `backend.wbs`, `drawing`, `lighting`, `mld`, `sld`, `standards` |
| `arch` | `titleblock` | `backend.layout`, `backend.sheets` | `backend.app`, `backend.coordination`, `backend.issuing`, `backend.layout`, `backend.lighting`, `backend.masterdata`, `backend.receptacles`, `backend.sheets`, `backend.sld` |
| `documents` | — | — | — |
| `drawing` | `aea90364`, `dxf`, `mld`, `sld`, `titleblock` | `backend.core`, `backend.issuing`, `backend.lighting`, `backend.sld` | `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.core`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.identity`, `backend.intake`, `backend.issuing`, `backend.knowledge`, `backend.layout`, `backend.legacy`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sheets`, `backend.sld`, `backend.wbs` |
| `dxf` | — | `backend.catalogs`, `backend.layout`, `drawing`, `mld`, `plan`, `sld`, `titleblock` | `arch`, `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.core`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.identity`, `backend.intake`, `backend.issuing`, `backend.knowledge`, `backend.layout`, `backend.legacy`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sheets`, `backend.sld`, `backend.wbs`, `drawing`, `mld`, `plan`, `sld`, `titleblock` |
| `lighting` | `aea90364` | `backend.lighting`, `backend.norms` | `backend.app`, `backend.lighting`, `backend.norms`, `backend.receptacles` |
| `mld` | `aea90364`, `dxf`, `symbols`, `titleblock` | `drawing` | `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.core`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.identity`, `backend.intake`, `backend.issuing`, `backend.knowledge`, `backend.layout`, `backend.legacy`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sheets`, `backend.sld`, `backend.wbs`, `drawing` |
| `plan` | `dxf` | `backend.coordination`, `backend.layout`, `backend.norms`, `backend.projects` | `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.intake`, `backend.issuing`, `backend.layout`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sld`, `backend.wbs` |
| `receptacles` | — | `backend.norms`, `backend.receptacles` | `backend.app`, `backend.lighting`, `backend.norms`, `backend.receptacles` |
| `rules` | — | `backend.knowledge` | `backend.admin`, `backend.app`, `backend.knowledge` |
| `sld` | `aea90364`, `dxf`, `symbols`, `titleblock` | `drawing` | `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.core`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.identity`, `backend.intake`, `backend.issuing`, `backend.knowledge`, `backend.layout`, `backend.legacy`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sheets`, `backend.sld`, `backend.wbs`, `drawing` |
| `standards` | `aea90364` | — | — |
| `symbols` | — | `backend.admin`, `backend.catalogs`, `backend.sld`, `mld`, `sld` | `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.core`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.identity`, `backend.intake`, `backend.issuing`, `backend.knowledge`, `backend.layout`, `backend.legacy`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sheets`, `backend.sld`, `backend.wbs`, `drawing`, `mld`, `sld` |
| `titleblock` | `dxf` | `arch`, `backend.layout`, `backend.sheets`, `drawing`, `mld`, `sld` | `arch`, `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.core`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.identity`, `backend.intake`, `backend.issuing`, `backend.knowledge`, `backend.layout`, `backend.legacy`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sheets`, `backend.sld`, `backend.wbs`, `drawing`, `mld`, `sld` |

## Módulos del backend

| Módulo | Usa | Lo usan |
|---|---|---|
| `backend.admin` | `backend.catalogs`, `backend.core`, `backend.deliverables`, `backend.identity`, `backend.knowledge`, `backend.projects`, `symbols` | `backend.app` |
| `backend.app` | `backend.admin`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.core`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.identity`, `backend.intake`, `backend.issuing`, `backend.knowledge`, `backend.layout`, `backend.legacy`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sheets`, `backend.sld`, `backend.wbs` | — |
| `backend.assistant` | `backend.core`, `backend.harness`, `backend.identity`, `backend.projects` | `backend.app` |
| `backend.backlog` | `backend.core`, `backend.projects`, `backend.wbs` | `backend.app`, `backend.reporting` |
| `backend.catalogs` | `aea90364`, `backend.core`, `backend.identity`, `backend.projects`, `dxf`, `symbols` | `backend.admin`, `backend.app`, `backend.layout`, `backend.sld` |
| `backend.coordination` | `backend.core`, `backend.identity`, `backend.layout`, `backend.projects`, `plan` | `backend.app` |
| `backend.core` | `drawing` | `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.identity`, `backend.intake`, `backend.issuing`, `backend.knowledge`, `backend.layout`, `backend.legacy`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sheets`, `backend.sld`, `backend.wbs` |
| `backend.deliverables` | `backend.core`, `backend.projects` | `backend.admin`, `backend.app`, `backend.engineering`, `backend.issuing`, `backend.management`, `backend.reporting`, `backend.requirements` |
| `backend.engineering` | `aea90364`, `backend.core`, `backend.deliverables`, `backend.identity`, `backend.intake`, `backend.projects` | `backend.app`, `backend.harness`, `backend.issuing`, `backend.layout`, `backend.lighting`, `backend.receptacles`, `backend.sld` |
| `backend.harness` | `backend.core`, `backend.engineering`, `backend.identity`, `backend.projects` | `backend.app`, `backend.assistant`, `backend.intake` |
| `backend.identity` | `backend.core` | `backend.admin`, `backend.app`, `backend.assistant`, `backend.catalogs`, `backend.coordination`, `backend.engineering`, `backend.harness`, `backend.intake`, `backend.layout`, `backend.lighting`, `backend.masterdata`, `backend.norms`, `backend.projects`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.sheets` |
| `backend.intake` | `backend.core`, `backend.harness`, `backend.identity`, `backend.projects` | `backend.app`, `backend.engineering`, `backend.management`, `backend.reporting`, `backend.requirements`, `backend.sld` |
| `backend.issuing` | `backend.core`, `backend.deliverables`, `backend.engineering`, `backend.masterdata`, `backend.projects`, `backend.sld`, `drawing` | `backend.app` |
| `backend.knowledge` | `backend.core`, `rules` | `backend.admin`, `backend.app` |
| `backend.layout` | `arch`, `backend.catalogs`, `backend.core`, `backend.engineering`, `backend.identity`, `backend.masterdata`, `backend.projects`, `backend.sheets`, `backend.sld`, `dxf`, `plan`, `titleblock` | `backend.app`, `backend.coordination`, `backend.lighting`, `backend.receptacles` |
| `backend.legacy` | `backend.core` | `backend.app` |
| `backend.lighting` | `aea90364`, `backend.core`, `backend.engineering`, `backend.identity`, `backend.layout`, `backend.masterdata`, `backend.norms`, `backend.projects`, `drawing`, `lighting` | `backend.app`, `backend.receptacles` |
| `backend.management` | `backend.core`, `backend.deliverables`, `backend.intake`, `backend.projects`, `backend.requirements` | `backend.app`, `backend.reporting` |
| `backend.masterdata` | `backend.core`, `backend.identity`, `backend.projects`, `backend.sheets` | `backend.app`, `backend.issuing`, `backend.layout`, `backend.lighting`, `backend.receptacles`, `backend.sld` |
| `backend.norms` | `aea90364`, `backend.core`, `backend.identity`, `lighting`, `plan`, `receptacles` | `backend.app`, `backend.lighting` |
| `backend.projects` | `backend.core`, `backend.identity`, `plan` | `backend.admin`, `backend.app`, `backend.assistant`, `backend.backlog`, `backend.catalogs`, `backend.coordination`, `backend.deliverables`, `backend.engineering`, `backend.harness`, `backend.intake`, `backend.issuing`, `backend.layout`, `backend.lighting`, `backend.management`, `backend.masterdata`, `backend.receptacles`, `backend.registers`, `backend.reporting`, `backend.requirements`, `backend.schedule`, `backend.sld`, `backend.wbs` |
| `backend.receptacles` | `aea90364`, `backend.core`, `backend.engineering`, `backend.identity`, `backend.layout`, `backend.lighting`, `backend.masterdata`, `backend.projects`, `receptacles` | `backend.app` |
| `backend.registers` | `backend.core`, `backend.identity`, `backend.projects` | `backend.app`, `backend.reporting`, `backend.requirements` |
| `backend.reporting` | `backend.backlog`, `backend.core`, `backend.deliverables`, `backend.identity`, `backend.intake`, `backend.management`, `backend.projects`, `backend.registers`, `backend.requirements`, `backend.schedule`, `backend.wbs` | `backend.app` |
| `backend.requirements` | `backend.core`, `backend.deliverables`, `backend.identity`, `backend.intake`, `backend.projects`, `backend.registers` | `backend.app`, `backend.management`, `backend.reporting` |
| `backend.schedule` | `backend.core`, `backend.projects`, `backend.wbs` | `backend.app`, `backend.reporting` |
| `backend.sheets` | `arch`, `backend.core`, `backend.identity`, `titleblock` | `backend.app`, `backend.layout`, `backend.masterdata` |
| `backend.sld` | `aea90364`, `backend.catalogs`, `backend.core`, `backend.engineering`, `backend.intake`, `backend.masterdata`, `backend.projects`, `drawing`, `symbols` | `backend.app`, `backend.issuing`, `backend.layout` |
| `backend.wbs` | `backend.core`, `backend.projects` | `backend.app`, `backend.backlog`, `backend.reporting`, `backend.schedule` |

## Paquetes externos por unidad del motor

Lo declarado en `pyproject.toml` frente a lo que el código importa de verdad.

| Unidad | Importa | Declarado | Falta declarar |
|---|---|---|---|
| `aea90364` | `openpyxl` | `openpyxl` | — |
| `arch` | `ezdxf`, `numpy`, `pillow`, `pypdfium2` | `ezdxf`, `numpy`, `pillow`, `pypdfium2` | — |
| `documents` | `playwright`, `pypdf`, `python-docx` | `playwright`, `pypdf`, `python-docx` | — |
| `drawing` | `ezdxf`, `matplotlib`, `openpyxl` | `epc-aea90364`, `epc-mld`, `epc-sld`, `epc-titleblock`, `ezdxf`, `matplotlib`, `openpyxl` | — |
| `dxf` | `ezdxf`, `lxml`, `shapely`, `svgelements`, `vtracer` | `ezdxf`, `lxml`, `shapely`, `svgelements`, `vtracer` | — |
| `lighting` | — | — | — |
| `mld` | `lxml` | `epc-aea90364`, `epc-dxf`, `epc-symbols`, `epc-titleblock`, `lxml` | — |
| `plan` | `ezdxf` | `epc-dxf`, `ezdxf` | — |
| `receptacles` | — | — | — |
| `rules` | — | — | — |
| `sld` | `cairosvg`, `lxml`, `openpyxl` | `cairosvg`, `epc-aea90364`, `epc-dxf`, `epc-symbols`, `epc-titleblock`, `lxml`, `openpyxl` | — |
| `standards` | `jsonschema`, `pypdf`, `pypdfium2` | `jsonschema`, `pillow`, `pypdf`, `pypdfium2` | — |
| `symbols` | — | — | — |
| `titleblock` | — | `epc-dxf` | — |

## Plugins

| Plugin | Empaqueta (motor) | Requiere (plugins) | Lo requieren |
|---|---|---|---|
| `aea-calc` | `aea90364` | — | `board-design`, `mld`, `sld`, `standard-ingest` |
| `board-design` | `aea90364`, `drawing`, `dxf`, `mld`, `sld`, `symbols`, `titleblock` | `aea-calc`, `dxf-output`, `iram-titleblock`, `mld`, `sld` | — |
| `doc-quality` | `documents` | — | `pm2-docs`, `spec-writer` |
| `dxf-output` | `dxf` | — | `board-design`, `iram-titleblock`, `mld`, `plan-drawing`, `sld` |
| `equipment-catalog` | — | — | `procurement` |
| `iec-symbols` | `symbols` | — | `mld`, `sld` |
| `intake-analysis` | — | — | — |
| `iram-titleblock` | `dxf`, `titleblock` | `dxf-output` | `board-design`, `mld`, `sld` |
| `mld` | `aea90364`, `dxf`, `mld`, `symbols`, `titleblock` | `aea-calc`, `dxf-output`, `iec-symbols`, `iram-titleblock` | `board-design` |
| `plan-drawing` | `dxf`, `plan` | `dxf-output` | — |
| `pm2-docs` | `documents` | `doc-quality` | — |
| `procurement` | — | `equipment-catalog` | — |
| `sld` | `aea90364`, `dxf`, `sld`, `symbols`, `titleblock` | `aea-calc`, `dxf-output`, `iec-symbols`, `iram-titleblock` | `board-design` |
| `spec-writer` | `documents` | `doc-quality` | — |
| `standard-ingest` | `aea90364`, `rules`, `standards` | `aea-calc` | — |
