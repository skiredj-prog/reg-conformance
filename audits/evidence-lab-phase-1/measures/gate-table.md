| Case | experiment / scientific result | Before (e44c7d5) | After, fail_on experiment (default) | vectors | all |
|---|---|---|---|---|---|
| reference kernel, --probes --checks (this branch's command) | COMPLETED / FAIL_OBSERVED | green, bundle uploaded | green, bundle uploaded | green, bundle uploaded | red, bundle uploaded |
| reference kernel, --probes (the command at e44c7d5) | COMPLETED / NO_FAIL_OBSERVED | green, bundle uploaded | green, bundle uploaded | green, bundle uploaded | green, bundle uploaded |
| a REG vector FAIL (C1 set to FAIL in the --probes report: a test double) | COMPLETED / FAIL_OBSERVED | red, bundle uploaded | green, bundle uploaded | red, bundle uploaded | red, bundle uploaded |
| a REG vector INCONCLUSIVE (C1, same test double) | COMPLETED / INCONCLUSIVE_OBSERVED | red, bundle uploaded | green, bundle uploaded | red, bundle uploaded | red, bundle uploaded |
| the harness crashes: no report, exit code 1 | FAILED / NO_RESULT | red, nothing uploaded (the bundle step fails without a report) | red, bundle uploaded | red, bundle uploaded | red, bundle uploaded |
| the instrument fails its own check | FAILED / NO_RESULT | red, nothing uploaded (the job stops at the instrument check) | red, bundle uploaded | red, bundle uploaded | red, bundle uploaded |
