from pathlib import Path
p = Path(__file__).resolve().parent
# Explicit UTF-8 bytes: the template has Thai text, and the Windows default codepage/newlines would break it.
read = lambda name: (p / name).read_bytes().decode('utf-8')
html = read('app_template.html').replace('__DEFAULT__', read('scenario.json')).replace('__ENGINE__', read('engine.js'))
(p / 'Funding_Strategy_Lab.html').write_bytes(html.encode('utf-8'))
