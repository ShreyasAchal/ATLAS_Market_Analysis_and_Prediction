# Operate ATLAS from the browser

This change adds administrator-only refresh buttons and private, recoverable data
releases. The existing public research snapshot remains the default. It does not
change the selected model, features, interpretation rules or website design.

## 1. Deploy the reviewed code

Merge the cloud-operations pull request after its Ubuntu and Windows checks pass.
Community Cloud redeploys the configured `main` branch. Keep
`ATLAS_RESEARCH_SNAPSHOT = "1"` while setting up and checking private storage.
The API keys already entered in Streamlit Secrets should remain there.

## 2. Create two Supabase Auth users

Open https://supabase.com/dashboard/project/vpsmoxtpcnfsmotiqjny/auth/users .
Use **Add user → Create new user** (the wording can vary).

1. Create your administrator account with an email you control and a strong password.
   Use the option to confirm the user directly, rather than sending an invitation.
2. Create a separate account for the app's reader, with a different email/alias you
   control and a different password. Confirm this user directly too.
3. Copy both **User UID** values. Label which is administrator and which is reader.
   These IDs can be supplied to the implementation assistant to assign access.
   Do not send either password or any API secret in chat.

These are application accounts, separate from your Supabase dashboard login.
The administrator password is entered only in ATLAS's Developer mode sign-in.
The reader password goes only in Streamlit Secrets. The app must not be configured
with the administrator's password or a Supabase service-role key.

The database migration has already created `atlas_cloud_access`,
`atlas_cloud_releases`, `atlas_cloud_head` and private Storage policies. Membership
starts empty. The project owner assigns the two user IDs, for example in SQL Editor:

```sql
-- Replace with the two DIFFERENT Auth user UUIDs. Do not run placeholders.
insert into public.atlas_cloud_access(user_id,access_role) values
  ('ADMIN_USER_UUID','admin'),
  ('READER_USER_UUID','reader');
```

Regular authenticated users cannot join this table or change their own role.
To revoke access, the project owner removes that user's membership row.

## 3. Complete Streamlit Secrets

Open the deployed app → **Manage app → Settings → Secrets**. Keep the FinzData and
Groq entries already saved. Add these top-level TOML entries:

```toml
ATLAS_CLOUD_ENABLED = "1"
ATLAS_RESEARCH_SNAPSHOT = "1"
ATLAS_SUPABASE_URL = "https://vpsmoxtpcnfsmotiqjny.supabase.co"
ATLAS_SUPABASE_PUBLISHABLE_KEY = "COPY_YOUR_SUPABASE_PUBLISHABLE_KEY"
ATLAS_CLOUD_READER_EMAIL = "YOUR_READER_ACCOUNT_EMAIL"
ATLAS_CLOUD_READER_PASSWORD = "YOUR_READER_ACCOUNT_PASSWORD"
```

Copy the publishable key from the Supabase project's API Keys settings. A legacy
anon key is also supported. Do not use the service-role/secret key. Do not duplicate
an existing TOML setting: change its value instead. Save and allow the app to restart.

The database-URL credentials used by the command-line pipeline are not required for
this browser flow. Existing database roles remain unchanged. This flow stores
version metadata in Postgres and data/history/model files inside private Storage.

## 4. Upload the private setup bundle once

1. Open ATLAS, click **Start analysing → Developer mode**.
2. Sign in with the approved administrator email and password.
3. Open **Developer mode → Research operations**.
4. Choose the supplied `ATLAS_private_cloud_setup.zip` in **Private setup bundle**.
5. Click **Validate and save private bundle**. Keep the tab open until completion.
6. Click **Check saved release and reader access**.
7. Enable **Preview saved cloud data in this session** and inspect the pages.

Keep this ZIP private. It contains the paid CL archive and the approved fitted
model, not API keys. Do not upload it to public GitHub. The application rejects
unapproved paths, modified model bytes, altered historical reference files,
duplicate archive entries and invalid checksums before loading a model.

The setup bundle preserves the existing historical data and model. It does not
claim that the latest sessions are ready. The local restoration test returned
`waiting_for_updated_data` because required final recent prices/features were
unavailable. A model artifact alone cannot produce a valid current forecast.

## 5. Refresh and generate results

Use the buttons under Research operations:

