#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Build and run browser/protocol integration and Lua transaction checks."""
import argparse,os,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cube-root',type=Path,default=os.environ.get('CUBE_ROOT'))
    parser.add_argument('--chaos-root',type=Path,default=os.environ.get('CHAOS_ROOT'))
    parser.add_argument('--chromium',default=os.environ.get('CHROMIUM','/usr/bin/chromium'))
    args=parser.parse_args()
    if not args.cube_root or not args.chaos_root:
        parser.error('set --cube-root and --chaos-root (or CUBE_ROOT / CHAOS_ROOT) to the reference checkouts; see README.md')
    subprocess.run([sys.executable,'build.py'],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'tests/browser.py','--cube-root',str(args.cube_root.resolve()),'--chaos-root',str(args.chaos_root.resolve()),'--chromium',args.chromium],cwd=ROOT,check=True)
    subprocess.run([os.environ.get('MAKER_LUA_PYTHON',sys.executable),'tests/lua.py'],cwd=ROOT,check=True)

if __name__=='__main__':main()
