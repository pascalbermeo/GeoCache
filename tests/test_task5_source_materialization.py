"""CPU-only checks of source selection; no scheduler or measurement body runs."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "scripts/pace/task5"
REFERENCE = "e491aaf5a466e613f0843c33d5b276bd1029dbb8"
WRAPPERS = sorted(path for path in SCRIPTS.glob("*.sbatch")
                  if "# BEGIN TASK5 SOURCE RESOLUTION" in path.read_text())


def section(text, name):
    return text.split("# BEGIN TASK5 SOURCE " + name + "\n", 1)[1].split(
        "# END TASK5 SOURCE " + name, 1)[0]


def blobs(path):
    return {name: sha for sha, name in re.findall(
        r"^    '([0-9a-f]{40}) ([^']+)'$", section(path.read_text(), "RESOLUTION"), re.M)}


def blob_hash(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


class SourceMaterializationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "code"
        self.repo.mkdir()
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_AUTHOR_NAME="Synthetic test", GIT_COMMITTER_NAME="Synthetic test",
                        GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_EMAIL="test@example.invalid")
        self.expected = {name: (REPO / name).read_bytes()
                         for wrapper in WRAPPERS for name in blobs(wrapper)}
        self.git("init", "-q")
        for name, data in self.expected.items():
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.git("add", ".")
        self.commit()
        self.initial = self.git("rev-parse", "HEAD").stdout.strip()
        self.counter = 0

    def git(self, *args, check=True):
        return subprocess.run(["git", "-c", "commit.gpgsign=false", "-c",
                               "core.hooksPath=" + os.devnull, "-C", str(self.repo), *args],
                              env=self.env, text=True, capture_output=True, check=check)

    def commit(self):
        self.git("commit", "-q", "-m", "Synthetic source fixture")

    def run_sections(self, wrapper, reference=REFERENCE, after_resolution="", receipt_twice=False):
        self.counter += 1
        output = self.root / ("output-" + str(self.counter))
        text = wrapper.read_text()
        script = ('set -euo pipefail\nGEO_T5_ROOT="$1"\nGEO_T5_OUT="$2"\nGEO_T5_BASE="$3"\n'
                  + section(text, "RESOLUTION") + section(text, "RECEIPT")
                  + after_resolution + '\nmkdir "$GEO_T5_OUT"\ngeocache_task5_source_receipt\n')
        if receipt_twice:
            script += "geocache_task5_source_receipt\n"
        script += '''for GEO_T5_SOURCE_ITEM in "${GEO_T5_SOURCE_BLOBS[@]}"; do
    GEO_T5_SOURCE_PATH="${GEO_T5_SOURCE_ITEM#* }"
    mkdir -p "$GEO_T5_OUT/extracted/$(dirname "$GEO_T5_SOURCE_PATH")"
    git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:$GEO_T5_SOURCE_PATH" > "$GEO_T5_OUT/extracted/$GEO_T5_SOURCE_PATH"
done
'''
        result = subprocess.run(["bash", "-c", script, "source-test", str(self.root),
                                 str(output), reference], env=self.env, text=True, capture_output=True)
        return result, output

    def assert_success(self, wrapper, result, output, materialization, reference=REFERENCE):
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads((output / "source-materialization.json").read_text())
        self.assertEqual(receipt, {"content_reference_commit": reference,
                         "materialization_commit": materialization,
                         "source_content_equivalent": True,
                         "expected_git_blob_sha1": blobs(wrapper)})
        for name in blobs(wrapper):
            self.assertEqual((output / "extracted" / name).read_bytes(), self.expected[name])

    def test_all_wrappers_cover_exact_inputs_and_parse(self):
        self.assertEqual(len(WRAPPERS), 11)
        self.assertEqual(len(self.expected), 14)
        for wrapper in WRAPPERS:
            with self.subTest(wrapper=wrapper.name):
                text = wrapper.read_text()
                self.assertIn("GEO_T5_BASE=" + REFERENCE, text)
                inputs = set(re.findall(r'\$GEO_T5_BASE:([^"$]+)', text))
                if "$GEO_T5_BASE:$file" in text:
                    inputs.update(re.search(r"^for file in (.+); do$", text, re.M).group(1).split())
                self.assertEqual(set(blobs(wrapper)), inputs)
                for name, sha in blobs(wrapper).items():
                    self.assertEqual(blob_hash(self.expected[name]), sha)
                self.assertIn('mkdir "$GEO_T5_OUT"\ngeocache_task5_source_receipt\n', text)
                subprocess.run(["bash", "-n", str(wrapper)], check=True, capture_output=True)

    def test_missing_original_object_uses_verified_head_for_all_wrappers(self):
        self.assertNotEqual(self.git("cat-file", "-e", REFERENCE + "^{commit}", check=False).returncode, 0)
        for wrapper in WRAPPERS:
            with self.subTest(wrapper=wrapper.name):
                result, output = self.run_sections(wrapper)
                self.assert_success(wrapper, result, output, self.initial)

    def test_changed_required_blob_is_rejected_for_all_wrappers(self):
        for wrapper in WRAPPERS:
            with self.subTest(wrapper=wrapper.name):
                name = next(iter(blobs(wrapper)))
                (self.repo / name).write_bytes(self.expected[name] + b"changed\n")
                self.git("add", name)
                self.commit()
                result, output = self.run_sections(wrapper)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("source blob differs or is missing", result.stderr)
                self.assertFalse(output.exists())
                self.git("checkout", self.initial, "--", name)
                self.commit()

    def test_missing_required_blob_is_rejected_for_all_wrappers(self):
        for wrapper in WRAPPERS:
            with self.subTest(wrapper=wrapper.name):
                name = next(iter(blobs(wrapper)))
                self.git("rm", "-q", name)
                self.commit()
                result, output = self.run_sections(wrapper)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(output.exists())
                self.git("checkout", self.initial, "--", name)
                self.commit()

    def test_unrelated_commit_and_dirty_worktree_do_not_change_extracted_bytes(self):
        (self.repo / "unrelated.txt").write_text("unrelated\n")
        self.git("add", "unrelated.txt")
        self.commit()
        current = self.git("rev-parse", "HEAD").stdout.strip()
        for name in self.expected:
            (self.repo / name).write_bytes(b"dirty working copy must never execute\n")
        for wrapper in WRAPPERS:
            with self.subTest(wrapper=wrapper.name):
                result, output = self.run_sections(wrapper)
                self.assert_success(wrapper, result, output, current)

    def test_available_reference_is_preferred_over_changed_head(self):
        for name in self.expected:
            (self.repo / name).write_bytes(b"different committed version\n")
        self.git("add", ".")
        self.commit()
        for wrapper in WRAPPERS:
            with self.subTest(wrapper=wrapper.name):
                result, output = self.run_sections(wrapper, reference=self.initial)
                self.assert_success(wrapper, result, output, self.initial, self.initial)

    def test_available_but_mismatched_reference_does_not_fall_back(self):
        wrapper = WRAPPERS[0]
        name = next(iter(blobs(wrapper)))
        (self.repo / name).write_bytes(b"different committed version\n")
        self.git("add", name)
        self.commit()
        wrong = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("checkout", self.initial, "--", name)
        self.commit()
        result, output = self.run_sections(wrapper, reference=wrong)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())

    def test_head_move_after_resolution_uses_captured_immutable_commit(self):
        after = '''git -C "$GEO_T5_ROOT/code" -c commit.gpgsign=false -c core.hooksPath=/dev/null commit -q --allow-empty -m moved
'''
        wrapper = WRAPPERS[0]
        result, output = self.run_sections(wrapper, after_resolution=after)
        self.assertNotEqual(self.git("rev-parse", "HEAD").stdout.strip(), self.initial)
        self.assert_success(wrapper, result, output, self.initial)

    def test_receipt_cannot_overwrite_existing_file(self):
        result, output = self.run_sections(WRAPPERS[0], receipt_twice=True)
        self.assertNotEqual(result.returncode, 0)
        receipt = json.loads((output / "source-materialization.json").read_text())
        self.assertEqual(receipt["materialization_commit"], self.initial)
        self.assertFalse((output / "extracted").exists())


if __name__ == "__main__":
    unittest.main()
