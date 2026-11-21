"""CPU logic tests with an adversarial NumPy Torch shim, not CUDA validation.

The shim deliberately chooses highest row positions for tied topk values. It
executes the actual wrapper search functions against an independent full-sort
oracle. Actual Torch/CUDA behavior is guarded by the job's GPU self-test.
"""
import ast
from collections import namedtuple
from pathlib import Path
import types
import unittest

import numpy as np


Result = namedtuple("Result", "values indices")


class Tensor:
    def __init__(self, value):
        self.value = np.asarray(value)
        self.device = "cpu"

    @property
    def shape(self):
        return self.value.shape

    def __getitem__(self, item):
        return Tensor(self.value[item])

    def __add__(self, other):
        return Tensor(self.value + unpack(other))

    def __gt__(self, other):
        return Tensor(self.value > unpack(other))

    def __lt__(self, other):
        return Tensor(self.value < unpack(other))

    def __eq__(self, other):
        return Tensor(self.value == unpack(other))

    def min(self, dim, keepdim):
        values = self.value.min(axis=dim, keepdims=keepdim)
        return Result(Tensor(values), None)

    def to(self, device):
        return self

    def t(self):
        return Tensor(self.value.T)

    def cpu(self):
        return self

    def numpy(self):
        return self.value

    def unsqueeze(self, dim):
        return Tensor(np.expand_dims(self.value, dim))


def unpack(value):
    return value.value if isinstance(value, Tensor) else value


class AdversarialTorch:
    int64 = np.int64

    @staticmethod
    def from_numpy(value):
        return Tensor(value)

    @staticmethod
    def mm(left, right):
        return Tensor(unpack(left) @ unpack(right))

    @staticmethod
    def arange(count, device=None, dtype=None):
        return Tensor(np.arange(count, dtype=dtype))

    @staticmethod
    def where(condition, left, right):
        return Tensor(np.where(unpack(condition), unpack(left), unpack(right)))

    @staticmethod
    def cat(values, dim):
        return Tensor(np.concatenate([unpack(v) for v in values], axis=dim))

    @staticmethod
    def gather(values, dim, indices):
        return Tensor(np.take_along_axis(unpack(values), unpack(indices), axis=dim))

    @staticmethod
    def sort(values, dim, descending=False, stable=False):
        values = unpack(values)
        order = np.argsort(-values if descending else values, axis=dim, kind="stable")
        return Result(Tensor(np.take_along_axis(values, order, axis=dim)), Tensor(order))

    @staticmethod
    def topk(values, k, dim=1, largest=True, sorted=False):
        values = unpack(values)
        order = np.asarray([np.lexsort((-np.arange(len(row)), -row if largest else row))[:k]
                            for row in values])
        return Result(Tensor(np.take_along_axis(values, order, axis=dim)), Tensor(order))


def load_functions(names):
    program = (Path(__file__).resolve().parents[1] / "scripts/pace/task5/task5_gpu_measure.py").read_text()
    tree = ast.parse(program, feature_version=(3, 9))
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
    assert {n.name for n in nodes} == set(names)
    module = ast.Module(body=nodes, type_ignores=[])
    namespace = {"np": np, "torch": AdversarialTorch}
    exec(compile(ast.fix_missing_locations(module), "actual_wrapper_functions", "exec"), namespace)
    return namespace


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.functions = load_functions(["order_by", "chunk_topk", "GpuExactIP", "check_vectors", "make_loader"])

    def check_corpus(self, matrix, queries, depth, chunk_rows=256):
        chunks, valid = [], []
        for first in range(0, len(matrix), chunk_rows):
            n = min(chunk_rows, len(matrix) - first)
            padded = np.zeros((chunk_rows, matrix.shape[1]), dtype=np.float32)
            padded[:n] = matrix[first:first+n]
            chunks.append(Tensor(padded))
            valid.append(n)
        index = self.functions["GpuExactIP"](chunks, valid, matrix.shape[1])
        actual_scores, actual_rows = index.search(queries, depth)
        raw = queries @ matrix.T
        expected = []
        for row in raw:
            keep = sorted(range(len(row)), key=lambda i: (-float(row[i]), i))[:depth]
            expected.append(sorted(keep, key=lambda i: (-float(row[i]), -i)))
        expected = np.asarray(expected)
        np.testing.assert_array_equal(actual_rows, expected)
        np.testing.assert_array_equal(actual_scores, np.take_along_axis(raw, expected, axis=1))

    def test_ties_exceed_old_margin_and_span_chunks(self):
        for size in (1, 2, 4, 8, 16, 32, 64):
            for depth in (20, 220):
                with self.subTest(size=size, depth=depth):
                    self.check_corpus(np.zeros((640, 8), np.float32), np.ones((size, 8), np.float32), depth)

    def test_mixed_scores_against_independent_sort(self):
        rng = np.random.RandomState(20261120)
        matrix = rng.randint(-2, 3, size=(640, 8)).astype(np.float32)
        for depth in (20, 220):
            self.check_corpus(matrix, np.tile(np.eye(8, dtype=np.float32), (8, 1)), depth)

    def test_padding_cannot_beat_negative_valid_scores(self):
        for depth in (20, 220):
            self.check_corpus(np.ones((301, 8), np.float32), -np.ones((2, 8), np.float32), depth)

    def test_small_chunks_and_k_entire_corpus(self):
        self.check_corpus(np.ones((83, 8), np.float32), np.ones((4, 8), np.float32), 83, 17)

    def test_reject_nonfinite_queries(self):
        index = self.functions["GpuExactIP"]([Tensor(np.zeros((10, 8)))], [10], 8)
        with self.assertRaises(ValueError):
            index.search(np.full((1, 8), np.nan, np.float32), 5)

    def test_reject_invalid_chunks(self):
        with self.assertRaises(ValueError):
            self.functions["GpuExactIP"]([Tensor(np.zeros((10, 8)))], [11], 8)

    def test_embedding_shapes_cannot_broadcast_to_pass(self):
        ex = types.SimpleNamespace(ATOL=5e-5, RTOL=1e-4)
        result = self.functions["check_vectors"](np.ones((1, 3), np.float32), np.ones((2, 3), np.float32), ex)
        self.assertFalse(result["consistent"])
        self.assertFalse(result["shape_matches"])

    def test_loader_uses_spawn_after_cuda_and_sampler_thread(self):
        calls = []
        loader = lambda *args, **kwargs: calls.append(kwargs)
        self.functions["torch"] = types.SimpleNamespace(utils=types.SimpleNamespace(data=types.SimpleNamespace(DataLoader=loader)))
        self.functions.update(EMBED_WORKERS=3, EMBED_PREFETCH=2, LOADER_TIMEOUT_S=300, worker_init=lambda _: None)
        self.functions["make_loader"]([], 8, types.SimpleNamespace(type="cuda"))
        self.assertEqual(calls[0]["multiprocessing_context"], "spawn")
        self.assertFalse(calls[0]["shuffle"])
        self.functions["torch"] = AdversarialTorch


if __name__ == "__main__":
    unittest.main()
