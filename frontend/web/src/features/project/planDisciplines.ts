/** The plan disciplines (profiles of the drawing: arquitectura, electrica_BT, civil, sanitaria_cloacas...) that go with the discipline of the project chosen in Engineering, so that the person picks a discipline once. */
export interface ProfileRef { id: string; project_discipline?: string }

/** The discipline of the project that a drawing profile belongs to: architecture has no `project_discipline` in its profile (it is always there), so it is the project's Architecture. */
export const projectDisciplineOf = (p: ProfileRef): string => p.project_discipline || (p.id === "arquitectura" ? "architecture" : "");

/** Does a drawing profile show under the discipline chosen? When the project has one discipline (nothing is chosen) every profile does. A project that has no Architecture discipline (older ones) keeps the architecture
 *  drawing under every discipline: the plan is there to draw over. */
export function profileFits(p: ProfileRef, chosen: string | undefined, projectDisciplines: string[] | undefined): boolean {
  if (!chosen || !projectDisciplines || projectDisciplines.length < 2) return true;
  if (projectDisciplineOf(p) === chosen) return true;
  return p.id === "arquitectura" && !projectDisciplines.includes("architecture");
}
