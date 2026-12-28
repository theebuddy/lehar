"""Rebuilds everything: the results, the five repeats and the 24 practice applicants. Takes about two minutes."""
import subprocess
import sys

for step in (["lehar.evaluate"], ["lehar.evaluate", "--repeat", "5"], ["lehar.demo"]):
    print("\n>", " ".join(step), flush=True)
    subprocess.run([sys.executable, "-m", *step], check=True)
