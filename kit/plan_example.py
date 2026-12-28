"""An example street plan.  python kit/plan_draw.py kit/plan_example.py --out <folder>"""
from plan import Map


def cross():
    m = Map(1, "Crossroads", 160, 160, "worn", "Two streets, four blocks and a yard.", ["example"], "earth")
    m.road([(80, 0), (80, 160)])
    m.road([(0, 80), (160, 80)])
    m.row(12, 92, 18, "14e2 -4 12s2 -4 16e1")
    m.row(96, 92, 18, "16e1 -5 12x2 -4 14e2")
    m.yard(14, 16, 50, 46, 9, gates="NE")
    m.b(100, 20, 36, 24, 2, "e", "Depot")
    m.compound(94, 14, 50, 40, gates="NW")
    m.cars((72, 40, 90), (88, 120, 90), (40, 74))
    m.many("sandbags", [(70, 70), (92, 92)])
    m.trees_line((8, 68), (60, 68))
    m.entry(80, 6)
    return m


MAPS = [cross]
