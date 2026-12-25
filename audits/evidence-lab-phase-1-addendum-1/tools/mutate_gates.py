"""Run tests/test_ci_gates.py against mutated copies of the workflow (a throwaway copy only).

M: mutations that must be refused (the test fails). E: equivalent forms that must be accepted.
"""
import os, subprocess, sys
from pathlib import Path

repo = Path(sys.argv[1])
wf = repo / ".github/workflows/conformance-run.yml"
orig = wf.read_text(encoding="utf-8")
VEC = '        id: vectors\n        if: ${{ !cancelled() }}\n'
JOB = "  conformance-gate:\n    name: conformance gate (${{ matrix.target }})\n"
KNOWN = '''      - name: "Conformance gate: the reference kernel's known results are unchanged"
        id: known
        if: ${{ !cancelled() }}
        working-directory: harness-src
        shell: bash
        run: |
          read -ra known <<< "$BASELINE"
          python -m pytest "${known[@]}" -q -p no:cacheprovider

'''
WIRING = '''      - name: "Conformance gate: the two gates are wired as documented"
        id: wiring
        if: ${{ !cancelled() }}
        working-directory: harness-src
        shell: bash
        run: python -m pytest tests/test_ci_gates.py -q -p no:cacheprovider

'''
VRUN = 'run: python tools/evidence_status.py gate "$RUNNER_TEMP/evidence" --fail-on vectors\n'
RRUN = '        run: python tools/evidence_status.py gate "$RUNNER_TEMP/evidence" --fail-on "$FAIL_ON"\n'
IFILES = "python -m pytest tests/test_harness.py tests/test_outcomes.py tests/test_evidence_status.py -q"
IDESEL = '            "${known[@]/#/--deselect=}" 2>&1 | tee "$RUNNER_TEMP/run/instrument.log"\n'
B1 = "    tests/test_harness.py::test_reference_kernel_on_the_property_checks\n"
B3 = "    tests/test_outcomes.py::test_the_bundle_verdict_carries_the_outcome_readings\n"
KRUN = '          python -m pytest "${known[@]}" -q -p no:cacheprovider\n'
for needle in (VEC, JOB, KNOWN, WIRING, VRUN, RRUN, IFILES, IDESEL, B1, B3, KRUN,
               "  pull_request:\n  push:\n", IDESEL + "          code=${PIPESTATUS[0]}\n", "      FAIL_ON: ${{ inputs.fail_on || 'experiment' }}\n"):
    assert orig.count(needle) == 1, needle
