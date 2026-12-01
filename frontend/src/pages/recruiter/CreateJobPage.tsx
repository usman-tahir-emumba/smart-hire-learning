import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { jobsApi } from "../../api/jobs";
import type { HiringStageInput } from "../../api/types";
import { ErrorPanel, FieldMessages } from "../../components/ErrorPanel";
import {
  DEFAULT_STAGE_SUGGESTION,
  HiringStagesEditor,
  JobForm,
  jobFieldsFrom,
  jobFormValuesFrom,
  type JobFormValues,
} from "../../components/JobForm";
import { useNotifications } from "../../notifications/NotificationContext";

export function CreateJobPage() {
  const navigate = useNavigate();
  const { notify } = useNotifications();
  const [error, setError] = useState<unknown>(null);
  const [useCustomStages, setUseCustomStages] = useState(false);
  const [stages, setStages] = useState<HiringStageInput[]>(DEFAULT_STAGE_SUGGESTION);

  async function handleSubmit(values: JobFormValues) {
    setError(null);
    try {
      const job = await jobsApi.create({
        ...jobFieldsFrom(values),
        hiringStages: useCustomStages ? stages : undefined,
      });
      notify("success", "Job created as draft", job.title);
      navigate(`/recruiter/jobs/${job.id}`);
    } catch (failure) {
      setError(failure);
    }
  }

  return (
    <div className="narrow-wide">
      <h1>Post a job</h1>
      <div className="card">
        <JobForm initialValues={jobFormValuesFrom()} error={error} submitLabel="Create draft job" onSubmit={handleSubmit}>
          <fieldset>
            <legend>Hiring stages</legend>
            <label className="inline">
              <input
                type="checkbox"
                checked={useCustomStages}
                onChange={(event) => setUseCustomStages(event.target.checked)}
              />
              Send custom stages (unchecked = omit <code>hiringStages</code> and let the backend apply its defaults)
            </label>
            {useCustomStages && <HiringStagesEditor stages={stages} onChange={setStages} />}
            <FieldMessages error={error} field="hiringStages" />
          </fieldset>
          <ErrorPanel error={error} title="Job creation failed" />
        </JobForm>
      </div>
    </div>
  );
}
