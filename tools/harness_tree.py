"""Print a harness commit and the source tree its files give, for runs without git.

    python tools/harness_tree.py [REVISION]

Exports REVISION (default HEAD) with `git archive` into a temporary directory
and applies `runner.harness_source_tree_sha256` to the export. The result
depends on the commit alone, not on the working tree. The two printed values
are what `--harness-revision` and `--harness-source-tree-sha256` take where
the harness runs without git (L-CF6-01). The harness then records that
revision, as declared and unverified, only if its own files give the same
tree. Running this tool on the recorded revision and comparing with the
report's source_tree_sha256 is the verification the harness cannot make.

Exit 0 with two lines `revision <sha>` and `source_tree_sha256 <hex>`;
exit 2 when git cannot export the revision.
"""
import io
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from runner import harness_source_tree_sha256  # noqa: E402


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ref = argv[0] if argv else "HEAD"
    try:
        revision = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--verify", f"{ref}^{{commit}}"],
            text=True, stderr=subprocess.DEVNULL).strip()
        archive = subprocess.check_output(
            ["git", "-C", str(ROOT), "archive", "--format=tar", revision],
            stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        print(f"cannot export {ref} with git", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            # Only plain files and directories with relative paths inside the
            # export: a link could point the hash at files outside the commit.
            # Checked here rather than left to filter="data", which Python
            # before 3.11.4 lacks.
            for m in tar.getmembers():
                parts = Path(m.name).parts
                if not (m.isfile() or m.isdir()) or Path(m.name).is_absolute() or ".." in parts:
                    print(f"refusing {ref}: archive member {m.name!r} is not a plain file "
                          "or directory inside the export", file=sys.stderr)
                    return 2
            try:
                tar.extractall(tmp, filter="data")
            except TypeError:  # Python before 3.11.4: the check above stands alone
                tar.extractall(tmp)
        tree = harness_source_tree_sha256(tmp)
    print(f"revision {revision}")
    print(f"source_tree_sha256 {tree}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
