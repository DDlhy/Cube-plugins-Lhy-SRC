#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Assemble a standalone offline HTML; runtime has no external dependencies."""
from pathlib import Path
import base64,json,re,subprocess
ROOT=Path(__file__).resolve().parent

def main():
    mappings=json.loads((ROOT/'vendor/mappings.json').read_text())
    stems,system,labels=mappings['stems'],mappings['systemStems'],mappings['labels']
    assert len(stems)==len(set(stems))==38
    lua=(ROOT/'delivery.lua').read_text()
    assert lua.count('"__PACK_NAME__"')==lua.count('"__PACK_ID__"')==1
    licenses=[]
    for package in ['gifuct-js','js-binary-schema-parser']:
        text=(ROOT/'vendor'/f'{package}-LICENSE.txt').read_text()
        licenses.append(package+'\n'+text)
    data={'version':'1.0.0','lua':lua,'stems':stems,'systemStems':system,'allowed':stems+system,'labels':labels,'logo':'data:image/svg+xml;base64,'+base64.b64encode((ROOT/'vendor/logo.svg').read_bytes()).decode(),'licenses':'\n\n'.join(licenses)}
    (ROOT/'vendor/mappings.json').write_text(json.dumps({'stems':stems,'systemStems':system,'labels':labels},ensure_ascii=False,indent=2)+'\n')
    source=(ROOT/'src/shell.html').read_text()
    scripts=['window.MAKER_DATA='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';']
    for file in ['vendor/gifuct.min.js','src/formats.js','src/media.js','src/app.js']:
        text=(ROOT/file).read_text();subprocess.run(['node','--check',str(ROOT/file)],check=True)
        scripts.append(text)
    html=source.replace('<!-- EMBEDDED_SCRIPTS -->','\n'.join('<script>\n'+s.replace('</script','<\\/script')+'\n</script>' for s in scripts))
    dist=ROOT/'dist';dist.mkdir(exist_ok=True);target=dist/'cube-icon-delivery-maker.html';target.write_text(html)
    assert 'src="http' not in html and '<link rel="stylesheet"' not in html
    print(f'Built {target}: {target.stat().st_size:,} bytes, {len(stems)} desktop and {len(system)} system UI targets')
if __name__=='__main__':main()
