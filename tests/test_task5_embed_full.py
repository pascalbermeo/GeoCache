"""Full embedding workflow tests with fixture images and a fake CUDA/model interface.

These tests check identity, ordering, persistence and timing boundaries. They do
not execute G3, Torch, CUDA, Slurm or benchmark the production datasets.
"""
import ast
from collections import Counter
from contextlib import nullcontext, redirect_stdout
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

try:
    import numpy as np
    from PIL import Image
except ImportError:
    raise unittest.SkipTest("Full embedding fixtures require NumPy and Pillow")


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/pace/task5/task5_embed_full.sbatch"


class FakeTensor:
    def __init__(self, values):
        self.values = np.asarray(values, dtype=np.float32)

    def reshape(self, *shape):
        return self

    def to(self, device):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return self.values

    def add_(self, value):
        self.values += value
        return self


class FakeCuda:
    def __init__(self):
        self.events = []

    def synchronize(self):
        self.events.append("sync")

    def empty_cache(self):
        self.events.append("empty_cache")

    def reset_peak_memory_stats(self):
        self.events.append("reset_peak")

    def memory_allocated(self):
        return 100

    def memory_reserved(self):
        return 200

    def max_memory_allocated(self):
        return 300

    def max_memory_reserved(self):
        return 400

    def is_available(self):
        return True

    def device_count(self):
        return 1

    def get_device_name(self, ordinal):
        return "NVIDIA A40 fixture"

    def get_device_properties(self, ordinal):
        return SimpleNamespace(total_memory=48 * 1024 ** 3)


class FakeTorch(ModuleType):
    def __init__(self):
        super().__init__("torch")
        self.cuda = FakeCuda()
        self.float32 = np.float32
        self.version = SimpleNamespace(cuda="fixture")
        self.backends = SimpleNamespace(cuda=SimpleNamespace(matmul=SimpleNamespace(allow_tf32=True)),
            cudnn=SimpleNamespace(allow_tf32=False, benchmark=True))

    def stack(self, values):
        return FakeTensor([value.values.item() for value in values])

    def no_grad(self):
        return nullcontext()

    def set_num_threads(self, number):
        self.threads = number

    def get_num_threads(self):
        return self.threads

    def manual_seed(self, seed):
        self.seed = seed

    def zeros(self, count, device):
        return FakeTensor(np.zeros(count))


class FakeModel:
    def vision_processor(self, images, return_tensors):
        if images.mode != "RGB":
            raise AssertionError("Image was not converted to RGB")
        return {"pixel_values": FakeTensor(float(np.asarray(images).mean()))}

    def parameters(self):
        return [SimpleNamespace(dtype=np.float32)]


def fixture_embed(model, tensor):
    values = tensor.values.reshape(-1)
    base = np.zeros((len(values), 768), dtype=np.float32)
    base[:, 0] = np.cos(values / 255.0)
    base[:, 1] = np.sin(values / 255.0)
    return FakeTensor(np.tile(base, (1, 3)))


def load_helper():
    source = SCRIPT.read_text().split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
    ast.parse(source, feature_version=(3, 9))
    module = ModuleType("task5_full_fixture")
    torch = FakeTorch()
    with patch.dict(sys.modules, {"torch": torch}):
        exec(compile(source, str(SCRIPT), "exec"), module.__dict__)
    return module, torch


class FullEmbeddingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root / "results/task5/embed-full-fixture"
        self.out.mkdir(parents=True)
        self.module, self.torch = load_helper()
        self.model = FakeModel()

    def json_file(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
        return path

    def make_dataset(self, name="yfcc4k", count=65):
        photos = self.root / "data/task4-images-7147482" / name
        photos.mkdir(parents=True, exist_ok=True)
        images = []
        for row in range(count):
            filename = str(row) + ".png"
            path = photos / filename
            Image.new("RGB", (4, 5), color=(row % 256, 30, 70)).save(path)
            images.append({"manifest_row": row, "filename": filename, "path": str(path),
                "state": self.module.file_state(path), "sha256": self.module.digest(path)})
        folder = self.out / name
        folder.mkdir(exist_ok=True)
        data = {"dataset": name, "query_ids": [x["filename"] for x in images], "images": images,
                "timing_rows": list(range(count))}
        (folder / "selection.json").write_text(json.dumps(data))
        return data

    def expected_vectors(self, dataset):
        return self.module.timed_batch(self.model, fixture_embed,
            [Path(x["path"]) for x in dataset["images"]])[0]

    def test_declared_sample_is_stable_and_condition_counts_are_adequate(self):
        names = [str(i) + ".jpg" for i in range(600)]
        rows = self.module.timing_rows("yfcc4k", names)
        self.assertEqual(len(rows), 512)
        self.assertEqual(len(set(rows)), 512)
        self.assertEqual(rows, self.module.timing_rows("yfcc4k", names))
        # Selection depends on identity rather than incoming row position.
        reverse = list(reversed(names))
        self.assertEqual([names[i] for i in rows], [reverse[i] for i in self.module.timing_rows("yfcc4k", reverse)])
        self.assertNotEqual(rows, self.module.timing_rows("im2gps3k", names))
        plan = self.module.condition_plan()
        self.assertEqual(len(plan), 54)
        counts = Counter((c["dataset"], c["batch_size"]) for c in plan)
        for dataset in self.module.DATASETS:
            for size in self.module.BATCH_SIZES:
                self.assertEqual(counts[(dataset, size)], self.module.REPEATS[size])
                self.assertGreaterEqual(counts[(dataset, size)] * 512 // size, 64)
        self.assertEqual([c["condition"] for c in plan], list(range(54)))
        self.assertEqual(sum(512 // c["batch_size"] for c in plan), 6208)
        self.assertEqual(len(plan) * 512, 27648)
        self.assertEqual(sum(2 * c["batch_size"] for c in plan), 2932)
        with self.assertRaises(ValueError):
            self.module.timing_rows("yfcc4k", ["same"] * 512)

    def test_rgb_gray_rgba_decode_and_phase_boundaries(self):
        paths = []
        for mode in ("RGB", "L", "RGBA"):
            path = self.root / (mode + ".png")
            Image.new(mode, (4, 5), 128).save(path)
            paths.append(path)
        hashes = [self.module.digest(p) for p in paths]
        result, times = self.module.timed_batch(self.model, fixture_embed, paths)
        self.module.validate_vectors(result, 3)
        self.assertEqual(self.torch.cuda.events.count("sync"), 4)
        self.assertTrue(all(times[k] >= 0 for k in self.module.PHASES + self.module.PREPARE_PARTS))
        self.assertAlmostEqual(sum(times[k] for k in self.module.PHASES), times["batch_wall_s"], places=10)
        self.assertAlmostEqual(sum(times[k] for k in self.module.PREPARE_PARTS), times["prepare_s"], places=10)
        self.assertLessEqual(times["started_unix_ns"], times["finished_unix_ns"])
        self.assertEqual(hashes, [self.module.digest(p) for p in paths])

    def test_full_generation_preserves_order_partial_last_batch_hash_and_no_overwrite(self):
        data = self.make_dataset(count=65)
        expected = self.expected_vectors(data)
        before = {x["path"]: self.module.digest(Path(x["path"])) for x in data["images"]}
        report = self.module.generate_full(self.model, fixture_embed, data, self.out)
        path = self.out / "yfcc4k/E_g3_yfcc4k.npy"
        np.testing.assert_array_equal(np.load(path, allow_pickle=False), expected)
        self.assertEqual(report["array_sha256"], self.module.digest(path))
        self.assertEqual(report["rows"], 65)
        records = [json.loads(line) for line in (self.out / "yfcc4k/generation-batches.jsonl").read_text().splitlines()]
        self.assertEqual([r["count"] for r in records], [64, 1])
        self.assertEqual([r["offset"] for r in records], [0, 64])
        self.assertEqual(before, {x["path"]: self.module.digest(Path(x["path"])) for x in data["images"]})
        with self.assertRaises(FileExistsError):
            self.module.generate_full(self.model, fixture_embed, data, self.out)
        np.testing.assert_array_equal(np.load(path, allow_pickle=False), expected)

    def test_generation_failure_retains_completed_rows_without_success_receipt(self):
        data = self.make_dataset(count=65)
        calls = []
        def fail_second(model, tensor):
            calls.append(len(tensor.values))
            if len(calls) == 2:
                raise RuntimeError("fixture OOM")
            return fixture_embed(model, tensor)
        with self.assertRaisesRegex(RuntimeError, "fixture OOM"):
            self.module.generate_full(self.model, fail_second, data, self.out)
        values = np.load(self.out / "yfcc4k/E_g3_yfcc4k.npy", allow_pickle=False)
        self.assertTrue(np.isfinite(values[:64]).all())
        self.assertTrue(np.isnan(values[64:]).all())
        self.assertFalse((self.out / "yfcc4k/generation.json").exists())
        self.assertTrue((self.out / "yfcc4k/generation-start.json").exists())

    def test_pilot_mismatch_preserves_array_and_failure_evidence(self):
        data = self.make_dataset("im2gps3k", 65)
        pilot = self.expected_vectors(data)[:64].copy()
        pilot[0, [0, 768, 1536]] *= -1
        with self.assertRaisesRegex(RuntimeError, "differ from the pilot"):
            self.module.generate_full(self.model, fixture_embed, data, self.out, pilot)
        self.assertTrue((self.out / "im2gps3k/E_g3_im2gps3k.npy").is_file())
        self.assertTrue((self.out / "im2gps3k/pilot-comparison-failed.json").is_file())
        self.assertFalse((self.out / "im2gps3k/generation.json").exists())

    def test_timing_condition_warmups_memory_resets_and_aggregate(self):
        data = self.make_dataset(count=64)
        reference = self.expected_vectors(data)
        self.torch.cuda.events.clear()
        condition = {"condition": 0, "dataset": "yfcc4k", "repeat": 0, "batch_size": 8}
        report = self.module.measure_condition(self.model, fixture_embed, data, reference, condition, self.out)
        folder = self.out / "yfcc4k"
        batches = [json.loads(x) for x in (folder / "batches.jsonl").read_text().splitlines()]
        warmups = [json.loads(x) for x in (folder / "warmups.jsonl").read_text().splitlines()]
        self.assertEqual(len(batches), 8)
        self.assertEqual(len(warmups), 2)
        self.assertEqual([i for b in batches for i in b["query_rows"]], list(range(64)))
        self.assertEqual(self.torch.cuda.events[0], "empty_cache")
        self.assertEqual(self.torch.cuda.events.index("reset_peak"), 9)  # empty + eight warmup syncs
        self.assertEqual(report["measured_batches"], 8)
        self.assertAlmostEqual(report["sum_batch_wall_s"], sum(x["batch_wall_s"] for x in batches))
        self.assertAlmostEqual(report["amortized_wall_s_per_image"], report["sum_batch_wall_s"] / 64)
        self.assertEqual(report["max_abs_difference_from_reference"], 0)
        self.assertEqual(report["memory_baseline_after_warmup"]["cuda_allocated_bytes"], 100)
        self.assertFalse(list(folder.glob("*.npy")))  # Timing never saves redundant embeddings.

    def test_timing_mismatch_and_image_change_fail_explicitly(self):
        data = self.make_dataset(count=64)
        reference = self.expected_vectors(data)
        reference[:, [0, 768, 1536]] *= -1
        condition = {"condition": 0, "dataset": "yfcc4k", "repeat": 0, "batch_size": 8}
        with self.assertRaisesRegex(RuntimeError, "Warmup embeddings differ"):
            self.module.measure_condition(self.model, fixture_embed, data, reference, condition, self.out)
        self.assertFalse((self.out / "yfcc4k/conditions.jsonl").exists())
        image = Path(data["images"][0]["path"])
        image.write_bytes(image.read_bytes() + b"changed")
        with self.assertRaisesRegex(RuntimeError, "Image changed"):
            self.module.assert_images_unchanged(data)

    def test_invalid_vectors(self):
        valid = fixture_embed(self.model, FakeTensor([1, 2])).values
        for invalid in (valid.astype(np.float64), valid[:, :-1], np.zeros_like(valid), np.full_like(valid, np.nan)):
            with self.subTest(shape=invalid.shape), self.assertRaises(ValueError):
                self.module.validate_vectors(invalid, 2)

    def test_manifest_receipt_and_pilot_tampering(self):
        data = self.make_dataset("im2gps3k", 65)
        manifest = self.root / "data/g3/im2gps3k_places365.csv"
        manifest.parent.mkdir(parents=True)
        with manifest.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["IMG_ID"])
            writer.writeheader()
            writer.writerows({"IMG_ID": name} for name in data["query_ids"])
        expected = {"g3/" + manifest.name: self.module.digest(manifest)}
        receipt = {"im2gps3k": 65, "manifests_sha256": {"im2gps3k": expected["g3/" + manifest.name]}}
        # Pre-created fixture output is separate from the preflight's new directory.
        prepared = self.root / "prepare-output"
        prepared.mkdir()
        with patch.object(self.module, "timing_rows", return_value=list(range(64))):
            selection = self.module.prepare_dataset(self.root, prepared, "im2gps3k", 65, expected, receipt)
        self.assertEqual(selection["query_ids"], data["query_ids"])
        saved = json.loads((prepared / "im2gps3k/selection.json").read_text())
        self.assertNotIn(str(self.root), json.dumps(saved))
        self.assertTrue(all(set(image) == {"manifest_row", "filename", "sha256"}
                            for image in saved["images"]))
        self.assertTrue(all(Path(image["path"]).is_file() for image in selection["images"]))
        pilot_dir = self.root / "results/task5/embed-pilot-7159137"
        pilot_dir.mkdir()
        pilot_path = pilot_dir / "E_g3_im2gps3k_pilot.npy"
        np.save(pilot_path, self.expected_vectors(data)[:64], allow_pickle=False)
        self.json_file("results/task5/embed-pilot-7159137/summary.json", {"status": "passed", "runtime": {"sample_count": 64}, "embedding_sha256": self.module.digest(pilot_path)})
        pilot_selection = {"manifest_sha256": selection["manifest_sha256"], "images": selection["images"][:64]}
        self.json_file("results/task5/embed-pilot-7159137/selection.json", pilot_selection)
        self.module.verify_pilot(self.root, {"im2gps3k": selection})
        pilot_selection["images"] = list(reversed(pilot_selection["images"]))
        self.json_file("results/task5/embed-pilot-7159137/selection.json", pilot_selection)
        with self.assertRaisesRegex(RuntimeError, "identity/order mismatch"):
            self.module.verify_pilot(self.root, {"im2gps3k": selection})
        receipt["im2gps3k"] = 64
        with self.assertRaisesRegex(RuntimeError, "receipt mismatch"):
            self.module.prepare_dataset(self.root, prepared, "im2gps3k", 65, expected, receipt)

    def test_prior_array_stops_before_environment_or_regeneration(self):
        prior = self.root / "results/task5/embed-full-old/yfcc4k"
        prior.mkdir(parents=True)
        array = prior / "E_g3_yfcc4k.npy"
        array.write_bytes(b"partial must survive")
        with self.assertRaisesRegex(RuntimeError, "Prior full/partial embeddings"):
            self.module.preflight(self.root, self.out)
        self.assertEqual(array.read_bytes(), b"partial must survive")

    def test_main_runs_all_54_conditions_with_mocked_runtime_and_retains_only_full_arrays(self):
        datasets = {name: self.make_dataset(name, 512) for name in self.module.DATASETS}
        pilot = self.expected_vectors(datasets["im2gps3k"])[:64]
        fake_g3 = SimpleNamespace(load_model=lambda *args: self.model, embed_batch=fixture_embed)
        fake_spec = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda module: None))
        with patch.object(self.module, "preflight", return_value=(datasets, pilot)), \
             patch.object(self.module.importlib.util, "spec_from_file_location", return_value=fake_spec), \
             patch.object(self.module.importlib.util, "module_from_spec", return_value=fake_g3), \
             redirect_stdout(io.StringIO()):
            self.module.main(self.root, self.out)
        summary = json.loads((self.out / "summary.json").read_text())
        self.assertEqual(summary["status"], "passed")
        runtime = summary["runtime"]
        self.assertNotIn(str(self.root), json.dumps(runtime))
        self.assertTrue({"node", "hostname", "cuda_visible_devices", "cpu_affinity", "account", "email"}.isdisjoint(runtime))
        self.assertTrue(runtime["cpu_model"])
        self.assertGreaterEqual(runtime["available_cpu_count"], 1)
        self.assertEqual(len(summary["conditions"]), 54)
        self.assertEqual(sum(c["measured_batches"] for c in summary["conditions"]), 6208)
        self.assertEqual(sum(c["measured_images"] for c in summary["conditions"]), 27648)
        self.assertEqual(len(list(self.out.rglob("*.npy"))), 2)
        self.assertEqual(self.torch.cuda.events.count("reset_peak"), 55)  # model +54conditions
        self.assertEqual(self.torch.cuda.events.count("empty_cache"), 54)
        for name in datasets:
            folder = self.out / name
            self.assertEqual(len((folder / "conditions.jsonl").read_text().splitlines()), 27)
            warmups = [json.loads(line) for line in (folder / "warmups.jsonl").read_text().splitlines()]
            self.assertEqual(len(warmups), 54)
            self.assertEqual(sum(x["count"] for x in warmups), 1466)
            np.testing.assert_array_equal(np.load(folder / ("E_g3_" + name + ".npy"), allow_pickle=False),
                                          self.expected_vectors(datasets[name]))

    def test_preflight_provenance_checks_source_tree_and_snapshot(self):
        # Small files keep the actual producer receipt schema. Model/index bytes
        # are fixture strings; notably, the full-index placeholder is absent.
        setup = "results/task5/g3-setup-7158725"
        staged = "results/task5/assets-7158886"
        pilot = "results/task5/embed-pilot-7159137"
        self.json_file(setup + "/runtime.json", {"packages": self.module.PACKAGES})
        self.json_file(pilot + "/runtime.json", {"packages": self.module.PACKAGES})
        completion = {"all_assets_verified": True, "asset_count": 10,
            "g3_revision": "12d886fc2a1e59b3b52821acee193084420409cc",
            "clip_revision": "32bd64288804d66eefd0ccbe215aa642df71cc41"}
        self.json_file(staged + "/completion.json", completion)
        cache = self.root / "hf/hub/models--openai--clip-vit-large-patch14/refs"
        cache.mkdir(parents=True)
        (cache / "main").write_text(completion["clip_revision"])
        sources = self.root / "g3-code/utils"
        sources.mkdir(parents=True)
        (sources / "G3.py").write_text("# fixture G3\n")
        (sources / "helper.py").write_text("# fixture imported helper\n")
        (self.out / "g3_search_snapshot.py").write_text("# fixture embedding snapshot\n")
        (self.out / "submitted.sbatch").write_text("# fixture submitted script\n")
        (self.out / "embed_full.py").write_text("# fixture measurement code\n")
        assets = []
        for name in ["g3.index", "g3.pth"] + ["clip-" + str(i) for i in range(8)]:
            path = self.root / "data/g3" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name != "g3.index":
                path.write_text(name + " fixture bytes")
                assets.append({"repo": "fixture", "filename": name, "path": str(path),
                    "bytes": path.stat().st_size, "sha256": self.module.digest(path)})
            else:
                assets.append({"repo": "fixture", "filename": name, "path": str(path), "bytes": 999, "sha256": "excluded"})
        (self.root / staged / "verified-files.jsonl").write_text("\n".join(json.dumps(a) for a in assets) + "\n")
        image_receipt = {"manifests_sha256": {}}
        expected = {"g3/g3.pth": self.module.digest(self.root / "data/g3/g3.pth")}
        full_data = {}
        for name, count in (("im2gps3k", 64), ("yfcc4k", 65)):
            data = self.make_dataset(name, count)
            # prepare_dataset must own its output directories.
            (self.out / name / "selection.json").unlink()
            (self.out / name).rmdir()
            manifest = self.root / "data/g3" / (name + "_places365.csv")
            manifest.write_text("IMG_ID\n" + "\n".join(data["query_ids"]) + "\n")
            expected["g3/" + manifest.name] = self.module.digest(manifest)
            image_receipt["manifests_sha256"][name] = self.module.digest(manifest)
            image_receipt[name] = count
            full_data[name] = data
        self.json_file("data/task4-images-7147482/verified.json", image_receipt)
        checksums = "".join(value + "  " + key + "\n" for key, value in expected.items())
        (self.out / "expected-checksums.sha256").write_text(checksums)
        source_map = {str(path.relative_to(self.root / "g3-code")): self.module.digest(path)
                      for path in (self.root / "g3-code").rglob("*.py")}
        identities = {"setup_runtime": self.root / setup / "runtime.json",
            "staging_completion": self.root / staged / "completion.json",
            "staging_files": self.root / staged / "verified-files.jsonl",
            "task4_image_receipt": self.root / "data/task4-images-7147482/verified.json",
            "embedding_source": self.out / "g3_search_snapshot.py"}
        provenance = {"g3_python_sources": source_map,
            "files": {key: {"sha256": self.module.digest(path)} for key, path in identities.items()}}
        self.json_file(pilot + "/provenance.json", provenance)
        selection = {"manifest_sha256": image_receipt["manifests_sha256"]["im2gps3k"],
                     "images": full_data["im2gps3k"]["images"]}
        self.json_file(pilot + "/selection.json", selection)
        pilot_path = self.root / pilot / "E_g3_im2gps3k_pilot.npy"
        np.save(pilot_path, self.expected_vectors(full_data["im2gps3k"]), allow_pickle=False)
        self.json_file(pilot + "/summary.json", {"status": "passed", "runtime": {"sample_count": 64},
                                                "embedding_sha256": self.module.digest(pilot_path)})
        self.module.sys = SimpleNamespace(prefix=str(self.root / "env"), version_info=(3, 9))
        with patch.object(self.module, "version", side_effect=lambda name: self.module.PACKAGES[name]), \
             patch.object(self.module, "DATASETS", {"im2gps3k": 64, "yfcc4k": 65}), \
             patch.object(self.module, "timing_rows", side_effect=lambda dataset, names: list(range(64))):
            original = (sources / "helper.py").read_text()
            (sources / "helper.py").write_text(original + "# changed\n")
            with self.assertRaisesRegex(RuntimeError, "source tree changed"):
                self.module.preflight(self.root, self.out)
            (sources / "helper.py").write_text(original)
            snapshot = (self.out / "g3_search_snapshot.py").read_text()
            (self.out / "g3_search_snapshot.py").write_text(snapshot + "# changed\n")
            with self.assertRaisesRegex(RuntimeError, "embedding_source"):
                self.module.preflight(self.root, self.out)
            (self.out / "g3_search_snapshot.py").write_text(snapshot)
            datasets, pilot_vectors = self.module.preflight(self.root, self.out)
        self.assertEqual([len(d["query_ids"]) for d in datasets.values()], [64, 65])
        self.assertEqual(pilot_vectors.shape, (64, 2304))
        self.assertTrue((self.out / "study-manifest.json").is_file())
        self.assertFalse((self.root / "data/g3/g3.index").exists())
        provenance = json.loads((self.out / "provenance.json").read_text())
        self.assertNotIn(str(self.root), json.dumps(provenance))
        for record in provenance["files"].values():
            self.assertFalse(Path(record["relative_path"]).is_absolute())
            self.assertEqual(self.module.digest(self.root / record["relative_path"]), record["sha256"])

    def test_submission_keeps_personal_values_out_of_source(self):
        source = SCRIPT.read_text()
        self.assertNotRegex(source, r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
        self.assertNotRegex(source, r"(?m)^#SBATCH\s+--(?:account|mail-user)(?:=|\s)")
        self.assertIn("#SBATCH --mail-type=BEGIN,END,FAIL", source)
        self.assertIn("--account=<ACCOUNT> --mail-user=<EMAIL>", source)
        self.assertNotIn("platform.node", source)
        self.assertNotIn("lscpu >", source)

    def test_shell_syntax_direct_source_and_existing_output_guards(self):
        result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Submit with", result.stdout)
        result = subprocess.run(["bash", "-c", 'source "$1"', "fixture", str(SCRIPT)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("do not source", result.stdout)
        # Existing output protection occurs before snapshots/model invocation.
        root = self.root / "shell"
        (root / "env/bin").mkdir(parents=True)
        python = root / "env/bin/python"
        python.write_text("#!/bin/sh\nexit 99\n")
        python.chmod(0o755)
        for name in ("g3-setup-7158725", "assets-7158886", "embed-pilot-7159137"):
            (root / "results/task5" / name).mkdir(parents=True)
            (root / "results/task5" / name / "completed.txt").touch()
        (root / "data/task4-images-7147482").mkdir(parents=True)
        (root / "data/task4-images-7147482/verified.json").write_text("{}")
        output = root / "results/task5/embed-full-123"
        output.mkdir()
        sentinel = output / "sentinel"
        sentinel.write_text("preserve")
        result = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True,
            env={"PATH": "/usr/bin:/bin", "GEO_TASK5_ROOT": str(root), "SLURM_JOB_ID": "123"})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sentinel.read_text(), "preserve")
        self.assertFalse((output / "submitted.sbatch").exists())


if __name__ == "__main__":
    unittest.main()
