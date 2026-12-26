"""Hosting entry point. The hosting platform supplies PORT when required."""
import os
import subprocess
import sys
from pathlib import Path
port=int(os.environ.get('PORT','8501'))
if not 1<=port<=65535: raise ValueError('PORT must be between 1 and 65535')
subprocess.run([sys.executable,'-m','streamlit','run',str(Path(__file__).with_name('app.py')),
    '--server.address=0.0.0.0',f'--server.port={port}','--server.headless=true',
    '--browser.gatherUsageStats=false'],check=True)
