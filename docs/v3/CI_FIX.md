# Clean-checkout regression correction

The GitHub run for commit 0876671 reported 125 passing tests, one skipped test and one failure in `test_all_research_views[False]`. The test unconditionally clicked the developer evaluation explanation button. That button is correctly absent when no saved evaluation exists. Private evaluation artifacts in the development workspace masked this assumption during the earlier local runs.

The failure was reproduced in a clean archive of the published commit without private data. The general page-navigation test remains intact. Evaluation-dialog coverage now uses an explicit synthetic evaluation in a temporary directory, checks that the sample result appears and opens the dialog. A paired test verifies the fresh-installation case without evaluation data. No production UI logic or model behavior changed, and no failing check was skipped.

The GitHub matrix now uses `fail-fast: false` so Ubuntu and Windows finish independently. Failures still fail the workflow; the change only prevents one job from cancelling the other.

The full corrected suite passed in the clean checkout: **128 passed, one existing skip**. GitHub-hosted results must also pass before merging. No paid market data or credentials are needed for these tests.
