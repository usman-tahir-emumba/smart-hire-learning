import { useState, type FormEvent, type ReactNode } from "react";
import type { JobFields } from "../api/jobs";
import { EMPLOYMENT_TYPES, type HiringStageInput, type Job } from "../api/types";
import { humanize, integerOrRawText, skillsFromText } from "../formValues";
import { Field } from "./Field";

export interface JobFormValues {
  title: string;
  description: string;
  employmentType: string;
  requiredSkills: string;
  minExperience: string;
  maxApplications: string;
}

export function jobFormValuesFrom(job?: Job): JobFormValues {
  return {
    title: job?.title ?? "",
    description: job?.description ?? "",
    employmentType: job?.employmentType ?? "full_time",
    requiredSkills: job?.requiredSkills.join(", ") ?? "",
    minExperience: job ? String(job.minExperience) : "",
    maxApplications: job?.maxApplications != null ? String(job.maxApplications) : "",
  };
}

export function jobFieldsFrom(values: JobFormValues): JobFields {
  return {
    title: values.title,
    description: values.description,
    employmentType: values.employmentType as JobFields["employmentType"],
    requiredSkills: skillsFromText(values.requiredSkills),
    minExperience: integerOrRawText(values.minExperience) ?? 0,
    maxApplications: integerOrRawText(values.maxApplications) ?? null,
  };
}

export function JobForm({
  initialValues,
  error,
  submitLabel,
  onSubmit,
  children,
}: {
  initialValues: JobFormValues;
  error: unknown;
  submitLabel: string;
  onSubmit: (values: JobFormValues) => void | Promise<void>;
  children?: ReactNode;
}) {
  const [values, setValues] = useState(initialValues);
  const update = (key: keyof JobFormValues) => (event: { target: { value: string } }) =>
    setValues((current) => ({ ...current, [key]: event.target.value }));

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void onSubmit(values);
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <Field label="Title" field="title" error={error}>
        <input value={values.title} onChange={update("title")} placeholder="Senior Backend Engineer" />
      </Field>
      <Field label="Description" field="description" error={error}>
        <textarea rows={5} value={values.description} onChange={update("description")} />
      </Field>
      <div className="grid-3">
        <Field label="Employment type" field="employmentType" error={error}>
          <select value={values.employmentType} onChange={update("employmentType")}>
            {EMPLOYMENT_TYPES.map((type) => (
              <option key={type} value={type}>
                {humanize(type)}
              </option>
            ))}
            <option value="freelance">freelance (invalid, for testing)</option>
          </select>
        </Field>
        <Field label="Min. experience (years)" field="minExperience" error={error}>
          <input value={values.minExperience} onChange={update("minExperience")} placeholder="0" />
        </Field>
        <Field label="Max applications" field="maxApplications" error={error} hint="Empty = unlimited">
          <input value={values.maxApplications} onChange={update("maxApplications")} />
        </Field>
      </div>
      <Field label="Required skills" field="requiredSkills" error={error} hint="Comma separated">
        <input value={values.requiredSkills} onChange={update("requiredSkills")} placeholder="Python, FastAPI" />
      </Field>
      {children}
      <button type="submit">{submitLabel}</button>
    </form>
  );
}

export function HiringStagesEditor({
  stages,
  onChange,
}: {
  stages: HiringStageInput[];
  onChange: (stages: HiringStageInput[]) => void;
}) {
  function replaceAt(index: number, stage: HiringStageInput) {
    onChange(stages.map((existing, position) => (position === index ? stage : existing)));
  }
  function move(index: number, offset: number) {
    const target = index + offset;
    if (target < 0 || target >= stages.length) return;
    const reordered = [...stages];
    [reordered[index], reordered[target]] = [reordered[target], reordered[index]];
    onChange(reordered);
  }
  return (
    <div className="stage-editor">
      {stages.map((stage, index) => (
        <div className="stage-row" key={index}>
          <span className="pipeline-index">{index + 1}</span>
          <input value={stage.name} onChange={(event) => replaceAt(index, { ...stage, name: event.target.value })} />
          <label className="inline">
            <input
              type="checkbox"
              checked={stage.isInterviewStage}
              onChange={(event) => replaceAt(index, { ...stage, isInterviewStage: event.target.checked })}
            />
            interview
          </label>
          <button type="button" className="secondary icon" onClick={() => move(index, -1)} title="Move up">
            ↑
          </button>
          <button type="button" className="secondary icon" onClick={() => move(index, 1)} title="Move down">
            ↓
          </button>
          <button
            type="button"
            className="secondary icon"
            onClick={() => onChange(stages.filter((_, position) => position !== index))}
            title="Remove"
          >
            ✕
          </button>
        </div>
      ))}
      <button
        type="button"
        className="secondary"
        onClick={() => onChange([...stages, { name: "", isInterviewStage: false }])}
      >
        + Add stage
      </button>
    </div>
  );
}

export const DEFAULT_STAGE_SUGGESTION: HiringStageInput[] = [
  { name: "Applied", isInterviewStage: false },
  { name: "Screening", isInterviewStage: false },
  { name: "Technical Interview", isInterviewStage: true },
  { name: "Offer", isInterviewStage: false },
];
