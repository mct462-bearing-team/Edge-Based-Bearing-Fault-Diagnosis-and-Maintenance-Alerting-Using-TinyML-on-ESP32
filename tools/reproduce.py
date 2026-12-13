"""Reproduce PC work offline. Private 0/1/2 HP sources are needed for --rebuild."""
import argparse
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--rebuild',action='store_true');p.add_argument('--smoke',action='store_true')
    a=p.parse_args()
    def run(*cmd):subprocess.run([sys.executable,*cmd],cwd=ROOT,check=True)
    if a.rebuild:
        run('-m','ml.prepare','--rate-policy','progress1-provisional-healthy48k-fault12k-v1')
        run('-m','ml.train_v1')
        run('tools/run_progress2_pc.py','--mode','clean')
        run('tools/run_progress2_pc.py','--mode','faults','--count','20')
        run('tools/run_progress2_pc.py','--mode','alert')
    elif a.smoke:run('tools/run_progress2_pc.py','--mode','clean','--count','10')
    run('tools/integrity_audit.py','--scope','pc')
    if (ROOT/'.git').exists():run('tools/check_bootstrap.py')
    else:print('Outside a Git checkout: bootstrap tracked-file hygiene is not available.')
    if a.rebuild:run('tools/build_progress2_report.py')
    print('PC reproduction complete. Real ESP32 gates and final G6 remain open.')


if __name__=='__main__':main()
