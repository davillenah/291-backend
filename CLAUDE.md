# 291-backend (EPC-291) — guía para sesiones de Claude

- **Dos repositorios, una carpeta por cada uno:** `291-frontend` (pantallas) y `291-backend` (este: API, base de datos y motores). El coordinador de los harness es `291-coordinator`. Los **proyectos no van en ninguno**: viven en la carpeta de proyectos del coordinador (`00-projects-harness` en desarrollo, `Documents\291-projects` en producción).

- **Qué es:** plataforma EPC de ingeniería automatizada (engine Python + backend FastAPI + plugins de Claude). Visión y estado: `README.md`, `CHANGELOG.md`, `docs/architecture/decisions/` (ADR).
- **Capa Claude:** plugins, skills y agentes versionados viven en `claude/` (registro: `claude/plugins/registry.json`, regenerar con `python tools/build/epc_build.py registry`). `.claude/` es configuración local ignorada por git.
- **Ramas y release:** `docs/BRANCHING.md`. `main` estable y con tag; `dev` integración; ramas `feature|fix|chore/*` se fusionan con `--no-ff` tras `python tools/ci/run_gate.py` en verde. Nunca se sube a GitHub sin que el dueño lo pida.
- **Quién depende de quién:** `docs/architecture/DEPENDENCIAS.md` (generado del código con `python tools/build/impact_map.py`): qué usa cada motor, quién lo usa y qué se afecta si lo cambias. Consultarlo antes de tocar un motor.
- **Reglas fijas:** una sola fuente de la verdad por dato (ADR-0012); normas/PDF con copyright y `local/` nunca se versionan; el usuario MASTER de desarrollo vive solo en `local/` y nunca llega a `main`; el usuario final no ve formatos internos (JSON, YAML, Python, Markdown); `.svg` no es entregable.
- **Idioma:** se explica al usuario en español; el contenido del producto va en inglés (con i18n es/en en la interfaz).
- **Backlog (revisarlo siempre):** los pendientes viven en un solo lugar, `docs/BACKLOG.md` (los `docs/BACKLOG_*.md` son historial de lo hecho). Al empezar una sesión, leerlo y, si el dueño no pidió otra cosa, proponer la primera tarea `[ ]` de «Siguiente» y avanzar en orden. Una tarea por rama `feat/<id>-<nombre>`, gate en verde y merge `--no-ff` a `dev`. Al cerrarla, en el mismo commit: marcarla `[x] (fecha)`, anotar lo que quedó con un ID nuevo o como `[~]` y correr la cola de «Siguiente». Lo nuevo que aparezca se agrega con un ID. Nunca se borra un pendiente sin hacerlo o sin una decisión del dueño, y lo marcado **(Dueño)** se le recuerda, no se ejecuta.

## Programas de diseño
**IMPORTANTE. AutoCAD, SolidWorks, Revit y SketchUp están prohibidos** (orden del dueño, 27/12/2026). No se ejecutan, no se automatizan, no se exigen ni se proponen, aunque estén instalados. Se usa el reemplazo:

| Prohibido | Usar | Sin abrir la ventana |
|---|---|---|
| AutoCAD (y su consola) | Open CAD Studio | `OpenCADStudio --export entrada.dwg salida.dxf`, `--serve`, `--mcp` |
| SolidWorks | SolidCraft | `solidcraft-cli run`, `solidcraft-cli eval`, su servidor MCP |
| Revit | BIMCraft (IPedrax) | `bimcraft-cli convert`, `bimcraft-cli run`, `bimcraft-cli mcp` |
| SketchUp | IngeTrazo | `ingetrazo-mcp` |

Los archivos que otros entregan en los formatos de esos programas se leen con el reemplazo. Si el reemplazo no puede hacer algo, se avisa y se registra en el backlog; nunca se vuelve al programa prohibido.
