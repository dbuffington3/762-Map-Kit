"""Invented businesses, many to a trade.  A battle map takes its own sixteen from here (the same ones every time it
is built), so that towns do not share their shop fronts.  Add as many as you like."""
import zlib

POOL = {
    'PANADERIA': ['PANADERIA LA ESQUINA', 'PANADERIA EL TRIGAL', 'PANADERIA DON CHUCHO', 'PANADERIA LA ESPIGA',
                  'PANADERIA SAN ROQUE', 'PANADERIA LA CANASTA', 'PANADERIA EL HORNITO', 'PANADERIA LAS DELICIAS'],
    'FARMACIA': ['FARMACIA CENTRAL', 'FARMACIA LA SALUD', 'FARMACIA SANTA LUCIA', 'FARMACIA EL PROGRESO',
                 'FARMACIA SAN JUDAS', 'FARMACIA NUEVA', 'FARMACIA LA MERCED', 'FARMACIA DEL PARQUE'],
    'BAR': ['BAR EL LORO', 'BAR LA ULTIMA', 'BAR EL TIBURON', 'BAR LA PALMERA', 'BAR EL GATO NEGRO',
            'BAR LOS COMPADRES', 'BAR LA SIRENA', 'BAR EL OASIS'],
    'FERRETERIA': ['FERRETERIA DEL PUEBLO', 'FERRETERIA EL MARTILLO', 'FERRETERIA LA LLAVE',
                   'FERRETERIA HERMANOS PAZ', 'FERRETERIA EL TORNILLO', 'FERRETERIA CONSTRUYA'],
    'TIENDA': ['TIENDA LA ESTRELLA', 'TIENDA DONA ROSA', 'TIENDA EL AHORRO', 'TIENDA LA BENDICION',
               'TIENDA LOS PRIMOS', 'PELUQUERIA EL ESTILO', 'PELUQUERIA DON BETO', 'ZAPATERIA EL PASO',
               'ZAPATERIA LA HORMA', 'HELADERIA POLO NORTE', 'HELADERIA LA NEVADA', 'DISCOS LA CUMBIA',
               'RADIOS Y DISCOS EL SON'],
    'HOTEL': ['HOTEL MIRADOR', 'HOTEL LAS PALMAS', 'HOTEL BRISA DEL MAR', 'HOTEL COLONIAL', 'HOTEL EL DESCANSO',
              'HOTEL PARAISO', 'HOTEL LA ESTACION'],
    'CAFE': ['CAFE LA PLAZA', 'CAFE EL GRANO', 'CAFE DONA INES', 'CAFE LA TERTULIA', 'CAFE AROMA',
             'CAFE EL MADRUGADOR', 'CAFE LA CUMBRE'],
    'CANTINA': ['CANTINA EL GALLO', 'CANTINA LA HERRADURA', 'CANTINA EL ARRIERO', 'CANTINA LA CUEVA',
                'CANTINA EL REGRESO', 'CANTINA LOS GALLOS'],
    'COLMADO': ['COLMADO EL MUELLE', 'COLMADO LA MAREA', 'COLMADO EL FARO', 'COLMADO DON PEPE',
                'ABASTO LA ECONOMIA', 'ABASTO EL TRIUNFO', 'PESCADERIA LA RED', 'PESCADERIA EL ANZUELO'],
    'TALLER': ['TALLER MECANICO', 'TALLER EL PISTON', 'TALLER HERMANOS LUGO', 'TALLER LA BUJIA',
               'TALLER EL CHINO', 'TALLER TRES RUEDAS'],
    'CARNICERIA': ['CARNICERIA EL NOVILLO', 'CARNICERIA LA RES', 'CARNICERIA DON TORO', 'CARNICERIA EL CORRAL',
                   'CARNICERIA LA HACIENDA'],
    'CERVEZA': ['CERVEZA CUMBRE', 'CERVEZA LA PERLA', 'CERVEZA TIGRE REAL', 'CERVEZA COSTERA',
                'CERVEZA EL CAPITAN'],
    'CINE': ['CINE REX', 'CINE IMPERIAL', 'CINE ROYAL', 'CINE AVENIDA', 'CINE LUX', 'CINE METROPOL'],
}
MORE = {
    'PANADERIA': ['PANADERIA EL BUEN SABOR', 'PANADERIA LA MOLIENDA', 'PANADERIA DOS HERMANAS'],
    'FARMACIA': ['FARMACIA SAN RAFAEL', 'FARMACIA LA CRUZ VERDE', 'FARMACIA DEL PUERTO'],
    'BAR': ['BAR EL MARINERO', 'BAR LA ESQUINITA', 'BAR EL COCODRILO', 'BAR LUNA LLENA'],
    'FERRETERIA': ['FERRETERIA EL CLAVO', 'FERRETERIA LA UNION', 'FERRETERIA SAN JOSE'],
    'TIENDA': ['TIENDA EL BARATILLO', 'PELUQUERIA LA TIJERA', 'ZAPATERIA CAMINO REAL', 'HELADERIA EL COPITO',
               'DISCOS LA ROCKOLA', 'RADIOS LA ANTENA'],
    'HOTEL': ['HOTEL EL MIRADOR VIEJO', 'HOTEL SIERRA AZUL', 'HOTEL CENTRAL'],
    'CAFE': ['CAFE DOS AMIGOS', 'CAFE EL PORTAL', 'CAFE LA ESTACION'],
    'CANTINA': ['CANTINA EL TORO BRAVO', 'CANTINA LA ADELITA', 'CANTINA EL ULTIMO TRAGO'],
    'COLMADO': ['COLMADO LA CONFIANZA', 'ABASTO SAN MARTIN', 'PESCADERIA MAR AZUL'],
    'TALLER': ['TALLER EL TUERCA', 'TALLER LOS MORALES', 'TALLER SAN CRISTOBAL'],
    'CARNICERIA': ['CARNICERIA LA VAQUITA', 'CARNICERIA SAN ISIDRO'],
    'CERVEZA': ['CERVEZA LA SERRANA', 'CERVEZA FARO ROJO'],
    'CINE': ['CINE COLON', 'CINE VARIEDADES'],
}
for _trade, _names in MORE.items():
    POOL[_trade] += _names
KEEP = {'GASOLINA', 'BANCO', 'MUNICIPIO', 'PALACIO'}           # one of each in the whole country


def extras(have, count):
    """`count` more businesses, a trade at a time in turn, none of them already in `have`."""
    out, lists = [], [[n for n in names if n not in have] for trade, names in sorted(POOL.items())]
    k = 0
    while len(out) < count and any(k < len(names) for names in lists):
        out += [names[k] for names in lists if k < len(names)][:count - len(out)]
        k += 1
    return out


def for_map(signs, map_name, taken=()):
    """`signs` with every ordinary business replaced by one of the same trade, chosen by the map's name."""
    out = []
    for i, name in enumerate(signs):
        trade = next((w for w in name.split() if w in POOL), None)
        if trade is None or KEEP & set(name.split()):
            out.append(name)
            continue
        free = [n for n in POOL[trade] if n not in taken and n not in out] or [name]
        out.append(free[zlib.crc32(('%s:%d' % (map_name, i)).encode()) % len(free)])
    return out