M = {
    "M1 pull_request removed": orig.replace("  pull_request:\n  push:\n", "  push:\n"),
    "M2 pull_request paths-ignore": orig.replace("  pull_request:\n  push:\n", '  pull_request:\n    paths-ignore: ["kernel/**"]\n  push:\n'),
    "M3 pull_request branches": orig.replace("  pull_request:\n  push:\n", "  pull_request:\n    branches: [feat/neutral-harness]\n  push:\n"),
    "M4 pull_request types": orig.replace("  pull_request:\n  push:\n", "  pull_request:\n    types: [opened]\n  push:\n"),
    "M5 vectors step continue-on-error": orig.replace(VEC, VEC + "        continue-on-error: true\n"),
    "M6 gate job continue-on-error": orig.replace(JOB, JOB + "    continue-on-error: true\n"),
    "M7 vectors step skipped on PRs": orig.replace(VEC, "        id: vectors\n        if: github.event_name != 'pull_request'\n"),
    "M8 vectors step swallows its code": orig.replace(VRUN, VRUN.rstrip("\n") + " || true\n"),
    "M9 gate matrix differs": orig.replace("      matrix:\n        target: [reference]\n    steps:\n      - name: Check out the harness\n        uses: actions/checkout@v4\n        with:\n          repository: skiredj-prog/reg-conformance\n          ref: ${{ inputs.harness_ref || github.event.pull_request.head.sha || github.sha }}\n          path: harness-src\n\n      - uses: actions/setup-python@v5\n        with:\n          python-version: \"3.12\"\n\n      - name: Fetch",
                                          "      matrix:\n        target: [reference, other]\n    steps:\n      - name: Check out the harness\n        uses: actions/checkout@v4\n        with:\n          repository: skiredj-prog/reg-conformance\n          ref: ${{ inputs.harness_ref || github.event.pull_request.head.sha || github.sha }}\n          path: harness-src\n\n      - uses: actions/setup-python@v5\n        with:\n          python-version: \"3.12\"\n\n      - name: Fetch"),
    "M10 instrument asserts the subject's results": orig.replace(IDESEL, '            2>&1 | tee "$RUNNER_TEMP/run/instrument.log"\n'),
    "M11 instrument runs the wiring": orig.replace(IFILES, IFILES.replace(" -q", " tests/test_ci_gates.py -q")),
    "M12 known results step removed": orig.replace(KNOWN, ""),
    "M13 wiring step removed": orig.replace(WIRING, ""),
    "M14 gate follows fail_on": orig.replace(VRUN, 'run: python tools/evidence_status.py gate "$RUNNER_TEMP/evidence" --fail-on "$FAIL_ON"\n'),
    "M15 upload only on success": orig.replace("      - uses: actions/upload-artifact@v4\n        if: always()\n", "      - uses: actions/upload-artifact@v4\n        if: success()\n"),
    "M16 upload tolerates no files": orig.replace("if-no-files-found: error", "if-no-files-found: warn"),
    "M17 gate job only on success": orig.replace(JOB + "    needs: run\n    if: always()\n", JOB + "    needs: run\n    if: success()\n"),
    "M18 download another name": orig.replace("        uses: actions/download-artifact@v4\n        with:\n          name: reg-evidence-${{ matrix.target }}\n",
                                              "        uses: actions/download-artifact@v4\n        with:\n          name: reg-evidence-${{ matrix.target }}-old\n"),
    "M19 run job continue-on-error": orig.replace("  run:\n    runs-on: ubuntu-24.04\n", "  run:\n    runs-on: ubuntu-24.04\n    continue-on-error: true\n"),
    "M20 known step skipped on PRs": orig.replace('        id: known\n        if: ${{ !cancelled() }}\n', "        id: known\n        if: github.event_name == 'push'\n"),
    "M21 research gate step dropped": orig.replace(RRUN, '        run: echo skipped\n'),
    # From the verification of 30 November (gate semantics, GS-2), adapted to the list.
    "M22 BASELINE names another test": orig.replace(B1, "    tests/test_harness.py::test_empty_port_passes_nothing\n"),
    "M23 BASELINE overridden on the known step": orig.replace('        id: known\n        if: ${{ !cancelled() }}\n', '        id: known\n        if: ${{ !cancelled() }}\n        env:\n          BASELINE: tests/test_harness.py::test_empty_port_passes_nothing\n'),
    "M24 a test file dropped from the instrument": orig.replace(IFILES, IFILES.replace(" tests/test_evidence_status.py", "")),
    "M25 instrument code read from tee": orig.replace(IDESEL + "          code=${PIPESTATUS[0]}\n", IDESEL + "          code=${PIPESTATUS[1]}\n"),
    "M26 instrument code forced to 0": orig.replace('          echo "code=$code" >> "$GITHUB_OUTPUT"\n          exit 0\n\n      - name: Run\n', '          echo "code=0" >> "$GITHUB_OUTPUT"\n          exit 0\n\n      - name: Run\n'),
    "M27 instrument filters tests with -k": orig.replace(IFILES, IFILES + ' -k "not inconclusive"'),
    "M28 research gate swallows its code": orig.replace(RRUN, RRUN.rstrip("\n") + " || true\n"),
    "M29 FAIL_ON hard-coded": orig.replace("      FAIL_ON: ${{ inputs.fail_on || 'experiment' }}\n", "      FAIL_ON: experiment\n"),
    "M30 vectors step under another shell": orig.replace(VEC + "        working-directory: harness-src\n        shell: bash\n", VEC + "        working-directory: harness-src\n        shell: \"bash -c true {0}\"\n"),
    # New with the list of known results.
    "M31 a known result dropped from BASELINE": orig.replace(B3, ""),
    "M32 instrument leaves out the first known result only": orig.replace(IDESEL, '            --deselect "${known[0]}" 2>&1 | tee "$RUNNER_TEMP/run/instrument.log"\n'),
    "M33 known step runs the first known result only": orig.replace(KRUN, '          python -m pytest "${known[0]}" -q -p no:cacheprovider\n'),
    "M34 known step swallows its code": orig.replace(KRUN, KRUN.rstrip("\n") + " || true\n"),
    "M35 workflow env adds PYTEST_ADDOPTS": orig.replace("env:\n  # The reference kernel's known results", "env:\n  PYTEST_ADDOPTS: --co\n  # The reference kernel's known results"),
    "E1 if: ${{ always() }}": orig.replace(JOB + "    needs: run\n    if: always()\n", JOB + "    needs: run\n    if: ${{ always() }}\n"),
    "E2 needs: [run]": orig.replace(JOB + "    needs: run\n    if: always()\n", JOB + "    needs: [run]\n    if: always()\n"),
    "E3 a step after the summary": orig.rstrip("\n") + "\n\n      - name: Done\n        if: ${{ !cancelled() }}\n        run: echo done\n",
    "E4 instrument command on one line": orig.replace(" -q \\\n" + IDESEL, " -q " + IDESEL.lstrip()),
}
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
bad = 0
try:
    for name, text in M.items():
        assert text != orig, name
        wf.write_text(text, encoding="utf-8")
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_ci_gates.py"],
                           cwd=repo, capture_output=True, text=True, env=env)
        last = [l for l in r.stdout.splitlines() if l.strip()][-1]
        want = "PASSES" if name.startswith("E") else "FAILS"
        got = "PASSES" if r.returncode == 0 else "FAILS"
        bad += want != got
        print(f"{'ok ' if want == got else 'BAD'} {name:52s} -> {got} ({last})")
finally:
    wf.write_text(orig, encoding="utf-8")
print("unexpected:", bad)
