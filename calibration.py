"""Optional local measurements, never used as hardware settings."""
import json
from pathlib import Path


def estimates(tables, path=Path(__file__).with_name('calibration.local.json')):
    try:
        record = json.loads(path.read_text(encoding='utf8'))
        values = record['measured_dpi']
        if (tables == record['tables'] and isinstance(tables,list)
                and len(tables)==2 and all(len(row)==5 for row in tables)
                and isinstance(values,list) and len(values)==4
                and all(type(n) is int and 1 <= n <= 50000 for n in values)):
            return tuple(values)
    except (OSError,ValueError,TypeError,KeyError):
        pass
    return ()


def stage_label(stage, values):
    label = f'DPI-Stufe {stage}'
    if 1 <= stage <= len(values):
        number = format(values[stage-1], ',').replace(',', '.')
        label += f' · ca. {number} DPI (lokal gemessen)'
    return label
