import { APPLICATIONS_CONTRACT_IS_ASSUMED } from "../api/applications";

export function AssumedContractNotice() {
  if (!APPLICATIONS_CONTRACT_IS_ASSUMED) return null;
  return (
    <p className="notice small">
      The applications endpoints are not in the backend yet. This screen calls the contract assumed in{" "}
      <code>frontend/src/api/applications.ts</code>; until the backend implements it you will see{" "}
      <code>404 NOT_FOUND "Route not found"</code>.
    </p>
  );
}
