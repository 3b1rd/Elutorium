"""Validate the generated Mozilla configure dictionaries without executing config.status."""
import ast
import os
import sys
from pathlib import Path

values = {}
for stmt in ast.parse(Path(sys.argv[1]).read_text()).body:
    if isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Dict):
        if stmt.targets[0].id in ('defines', 'substs'):
            for key, value in zip(stmt.value.keys, stmt.value.values):
                if isinstance(value, ast.Constant):
                    values[key.value] = value.value

off = ['MOZ_WEBRTC', 'MOZ_WEBSPEECH', 'NS_PRINTING', 'MOZ_NORMANDY',
       'MOZ_PROFILE_MIGRATOR', 'MOZ_SERVICES_HEALTHREPORT', 'MOZ_UPDATER',
       'MOZ_CRASHREPORTER', 'MOZ_BACKGROUNDTASKS']
if os.getenv('ELUTORIUM_TEST_DRIVER') != '1':
    off.append('MOZ_WEBDRIVER')
errors = [name for name in off if values.get(name)]
for name, expected in {'MOZ_DISABLE_STARTUPCACHE':'1', 'MOZ_DEVTOOLS':'server',
                       'MOZ_PLACES':'1', 'MOZ_SANDBOX':'1'}.items():
    if values.get(name) != expected:
        errors.append(name)
if errors:
    sys.exit('Unexpected Gecko configuration: ' + ', '.join(errors))
print('Elutorium configure checks passed')
