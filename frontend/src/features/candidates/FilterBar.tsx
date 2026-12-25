import { X } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Button } from "@/components/Button";
import { SelectField } from "@/components/SelectField";
import { TextField } from "@/components/TextField";
import { JobOptions } from "@/features/jobs/JobOptions";
import { useCandidateSkills } from "./api";
import { EXPERIENCE, type Filters } from "./filters";

interface FilterBarProps {
  filters: Filters;
  onChange: (filters: Filters) => void;
  /** Starts in the search field, for someone who pressed the search button in the menu. */
  autoFocus?: boolean;
}

export function FilterBar({ filters, onChange, autoFocus }: FilterBarProps) {
  const [text, setText] = useState(filters.text);
  const skills = useCandidateSkills();
  const others = skills.data?.filter((skill) => !filters.skills.includes(skill.name)) ?? [];

  function search(event: FormEvent) {
    event.preventDefault();
    onChange({ ...filters, text: text.trim() });
  }

  return (
    <section aria-label="Filters" className="sheet grid gap-4 p-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] compact:px-4.5 compact:py-4 compact:gap-3">
      <form role="search" onSubmit={search} className="flex items-end gap-3">
        <div className="min-w-0 flex-1">
          <TextField
            label="Search"
            type="search"
            autoFocus={autoFocus}
            placeholder="Name, job title, company, place or skill"
            maxLength={200}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        </div>
        <Button type="submit" variant="outline">Search</Button>
      </form>
      <div className="grid gap-4 sm:grid-cols-3 compact:gap-3">
        <SelectField
          label="Skills"
          value=""
          onChange={(event) =>
            onChange({ ...filters, skills: [...filters.skills, event.target.value] })
          }
        >
          <option value="">{filters.skills.length > 0 ? "Add another skill" : "Any skills"}</option>
          {others.map((skill) => (
            <option key={skill.name} value={skill.name}>
              {skill.name} ({skill.candidates})
            </option>
          ))}
        </SelectField>
        <SelectField
          label="Experience"
          value={filters.experience}
          onChange={(event) =>
            onChange({ ...filters, experience: event.target.value as Filters["experience"] })
          }
        >
          <option value="">Any experience</option>
          {Object.entries(EXPERIENCE).map(([key, { label }]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </SelectField>
        <SelectField
          label="Applied for"
          value={filters.job}
          onChange={(event) => onChange({ ...filters, job: event.target.value })}
        >
          <option value="">Any job, or none</option>
          <JobOptions selected={filters.job} />
        </SelectField>
      </div>
      {filters.skills.length > 0 && (
        <ul aria-label="Chosen skills" className="flex flex-wrap gap-2 lg:col-span-2">
          {filters.skills.map((skill) => (
            <li key={skill}>
              <button
                type="button"
                aria-label={`Remove ${skill}`}
                className="bg-chosen hover:bg-badge tap inline-flex items-center gap-2 rounded-full px-4 wrap-anywhere"
                onClick={() =>
                  onChange({ ...filters, skills: filters.skills.filter((name) => name !== skill) })
                }
              >
                {skill}
                <X aria-hidden className="size-4 shrink-0" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
