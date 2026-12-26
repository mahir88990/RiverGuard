"""Beginner launcher: python run.py. Installs only inside a project virtual environment."""
import os
from pathlib import Path
import subprocess
import sys
import venv
if sys.version_info[:2] != (3,12):
    raise SystemExit('Use Python 3.12 for this release. On Windows: py -3.12 run.py')
ROOT=Path(__file__).resolve().parent
ENV=ROOT/'.venv'
PY=ENV/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
if not PY.exists():
    print('Creating isolated Python environment…',flush=True)
    venv.create(ENV,with_pip=True)
requirements=ROOT/'requirements.lock.txt'
marker=ENV/'.riverguard_requirements'
if not marker.exists() or marker.read_bytes()!=requirements.read_bytes():
    print('Installing packages. Internet is needed for this first setup…',flush=True)
    subprocess.check_call([str(PY),'-m','pip','install','-r',str(requirements)])
    marker.write_bytes(requirements.read_bytes())
subprocess.run([str(PY),'-m','streamlit','run',str(ROOT/'app.py'),'--browser.gatherUsageStats=false'],cwd=ROOT,check=True)
