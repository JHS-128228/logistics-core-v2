"""Verify the prepared new-engine paths using the installed core package."""
import argparse
import json
import os
import sys
from pathlib import Path
from logistics_core.paths import PathLayout, PathError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    args = parser.parse_args()
    result = {'status': 'BLOCKED', 'python': sys.version.split()[0],
              'verified': [], 'api_calls': 0, 'db_content_reads': 0, 'db_writes': 0,
              'files_created': 0}
    try:
        if os.name != 'nt' or not args.root.drive or args.root.drive.startswith('\\\\'):
            raise PathError('WINDOWS_LOCAL_DRIVE_REQUIRED')
        layout = PathLayout.connect_live(args.root)
        for leaf in layout._live_leaves():
            layout.require_directory(leaf)
            result['verified'].append(leaf.relative_to(layout.root).as_posix())
        result['status'] = 'LIVE_PATHS_CONNECTED'
    except PathError as exc:
        result['error'] = exc.code
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'LIVE_PATHS_CONNECTED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
