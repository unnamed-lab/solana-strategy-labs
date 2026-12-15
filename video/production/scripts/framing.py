"""Make lossless editorial close-ups from the original Playwright frames."""
from pathlib import Path
import subprocess

source = Path(__file__).resolve().parents[1] / 'project/assets/screens'
output = source.parent / 'details'
output.mkdir(exist_ok=True)

# Unscaled pixel coordinates in the source. Keep the surrounding panel padding.
cuts = {
    'workspace': ('lab', 0, 0, 1848, 500),
    'selection': ('pool', 300, 330, 1188, 605),
    'starters': ('starter', 300, 194, 1188, 328),
    'identity': ('details', 286, 12, 1214, 516),
    'period': ('history', 300, 478, 1188, 360),
    'indicators': ('entry', 300, 186, 796, 146),
    'entry': ('entry', 300, 348, 900, 507),
    'exit': ('exit', 300, 348, 900, 507),
    'sizing': ('risk', 300, 186, 1188, 310),
    'eligibility': ('validated', 300, 194, 1188, 430),
    'proof': ('validated', 300, 624, 1188, 301),
    'fees': ('costs', 300, 510, 1188, 355),
    'ready': ('review', 1136, 194, 692, 377),
    'outcome': ('result', 294, 18, 1536, 390),
    'metrics': ('result', 300, 562, 1528, 164),
    'generation': ('generator', 0, 0, 771, 299),
    'seed': ('generated', 0, 302, 832, 240),
    'transport': ('inspection', 0, 542, 951, 163),
    'pattern': ('inspection', 720, 56, 808, 404),
    # Cut on gutters, not through the neighbouring steps or a partial field.
    'lab-rail': ('lab', 0, 0, 1050, 420),
    'pool-card': ('pool', 300, 330, 1188, 586),
    'editor-nav': ('details', 290, 12, 1548, 160),
    'editor-name': ('details', 300, 186, 1188, 337),
    'range': ('history', 300, 518, 1188, 320),
    'rule-in': ('entry', 300, 565, 900, 290),
    'rule-out': ('exit', 300, 565, 900, 290),
    'run': ('review', 1508, 194, 320, 377),
    'scenario': ('generated', 0, 0, 771, 299),
    'event': ('inspection', 720, 56, 808, 392),
    'returns': ('result', 300, 562, 764, 82),
}
for name, (original, x, y, w, h) in cuts.items():
    if (output / f'{name}.png').is_file():
        continue
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(source/f'{original}.png'),
                    '-vf',f'crop={w}:{h}:{x}:{y}:exact=1','-frames:v','1','-update','1',
                    str(output/f'{name}.png')],check=True)
