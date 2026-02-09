#!/usr/bin/env python3
import sys
import subprocess

if len(sys.argv) > 1:
    path = sys.argv[1]
    subprocess.run(['pbcopy'], input=path, text=True)
