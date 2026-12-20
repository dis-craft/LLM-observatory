import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))
from common import Jsonl, extract, read_jsonl, score


class Scoring(unittest.TestCase):
    def test_extract(self):
        for text, want in [
            (r"so \boxed{18}", 18), (r"\boxed{\$1,250.50}", 1250.5), (r"\boxed{5 \text{ m}^2}", 5),
            (r"\boxed{12\%}", 12), (r"\boxed{\frac{3}{4}}", .75), (r"\boxed{x = 7}", 7), (r"\boxed{-3}", -3),
            (r"\boxed{3} no wait \boxed{4}", 4), (r"\boxed{\text{42 dollars}}", 42), (r"\boxed{1{,}000}", 1000),
            (r"\boxed{20 \text{ apples}}", 20), (r"\boxed{10 - 4 = 6}", 6)]:
            self.assertEqual(extract(text), (want, "boxed"), text)
        self.assertEqual(extract("The answer is 1,200."), (1200, "fallback"))
        self.assertEqual(extract(r"\boxed{-\frac{1}{2}}"), (-.5, "boxed"))
        self.assertEqual(extract("It takes Tom 5 hours to travel back from 4 PM to 1 PM."), (5, "fallback"))
        self.assertEqual(extract("No idea"), (None, "none"))

    def test_cutoff_never_correct(self):
        r = {"answer": r"\boxed{5}", "gold": "5", "finish": "limit"}
        self.assertFalse(score(r)["correct"])
        self.assertTrue(score({**r, "finish": "eos"})["correct"])

    def test_half_written_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.jsonl"
            p.write_bytes(b'{"a": 1}\n{"a": 2, "b')
            j = Jsonl(p); j.add({"a": 3}); j.f.close()
            self.assertEqual([r["a"] for r in read_jsonl(p)], [1, 3])


if __name__ == "__main__":
    unittest.main()
