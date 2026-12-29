"""Reviewed USB definitions only. Adding a model grants discovery only."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    name: str
    vendor: int
    product: int
    category: str

    @property
    def usb_id(self):
        return f'{self.vendor:04x}:{self.product:04x}'


def registry(*models):
    result = {}
    for model in models:
        if model.usb_id in result:
            raise ValueError(f'Duplicate USB ID {model.usb_id}')
        result[model.usb_id] = model
    return result


from .kone_ii import KONE
from .vulcan_ii_max import VULCAN

MODELS = registry(KONE, VULCAN)
