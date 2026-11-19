"""Paired accuracy and photographer-dependent synthetic-resampling checks."""
import copy
import unittest

import numpy as np

from analysis.task6_common import cluster_weights, keyed, weighted_mean
from analysis.task6_accuracy import build_accuracy_tables


def rows(dataset):
    return [{"dataset":dataset,"query_id":str(i),"photographer":group,
        "route":route,"features":{"agreement":score},
        "errors_km":{"retrieval":retrieval,"vlm":vlm,
                     "geocache":retrieval if route=="retrieval" else vlm,
                     "oracle":min(retrieval,vlm)}}
        for i,(group,route,score,retrieval,vlm) in enumerate([
            ("shared","retrieval",9,1,100),
            ("shared","retrieval",8,100,1),
            ("solo","vlm",0,10,1000),
            ("third","vlm",1,100,25)])]


class AccuracyTests(unittest.TestCase):
    def test_duplicates_are_rejected_and_dataset_is_part_of_key(self):
        r=rows("a")
        with self.assertRaises(ValueError):keyed(r+[r[0]])
        self.assertEqual(len(keyed(r+rows("b"))),8)

    def test_cluster_identity_shared_across_datasets_and_order_invariance(self):
        a,b=rows("a"),rows("b")
        weights=cluster_weights({"a":a,"b":b},80,9)
        np.testing.assert_array_equal(weights["a"][:,0],weights["a"][:,1])
        np.testing.assert_array_equal(weights["a"],weights["b"])
        shuffled=cluster_weights({"b":list(reversed(b)),"a":list(reversed(a))},80,9)
        np.testing.assert_array_equal(weights["a"],shuffled["a"][:,::-1])
        np.testing.assert_array_equal(weights["a"],cluster_weights({"a":a,"b":b},80,9)["a"])

    def test_empty_clusters_missing_groups_and_invalid_counts(self):
        r=rows("a")[:1]
        w=cluster_weights({"a":r},20,4)["a"]
        self.assertTrue((w.sum(axis=1)>0).all())
        for kwargs in ({"replicates":0},{"seed":-1}):
            with self.assertRaises(ValueError):cluster_weights({"a":r},**kwargs)
        r[0]["photographer"]=""
        with self.assertRaises(ValueError):cluster_weights({"a":r})
        with self.assertRaises(ValueError):weighted_mean([1,2],[[0,0]])

    def test_paired_discordance_boundary_and_oracle(self):
        workloads={"im2gps3k":rows("im2gps3k"),"yfcc4k_photographer_removed":rows("yfcc4k")}
        tables=build_accuracy_tables(workloads,50,1)["tables"]
        row=next(r for r in tables["paired-differences"] if r["workload"]=="im2gps3k" and r["radius_km"]==25 and r["baseline"]=="vlm")
        self.assertEqual((row["gains"],row["losses"],row["net_correct"]),(1,1,0))
        oracle=next(r for r in tables["accuracy"] if r["workload"]=="im2gps3k" and r["radius_km"]==25 and r["method"]=="oracle")
        self.assertEqual(oracle["correct"],4)
        self.assertEqual(oracle["accuracy"],1)

    def test_mixture_endpoints_and_no_policy_mutation(self):
        workloads={"im2gps3k":rows("im2gps3k"),"yfcc4k_photographer_removed":rows("yfcc4k")}
        workloads["yfcc4k_photographer_removed"][0]["errors_km"]["vlm"]=1
        before=copy.deepcopy(workloads)
        tables=build_accuracy_tables(workloads,40,9)["tables"]
        for share,workload in [(1.,"im2gps3k"),(0.,"yfcc4k_photographer_removed")]:
            mix=next(r for r in tables["accuracy-workload-mixes"] if r["im2_photo_share"]==share and r["radius_km"]==25 and r["metric"]=="vlm_accuracy")
            original=next(r for r in tables["accuracy"] if r["workload"]==workload and r["radius_km"]==25 and r["method"]=="vlm")
            self.assertEqual(mix["estimate"],original["accuracy"])
            self.assertEqual(mix["resample_p025"],original["resample_p025"])
        self.assertEqual(workloads,before)


if __name__=="__main__":unittest.main()
