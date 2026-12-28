from pathlib import Path
p = Path(__file__).resolve().parent
# Explicit UTF-8 bytes: the template has Thai text, and the Windows default codepage/newlines would break it.
read = lambda name: (p / name).read_bytes().decode('utf-8')
def build(template, scenario, engine, out):
    html = read(template).replace('__DEFAULT__', read(scenario)).replace('__ENGINE__', read(engine))
    (p / out).write_bytes(html.encode('utf-8'))
build('app_template.html', 'scenario.json', 'engine.js', 'Funding_Strategy_Lab.html')
build('app_v2_template.html', 'scenario_v2.json', 'engine_v2.js', 'Funding_Strategy_Lab_V2.html')
