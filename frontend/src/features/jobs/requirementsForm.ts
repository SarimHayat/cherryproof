import type { Job, Requirement, RequirementInput } from "./api";

export interface RequirementRow {
  entryId?: string;
  text: string;
  importance: "required" | "preferred";
  years: string;
  skills: string;
}

export interface RequirementsForm {
  required_skills: string;
  preferred_skills: string;
  responsibilities: string;
  experience: RequirementRow[];
  education: RequirementRow[];
  technical: RequirementRow[];
}

export const ROW_KINDS = ["experience", "education", "technical"] as const;

export function toForm(job: Job): RequirementsForm {
  const of = (kind: Requirement["kind"]) => job.requirements.filter((item) => item.kind === kind);
  const lines = (items: Requirement[]) => items.map((item) => item.text).join("\n");
  const rows = (kind: Requirement["kind"]): RequirementRow[] =>
    of(kind).map((item) => ({
      entryId: item.id,
      text: item.text,
      importance: item.importance,
      years: item.minimum_years?.toString() ?? "",
      skills: item.skills.join(", "),
    }));
  return {
    required_skills: lines(of("skill").filter((item) => item.importance === "required")),
    preferred_skills: lines(of("skill").filter((item) => item.importance === "preferred")),
    responsibilities: lines(of("responsibility")),
    experience: rows("experience"),
    education: rows("education"),
    technical: rows("technical"),
  };
}

const split = (text: string, by: RegExp) =>
  text
    .split(by)
    .map((part) => part.trim())
    .filter(Boolean);

/**
 * Turns the form into the list the API expects. `boxes` names the form box behind each entry, so
 * that a problem the server reports can be shown in the right place.
 */
export function toRequirements(form: RequirementsForm, job: Job) {
  const requirements: RequirementInput[] = [];
  const boxes: string[] = [];
  // A line that still reads the same is the same requirement, so it keeps its evidence.
  const unused = [...job.requirements];
  const idOf = (kind: Requirement["kind"], text: string) => {
    const same = (item: Requirement) =>
      item.kind === kind && item.text.toLowerCase() === text.toLowerCase();
    const index = unused.findIndex(same);
    return index < 0 ? null : (unused.splice(index, 1)[0]?.id ?? null);
  };
  const add = (box: string, requirement: RequirementInput) => {
    requirements.push(requirement);
    boxes.push(box);
  };

  for (const importance of ["required", "preferred"] as const) {
    const box = `${importance}_skills` as const;
    for (const line of split(form[box], /\n/)) {
      const skills = split(line, /\s+or\s+/i);
      add(box, { id: idOf("skill", line), kind: "skill", importance, skills });
    }
  }
  for (const kind of ROW_KINDS) {
    form[kind].forEach((row, index) => {
      const isExperience = kind === "experience";
      add(`${kind}.${index}.text`, {
        id: row.entryId ?? null,
        kind,
        importance: row.importance,
        text: row.text.trim() || null,
        minimum_years: isExperience && row.years.trim() ? Number(row.years) : null,
        skills: isExperience ? split(row.skills, /,/) : [],
      });
    });
  }
  for (const text of split(form.responsibilities, /\n/)) {
    add("responsibilities", {
      id: idOf("responsibility", text),
      kind: "responsibility",
      importance: "required",
      text,
      skills: [],
    });
  }
  return { requirements, boxes };
}
