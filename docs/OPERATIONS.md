# Release operations

The manual December 22 freeze supersedes the original schedule below. The manual invocation accepts an earlier start on the same date in India Standard Time. All other release checks still apply. The Windows jobs run in the signed-in user's session. They call a local release guard using relative script arguments. The operating system stores the executable and working directory locally. The public repository contains no task registration export, local account, machine path or credential. Git authentication stays with the local credential manager. After the freeze, all FIRELINE tasks remain disabled, even if a subsequent release check fails.

| FIRELINE task | Schedule | Authority and repeat behavior |
|---|---|---|
| Fireline-20261222-status | Every two hours through 19:25 | Read-only verification. Replaces its private status record. No commit or push. |
| Fireline-20261222-audit | 20:00 | Disables itself, rebuilds evidence in a disposable clone, checks for drift, runs tests and validates the checkout. No publication. The substantive scorecard is already in [the review](SELF_AUDIT.md). |
| Fireline-20261222-freeze | 22:30 | Disables the project tasks before checking the release. Can publish only the lightweight submission-freeze tag at the verified main revision. Repeating at the same revision is safe. |
| Fireline-20261222-probe and Fireline-20261222-check-local | Expired | One-off workspace checks. Both were disabled and have expired. |
| Earlier remote status, audit and freeze jobs | Disabled | No repository access or duplicate publication. |

A previous status job stopped at a DNS failure before changing the checkout. The original scheduled commit workflow was retired. The current jobs do not stage, commit or push a branch. There are no scheduled paid service calls.

## Release gates

The freeze guard checks the date, branch, clean state, skeleton CSVs and matching remote main. It pulls with rebase, regenerates all prediction files in temporary storage and runs strict verification with tests and the history scan. It checks the revision and remote again before pushing. A failed prerequisite blocks the push. A conflicting local or remote tag stops the run. It never moves an existing tag. The final step confirms the remote tag and refreshes the private submission archive.

A Windows status run failed when the windowless Python launcher was also used for subprocesses. The guard now runs child checks in the pinned interpreter with UTF-8 output and no visible console. A real Task Scheduler rerun passed. The read-only audit was also rehearsed through Task Scheduler, completed its disposable-clone checks and left the checkout clean. Both tasks returned success. The manual freeze cancels the evening audit. Preserve the local pinned environment and private data until the tag has been confirmed.

The freeze invocation itself needs time to complete the checks after its trigger. No development work is allowed during that interval. No subsequent project triggers are required. The task disables itself even when a later validation fails. If Windows never starts the task, disabling and publication cannot be guaranteed.

The guard was tested locally with simulated successful and repeated publication, test failure, dirty state, divergent tag, network failure, changed predictions, wrong branch and early trigger. Only a remote tag check confirms publication.

## Operator checks

Keep the workstation awake, connected and signed in. Check Windows Task Scheduler for the project task results. The local logs stay under scratch. Check the remote after the freeze with `git ls-remote origin refs/heads/main refs/tags/submission-freeze`. Both references should show the same revision. A failed freeze requires manual review. Never force a tag or commit after the cutoff.

The portal is separate. Use the organizer's confirmed format and upload only the requested artifacts.
