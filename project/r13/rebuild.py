"""Rebuild the research database, derived tables, regression evidence and both workbenches."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def run(script,*args):
    subprocess.run([sys.executable,str(script),*map(str,args)],cwd=ROOT,check=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--r12-project',required=True,type=Path,help='Separately rebuilt legacy project containing data/processed/flows.json')
    qa=p.parse_args()
    run(HERE/'build.py')
    for name in ['coverage_release','publish_research','backtest']:run(HERE/(name+'.py'))
    run(HERE/'check_reproduction.py',qa.r12_project.resolve())
    run(HERE/'check_analysis.py')
    run(ROOT/'project/scripts/build_app.py','--published')
    run(HERE/'check_browser.py')
