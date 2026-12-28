"""Rebuild cap-local outlines from the bundled GMK kit cards."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
TRACERS = Path(__file__).resolve().parent / 'tracing'
KITS = ('foundation', 'dualshot2', 'noire')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kit', choices=(*KITS, 'all'), default='all')
    parser.add_argument('--references', type=Path, default=ROOT / 'references' / 'keycap-kits')
    parser.add_argument('--output', type=Path, default=ROOT / 'assets')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    kits = KITS if args.kit == 'all' else (args.kit,)
    for kit in kits:
        if kit == 'noire':
            with TemporaryDirectory() as temporary:
                work = Path(temporary)
                subprocess.run([
                    sys.executable, str(TRACERS / 'noire.py'),
                    str(args.references / 'noire_tklbase.png'),
                    str(args.references / 'gmk4.jpg'), str(work),
                ], check=True)
                shutil.copyfile(work / 'traces.json', args.output / 'noire-r2-legends.json')
        else:
            subprocess.run([
                sys.executable, str(TRACERS / 'kit_cards.py'), str(args.references),
                str(args.output), '--kit', kit,
            ], check=True)


if __name__ == '__main__':
    main()