| Button | What it does |
|---|---|
| Refresh fundamentals | Retrieves EIA observations, calculates seasonal comparisons and optionally requests Groq commentary. |
| Refresh weekly news | Updates weekly articles and optional AI interpretation; does not edit curated annual/monthly context. |
| Refresh display charts | Fetches one year of daily display prices, recent hourly bars where available and related quotes. Display prices remain separate from model inputs. |
| Update market data | Fetches a bounded CL update with a 14-day revision overlap, merges it into the existing archive and rebuilds features. Preserves older dates and provider finality labels. |
| Generate forecast | Uses the approved fitted artifact only. Missing final bars, features, expiry/session coverage or model files stop issuance and retain the dated last forecast. |
| Score completed forecasts | Scores eligible forecasts only after their target closes, using final same-contract prices. |

For market refreshes use **Update market data → Generate forecast**. If an archive
is more than two months behind, repeat the update until caught up. Refresh display
charts separately. No action downloads all 139 markets or runs model training.
Live provider entitlements, publication windows, finality and news-use permissions
are still enforced; saving a key does not prove access to current data.

An administrator starts each operation explicitly. Keep the browser tab open.
These are synchronous, bounded jobs, not a scheduled background worker. Model
retraining and reference-register extensions remain separate reviewed changes.
The initial model's actual refit date is preserved in new forecasts; the app does
not imply it was refitted each month.

## 6. Show the saved cloud release to visitors

Once the private preview is satisfactory, change only this Streamlit secret:

```toml
ATLAS_RESEARCH_SNAPSHOT = "0"
```

Visitors receive the latest saved release through server-side reader credentials.
They cannot run refreshes or download the raw archive/model through the dashboard.
New releases become visible within about one minute on the next page interaction.
If storage is unavailable, the last restored data or the dated demo snapshot is
shown with a warning. Switch the flag back to `"1"` to return to the demo.

## Persistence, safety and limitations

- Each successful operation uploads an immutable private ZIP, verifies its bytes
  by downloading it, then atomically advances a database pointer. Concurrent
  updates use compare-and-swap; a stale update cannot silently replace newer data.
- Failed operations do not replace the current release. A failure after uploading
  may leave an unreferenced private object; it is not shown as current.
- Releases contain allowlisted data, forecast/outcome records and AI diagnostics.
  Local SQLite caches are reconstructed from checked records after a restart.
  Secrets, arbitrary Python, curated context and unknown models cannot be imported.
- Successful releases retain AI budget/rate records. If a run fails before saving,
  an already-used provider call may not appear in the next restored local counter;
  provider-side quotas remain authoritative. Avoid repeated blind retries.
- Full releases are approximately 5 MB initially and grow with history. Retaining
  every update consumes the free Storage quota. Monitor usage and archive older
  non-current releases before removing them through the project-owner dashboard.
  No automatic deletion or paid upgrade is enabled.
- The backend reader account has read-only access to private releases; its password
  must remain secret. No public bucket or anonymous read policy was created.
- Runtime refreshes do not weaken EIA evidence checks, OilPrice permission checks,
  final-price gates or research-performance disclosures.
- Confirm provider display/licensing terms before exposing additional paid data.

## Validation record

Local regression suite: 146 passed, 1 skipped, including the reference/usage
persistence changes. Hosted CI results are recorded in the pull request.
Checks include upload allowlists/checksums, record restoration/idempotence,
incremental revisions, failed-operation preservation, reader/admin separation,
concurrent publication and cloud-login isolation from the local password flow.

Supabase: RLS enabled on all three new tables; a rollback-only database test
confirmed administrator insert, reader read-only access, nonmember exclusion and
no anonymous table access. Security advisors returned no findings after migration.
Existing `atlas_v3.records` permissions were not modified.

The existing private archive/model was packed and restored locally. The approved
artifact hash and refit date were verified; the forecast path did not retrain.
Live Streamlit-to-Supabase Auth/upload/download and FinzData/Groq refresh testing
remain pending the two Auth accounts and the additional Streamlit secrets.

References for the integration: Supabase Auth API
https://github.com/supabase/auth ; private Storage API
https://supabase.com/docs/reference/self-hosting-storage/retrieve-an-object ;
Streamlit secrets management
https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management .
