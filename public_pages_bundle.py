"""Build the Pages hosting subset; complete data stays in both Git branches.

The UI already pins data to the live-data commit. Hashed evidence uses that
same verified GitHub transport; never replace model records or price dates.
"""
import argparse,json,shutil,subprocess
from pathlib import Path,PurePosixPath

MAX_BYTES=990_000_000


def hosted(name):
    if name.startswith(('.git/','.github/')) or name=='public_pages_bundle.py':return False
    if name.startswith('data/evidence_charts/'):return False
    if name.startswith('data/page/') and not name.startswith('data/page/objects/'):
        return name=='data/page/manifest.json'
    if name.startswith('data/rolling_market_parts/'):return False
    if name.startswith('data/rolling_quotes/'):
        return name in {'data/rolling_quotes/index.json','data/rolling_quotes/latest.json','data/rolling_quotes/history.json'}
    if name in {'data/daily_close_reminders.json','data/short_cycle_alert_win_rates.json'}:return False
    return True


def build(root,output):
    root=Path(root).resolve();output=Path(output).resolve()
    if root==output or root.is_relative_to(output):raise ValueError('Use a separate artifact directory')
    if output.exists():raise ValueError('Artifact output must be new')
    names=subprocess.check_output(['git','-C',str(root),'ls-files','-z']).decode().split('\0')
    selected=[];total=0
    for name in filter(None,names):
        p=PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts:raise ValueError('Unsafe tracked path')
        source=root/name
        if source.is_symlink() or not source.is_file():raise ValueError('Non-file in artifact source: '+name)
        if hosted(name):selected.append(name);total+=source.stat().st_size
    if total>MAX_BYTES:raise ValueError('Pages artifact exceeds safe 1 GB budget: '+str(total))
    for name in selected:
        target=output/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/name,target)
    result={'hosted_files':len(selected),'hosted_bytes':total,'all_repository_data_retained':True}
    print(json.dumps(result),flush=True);return result


def workflow():
    return '''name: Publish verified Pages hosting bundle
on:
  push:
    branches: [main]
  workflow_dispatch:
permissions:
  contents: read
  pages: write
  id-token: write
concurrency:
  group: waxwing-pages
  cancel-in-progress: true
jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v6
      - name: Enable the custom Pages build
        env:
          GH_TOKEN: ${{ github.token }}
        run: gh api --method PUT repos/${{ github.repository }}/pages -f build_type=workflow
      - uses: actions/configure-pages@v5
      - name: Build hosting bundle without removing repository data
        run: python3 public_pages_bundle.py --output _site
      - uses: actions/upload-pages-artifact@v4
        with:
          path: _site
  deploy:
    needs: build
    runs-on: ubuntu-latest
    timeout-minutes: 25
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - uses: actions/deploy-pages@v5
        id: deployment
        with:
          timeout: 1200000
'''


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--root',type=Path,default=Path.cwd());a=p.parse_args();build(a.root,a.output)
