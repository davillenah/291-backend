# ADR-0033: Projects made and calculated by the discipline harnesses

- **Status:** Accepted
- **Date:** 2026-12-22

## Context
The discipline harnesses (low voltage, HVAC, drawing...) and their coordinator are separate repositories with their own project folder. The platform had another folder and calculated with its own engines, so the
same project could not be worked on in both. The owner chose this platform as the only front end, and the harnesses as what calculates.

## Decision
1. **They stay separate.** The platform runs their command lines (`epc.core.harness`); it never imports them. `EPC_COORDINATOR` names the folder of the coordinator; without it the platform works as before.
2. **One folder per project**, created by the coordinator: `<projects folder>/<client>/<code>`, with inputs, editable documents and deliverables in view and everything internal in the hidden `.harness`. What the
   platform keeps (`.epc`, `workspace`, the records of the transmittals) goes in `.harness/platform`. `epc.core.folders` is the only place that knows the layouts.
3. **The projects folder** is the coordinator's (`COORDINATOR_PROJECTS`: a folder, or `documents` for `Documents/291-projects`). Another base folder may be chosen for each project when `EPC_FOLDER_BROWSER` is on
   (by default only outside production: on a shared server it would show the folders of the server).
4. **Lists are read from the folders**, not by asking the coordinator, which takes seconds.
5. **The load list** of the platform is the client's data and feeds the inputs of low voltage (load schedule, supply of each board, length of each circuit). What it does not say stays as the engineer left it, or empty:
   no power factor, phase or method is assumed.
6. **Publishing never overwrites** a document a person changed. Only what the harness does not consider a draft is offered to be issued.
7. **The whole project is calculated at once** (2026-12-27): the coordinator runs every discipline, sources first, and delivers the documents of each one as it ends (its ADR 0015). The platform starts it apart, shows how far
   it went from the file the coordinator keeps, and asks again for the state of the results by itself when a file of the project changes. It no longer publishes documents of a discipline on its own.

## Consequences
- Projects made before keep working; those of the harnesses are shown without being written to until something is changed in them.
- The single-line, lighting, receptacles and plan screens still calculate with the engines of the platform (HAR-02): their results and those of the harness must not be mixed in one issue.
