"""维护商队、市场、工坊的状态；不读取文件或绘图。"""
from dataclasses import dataclass, field

@dataclass
class Lot:
    id: str
    channel: str
    amount: int
    unit_price: float

@dataclass
class Market:
    id: str
    lots: list[Lot] = field(default_factory=list)

    def offers(self):
        return (lot for lot in self.lots if lot.amount > 0)

    def prune(self):
        self.lots[:] = list(self.offers())

@dataclass
class Caravan:
    market: str
    lot: Lot
    departure: int
    arrival: int
    path: tuple[str, ...]

@dataclass(frozen=True)
class Order:
    id: str
    start: int
    deadline: int
    budget: int

@dataclass
class Workshop:
    id: str
    site: str
    queue: list[Order] = field(default_factory=list)
