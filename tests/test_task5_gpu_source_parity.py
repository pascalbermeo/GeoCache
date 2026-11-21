"""Optional AST parity against privately retained executed sources.

Set GEO_TASK5_EXECUTED_MEASUREMENT and GEO_TASK5_EXECUTED_ELIGIBILITY locally.
Only operational path bindings, human-readable reference labels and dictionary
labels are normalized. Scientific functions must otherwise remain identical.
No private source values are written to output or this repository.
"""
import ast
import copy
import os
from pathlib import Path
import unittest


SOURCES = Path(__file__).resolve().parents[1] / "scripts/pace/task5"


def definitions(tree):
    return {node.name: node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def private_bindings(tree):
    jobs = next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Tuple)
                and [item.id for item in node.targets[0].elts] == ["EMBED_JOB", "EXACT_JOB"])
    strings = [node.value for node in ast.walk(tree)
               if isinstance(node, ast.Constant) and isinstance(node.value, str)]
    assets = next(value.rsplit("/", 1)[0] for value in strings
                  if value.startswith("results/task5/assets-") and value.endswith("/completion.json"))
    images = next(value for value in strings if value.startswith("data/task4-images-"))
    return {"EMBED_JOB": jobs[0], "EXACT_JOB": jobs[1],
            "EMBED_REL": "results/task5/embed-full-" + jobs[0],
            "EXACT_REL": "results/task5/exact-full-" + jobs[1],
            "ASSETS_REL": assets, "IMAGES_REL": images}


class Normalize(ast.NodeTransformer):
    def __init__(self, bindings, vlm=None):
        self.bindings, self.vlm = bindings, vlm

    def visit_Constant(self, node):
        if isinstance(node.value, str) and self.bindings:
            value = node.value.replace("cpu_exact_" + self.bindings["EXACT_JOB"], "cpu_exact_reference")
            value = value.replace("sequential_" + self.bindings["EMBED_JOB"], "sequential_reference")
            value = value.replace(self.bindings["EXACT_JOB"], "CPU_EXACT_REFERENCE")
            value = value.replace(self.bindings["EMBED_JOB"], "EMBED_REFERENCE")
            return ast.copy_location(ast.Constant(value=value), node)
        return node

    def visit_Name(self, node):
        if node.id in self.bindings:
            return self.visit_Constant(ast.copy_location(ast.Constant(value=self.bindings[node.id]), node))
        return node

    def visit_Subscript(self, node):
        if (self.vlm is not None and isinstance(node.value, ast.Attribute)
                and isinstance(node.value.value, ast.Name) and node.value.value.id == "os"
                and node.value.attr == "environ" and isinstance(node.slice, ast.Constant)
                and node.slice.value == "GEO_TASK5_VLM_RESULTS_REL"):
            return ast.copy_location(ast.Constant(value=self.vlm), node)
        return self.generic_visit(node)

    def visit_BinOp(self, node):
        node = self.generic_visit(node)
        if (isinstance(node.op, ast.Add) and isinstance(node.left, ast.Constant)
                and isinstance(node.right, ast.Constant)
                and isinstance(node.left.value, str) and isinstance(node.right.value, str)):
            return self.visit_Constant(ast.Constant(value=node.left.value + node.right.value))
        if (isinstance(node.op, ast.Div) and isinstance(node.left, ast.BinOp)
                and isinstance(node.left.op, ast.Div)
                and isinstance(node.left.right, ast.Constant) and isinstance(node.left.right.value, str)
                and isinstance(node.right, ast.Constant) and isinstance(node.right.value, str)):
            return self.visit_BinOp(ast.BinOp(left=node.left.left, op=ast.Div(),
                right=ast.Constant(value=node.left.right.value + "/" + node.right.value)))
        return node


class SourceParityTests(unittest.TestCase):
    def test_measurement_functions_match_executed_source(self):
        path = os.environ.get("GEO_TASK5_EXECUTED_MEASUREMENT")
        if not path:
            self.skipTest("Private executed measurement source not supplied")
        original = ast.parse(Path(path).read_text())
        public = ast.parse((SOURCES / "task5_gpu_measure.py").read_text())
        old, new = definitions(original), definitions(public)
        self.assertEqual(set(old), set(new))
        bindings = private_bindings(original)
        for name in old:
            left = Normalize(bindings).visit(copy.deepcopy(old[name]))
            right = Normalize(bindings).visit(copy.deepcopy(new[name]))
            self.assertEqual(ast.dump(left, include_attributes=False), ast.dump(right, include_attributes=False), name)
        # Every literal scientific/module constant except the private locator pair is retained.
        def constants(tree):
            values = {}
            for node in tree.body:
                if isinstance(node, ast.Assign):
                    try:
                        value = ast.literal_eval(node.value)
                    except (ValueError, TypeError):
                        continue
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            values[target.id] = value
                        elif isinstance(target, ast.Tuple):
                            for item, element in zip(target.elts, value):
                                values[item.id] = element
            return values
        old_constants, new_constants = constants(original), constants(public)
        old_constants.pop("EMBED_JOB")
        old_constants.pop("EXACT_JOB")
        self.assertEqual(old_constants, new_constants)

    def test_eligibility_functions_match_executed_source(self):
        path = os.environ.get("GEO_TASK5_EXECUTED_ELIGIBILITY")
        if not path:
            self.skipTest("Private executed eligibility source not supplied")
        original = ast.parse(Path(path).read_text())
        public = ast.parse((SOURCES / "task5_gpu_eligibility.py").read_text())
        strings = [node.value for node in ast.walk(original)
                   if isinstance(node, ast.Constant) and isinstance(node.value, str)]
        selection = next(value for value in strings
                         if value.startswith("results/task5/vlm-full-") and value.endswith("/selection.json"))
        old, new = definitions(original), definitions(public)
        self.assertEqual(set(old), set(new))
        for name in old:
            left = Normalize({}, selection.rsplit("/", 1)[0]).visit(copy.deepcopy(old[name]))
            right = Normalize({}, selection.rsplit("/", 1)[0]).visit(copy.deepcopy(new[name]))
            self.assertEqual(ast.dump(left, include_attributes=False), ast.dump(right, include_attributes=False), name)


if __name__ == "__main__":
    unittest.main()
