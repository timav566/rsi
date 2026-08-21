# Deferred GCP setup

No GCP resources are needed for the bootstrap. If local artifacts become hard to
manage, the smallest useful GCP footprint is:

1. one dedicated project with billing budgets and alerts;
2. one regional Cloud Storage bucket with object versioning and lifecycle rules;
3. Artifact Registry only if Modal images are no longer sufficient;
4. Secret Manager only for services that actually run in GCP.

Cloud Run, GKE, Pub/Sub, and Cloud SQL are intentionally excluded from the first
phase. The local executor and run directory should remain the reference
implementation even after a cloud adapter is added.

