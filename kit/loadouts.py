"""What enemy soldiers carry, by kind of soldier and by the game's level.

Every man gets a gun with three to five spare magazines; many have a sidearm, body armour and a helmet, which get
better as the game's level rises; a few have a grenade or a bandage.  In each squad one or two men are "rich": they
carry the best gun of the table with a sight, a laser or a light, and better armour.  They are what makes searching
the dead worth it.

    files = {'Data/InventoryINI/' + name: data}         from   name, data = file(stock, Kit('army', rich=1.0))
    kits = assign([(key, men, team, role)], 'army')     which squad member is the rich one

An inventory file holds a list for each of the game's 16 levels, and several lists for each level of which every man
gets one by chance (docs/PIPELINE.md, "What enemies carry").  So one file serves every squad of a kind: the files are
named after the table, not the map.  loadout_check.py checks every name, magazine, sight and pocket against the
player's own game, and reckons what the kits sell for.
"""
import collections
import random
import zlib

import inventory as inv

LEVELS = ((1, 2), (3, 4), (5, 7), (8, 10), (11, 16))        # the game levels of the five tiers
LISTS = 12                                                  # lists per level; each man gets one of them by chance
SQUAD_RICH = ((1, 1), (5, 2))                               # a squad of 1 or more has 1 rich man, of 5 or more has 2
RICH_SMALLEST = 3                                           # a lone pair does not count as a squad worth a rich man
GRENADE, BANDAGE = 0.25, 0.25                               # the chance that a man who may have one does

# --- guns: (weapon, magazine in it, spare magazine, how many spares, what is fitted) ----------------------------------

SHELLS = 'Ammo box (00 Buckshot)'
AK, M16, MINI = 'Rifle ammo clip (AK 7.62/30)', 'Rifle ammo clip (M16/30)', 'Rifle ammo clip (Mini-14/20)'
UZI, MP5 = 'SMG ammo clip (UZI/32)', 'SMG ammo clip (M5/30)'
LASER, LIGHT = 'Surefire CUS Laser Sight (BM)', 'Surefire CUS Flashlight (BM)'
LASER_RAIL, LIGHT_RAIL = 'Surefire CUS Laser Sight (WR)', 'Surefire CUS Flashlight (WR)'


def _gun(weapon, magazine, spares, *fitted, spare=None):
    return {'weapon': weapon, 'magazine': magazine, 'spare': spare or magazine, 'spares': spares, 'fitted': fitted}


GUNS = {
    # submachine guns
    'sterling': _gun('Submachine-gun Sterling L2A3 (9mm)', 'SMG ammo clip (L2A3/34)', 4),
    'm3': _gun('Submachine-gun M3A1 (.45 ACP)', 'SMG ammo clip (M3A1/30)', 3),
    'uzi': _gun('Submachine-gun UZI (9mm)', UZI, 4),
    'miniuzi': _gun('Submachine-gun Mini UZI (9mm)', 'SMG ammo clip (UZI/25)', 4),
    'mp5': _gun('Submachine-gun HK MP5A5 (9mm)', MP5, 4),
    'ump': _gun('Submachine-gun HK UMP45 (.45 ACP)', 'SMG ammo clip (UMP45/30)', 4),
    'p90': _gun('Submachine-gun FN P90 TR (5.7mm)', 'SMG ammo clip (P90/50)', 4, 'Collimator Aimpoint Comp M (WR)'),
    # shotguns
    'coach': _gun('Shotgun CoachGun (12ga)', 'Shotgun ammo clip (CoachGun/2)', 4, spare=SHELLS),
    'ithaca': _gun('Shotgun Ithaca 37 (12ga)', 'Shotgun ammo clip (m870/4)', 4, spare=SHELLS),
    'm870': _gun('Shotgun Remington M870 Express (12ga)', 'Shotgun ammo clip (m870/4)', 4, spare=SHELLS),
    'm870p': _gun('Shotgun Remington M870 Magnum Police (12ga)', 'Shotgun ammo clip (m870/7)', 5, spare=SHELLS),
    # rifles
    'kar98': _gun('Rifle Mauser Kar98k (7.92x57mm)', 'Rifle clip (Kar98k/5)', 3, spare='Ammo box (7.92x57)'),
    'sks': _gun('Carabine SKS (7.62x39mm)', 'Sniper rifle sks clip (SKS/10)', 3, spare='Ammo box 7.62x39 Norinco'),
    'mini14': _gun('Carabine Mini14 (5.56mm)', MINI, 4),
    'type56': _gun('Assault Rifle Type 56 (7.62x39mm)', AK, 3),
    'ak47': _gun('Assault Rifle AK-47 (7.62x39mm)', AK, 3),
    'akm': _gun('Assault Rifle AKM (7.62x39mm)', AK, 4),
    'ak103': _gun('Assault Rifle AK-103 (7.62x39mm)', 'Plastic rifle ammo clip (AK 7.62/30)', 4),
    'fal': _gun('Assault Rifle FN FAL 50.00 (7.62x51mm)', 'Rifle ammo clip (FN FAL/20)', 4),
    'm16a1': _gun('Assault Rifle M16A1 (5.56mm)', 'Rifle ammo clip (M16/20)', 4),
    'm16a2': _gun('Assault Rifle M16A2 (5.56mm)', M16, 4),
    'galil': _gun('Assault Rifle Galil SAR (5.56mm)', 'Galil clip 5.56', 4),
    'commando': _gun('Assault Rifle Colt Commando 733', M16, 4),
    'm4': _gun('Assault Rifle M4A1 (5.56mm)', M16, 4),
    'g36': _gun('Assault Rifle G36KE (5.56mm)', 'Rifle ammo clip (G36/30)', 4),
    # the rich men's: a sight, and a laser or a light
    'uzi_rich': _gun('Submachine-gun UZI (9mm)', UZI, 5),
    'm870_light': _gun('Shotgun Remington M870 Magnum Police (12ga)', 'Shotgun ammo clip (m870/7)', 5, LIGHT_RAIL,
                       spare=SHELLS),
    'mp5_dot': _gun('Submachine-gun HK MP5A5 (9mm)', MP5, 5, 'Collimator Aimpoint Comp ML XD (MP5)'),
    'mini14_dot': _gun('Carabine Mini14 (5.56mm)', 'Rifle ammo clip (Mini-14/30)', 5,
                       'Collimator Aimpoint Comp M (Mini14)', LIGHT),
    'mini14_acog': _gun('Carabine Mini14 (5.56mm)', 'Rifle ammo clip (Mini-14/30)', 5,
                        'Optical Sight ACOG 4x32 (Mini14)', LASER),
    'akm_light': _gun('Assault Rifle AKM (7.62x39mm)', AK, 4, LIGHT),
    'akmn_cobra': _gun('Assault Rifle AKMN (7.62x39mm)', AK, 5, "Collimator EKP-8-02 'Cobra' (AK)", LIGHT),
    'ak103_holo': _gun('Assault Rifle AK-103 (7.62x39mm)', 'Plastic rifle ammo clip (AK 7.62/30)', 5,
                       'EOTech Holosight 552 (AK)', LASER),
    'fal_laser': _gun('Assault Rifle FN FAL 50.00 (7.62x51mm)', 'Rifle ammo clip (FN FAL/20)', 5, LASER),
    'm16a1_dot': _gun('Assault Rifle M16A1 (5.56mm)', M16, 4, 'Collimator M68 CCO (M16)'),
    'm16a2_acog': _gun('Assault Rifle M16A2 (5.56mm)', M16, 5, 'Optical Sight ACOG 4x32 (M16)', LIGHT),
    'galil_acog': _gun('Assault Rifle Galil SAR (5.56mm)', 'Galil clip 5.56', 5, 'Optical Sight ACOG 4x32 (Galil)', LASER),
    'commando_dot': _gun('Assault Rifle Colt Commando 733', M16, 5, 'Collimator M68 CCO (M16)', LASER),
    'm4_holo': _gun('Assault Rifle M4A1 RIS (5.56mm)', M16, 5, 'EOTech Holosight 552 (WR)', LASER_RAIL, LIGHT_RAIL),
    'm4_acog': _gun('Assault Rifle M4A1 RIS (5.56mm)', M16, 5, 'Optical Sight ACOG 4x32 (WR)', LASER_RAIL, LIGHT_RAIL),
    'g36_holo': _gun('Assault Rifle G36KE (5.56mm)', 'Rifle ammo clip (G36/30)', 5, 'EOTech Holosight 552 (G36)',
                     LASER_RAIL, LIGHT_RAIL),
    'scar_acog': _gun('Assault Rifle SCAR-L Std (5.56mm)', M16, 5, 'Optical Sight ACOG 4x32 (WR)',
                      'Surefire CUS IR-Laser Sight (WR)', LIGHT_RAIL),
    # sidearms
    'tt': _gun('Pistol TT-33 (7.62x25mm)', 'Pistol clip (TT-33/8)', 2),
    'pm': _gun('Pistol PM (9x18mm)', 'Pistol clip (PM/8)', 2),
    'browning': _gun('Pistol Browning-hp (9mm)', 'Pistol clip (Browning-hp/13)', 2),
    'm1911': _gun('Pistol M.1911 A1 (.45 ACP)', 'Pistol clip (Colt/7)', 2),
    'm9': _gun('Pistol Beretta M9 (9mm)', 'Pistol clip (Beretta M9/15)', 2),
    'glock': _gun('Pistol Glock 17 (9mm)', 'Pistol clip (Glock 17/17)', 2),
    'glock_light': _gun('Pistol Glock 17 (9mm)', 'Pistol clip (Glock 17/17)', 2, 'Insight M3 Tactical Flashlight (WR)'),
    'glock_laser': _gun('Pistol Glock 17 (9mm)', 'Pistol clip (Glock 17/17)', 2, LASER_RAIL),
    'usp_laser': _gun('Pistol USP (9mm)', 'Pistol clip (USP/15)', 2, 'Surefire CUS Laser Sight (HK)'),
}
LONG_GUNS = ('kar98', 'sks', 'mini14', 'type56', 'ak47', 'akm', 'ak103', 'fal', 'm16a1', 'm16a2', 'galil', 'commando',
             'm4', 'g36')                                   # what a post that needs reach ("role": "rifle") may get
RICH_LONG_GUNS = ('akmn_cobra', 'm4_holo', 'scar_acog')     # rich men's that have no plain twin above
GIVEN_ROLES = ('marksman', 'machinegunner')                 # posts that keep the gun their role names
PISTOLS = ('tt', 'pm', 'browning', 'm1911', 'm9', 'glock', 'glock_light', 'glock_laser', 'usp_laser')

VESTS = {1: 'Tactical Armor Vest M100', 2: 'Tactical Armor Vest M200', 3: 'Tactical Armor Vest M300',
         5: 'Tactical Armor Vest M500'}
HELMETS = {'steel': 'Steel Helmet', 'm1': 'Helmet M1', 'pasgt': 'Helmet PASGT', 'kevlar': 'Kevlar Helmet',
           'mich': 'MICH Helmet', 'titan': 'Titanium Helmet M100'}
GRENADES = {'rgd': 'Offensive Hand Grenade RGD-5', 'm67': 'Offensive Hand Grenade M67', 'f1': 'Defensive Hand Grenade F-1'}
BANDAGE_KIT, NIGHT_GOGGLES = 'Field Paramedic Kit', 'PVS-7B'

# --- the tables ------------------------------------------------------------------------------------------------------


def _tier(guns, rich, sidearm, vest=(None, 0), helmet=(None, 0), rich_vest=None, rich_helmet=None, rich_side=None,
          grenade=None, goggles=0):
    """One tier.  guns, rich: names from GUNS, each as likely as the next; write one twice to make it likelier.
    sidearm: (name, share of the men).  vest, helmet: (name, share of the men).  rich men always wear theirs."""
    return {'guns': guns.split(), 'rich': rich.split(), 'sidearm': sidearm, 'vest': vest, 'helmet': helmet,
            'rich_vest': rich_vest or vest[0], 'rich_helmet': rich_helmet, 'rich_side': rich_side or sidearm[0],
            'grenade': grenade, 'goggles': goggles}


TABLES = {
    # police and gendarmes: pistols on every belt, shotguns and carbines, armour early
    'police': (
        _tier('m870 mini14 uzi ithaca', 'm870_light mini14_dot', ('m9', 1), (1, .5), rich_vest=2, rich_side='glock_light'),
        _tier('m870 mini14 uzi mp5', 'm870_light mp5_dot', ('m9', 1), (1, .8), ('m1', .25), 2, 'm1', 'glock_light'),
        _tier('m870p mini14 mp5 m16a1', 'mp5_dot m16a2_acog', ('glock', 1), (2, .9), ('m1', .5), 3, 'pasgt',
              'glock_light', 'm67'),
        _tier('m870p mp5 m16a2 m16a2', 'm16a2_acog m4_holo', ('glock', 1), (3, 1), ('pasgt', .75), 3, 'kevlar',
              'glock_laser', 'm67'),
        _tier('mp5 m16a2 m4 m4', 'm4_holo m4_acog', ('glock', 1), (3, 1), ('kevlar', 1), 5, 'mich', 'usp_laser', 'm67'),
    ),
    # soldiers: rifles and helmets from the start
    'army': (
        _tier('m16a1 m16a1 sterling fal', 'm16a1_dot', ('browning', .25), (1, .4), ('steel', .8), 2, 'm1', None, 'm67'),
        _tier('m16a1 m16a1 fal uzi', 'm16a1_dot fal_laser', ('browning', .25), (1, .7), ('steel', .9), 2, 'm1', 'm9', 'm67'),
        _tier('m16a2 m16a2 fal', 'm16a2_acog fal_laser', ('browning', .3), (2, .9), ('m1', 1), 3, 'pasgt', 'm9', 'm67'),
        _tier('m16a2 m16a2 galil fal', 'galil_acog m16a2_acog', ('m9', .4), (3, 1), ('pasgt', 1), 5, 'kevlar', 'm9', 'f1'),
        _tier('m16a2 galil m4', 'm4_acog galil_acog', ('m9', .5), (3, 1), ('kevlar', 1), 5, 'mich', 'glock_laser', 'f1'),
    ),
    # a company's own guards: money spent on everything; the first with lasers, lights and sights
    'security': (
        _tier('uzi mp5 mini14 miniuzi', 'mp5_dot mini14_acog', ('glock', .7), (1, .8), rich_vest=2, rich_helmet='m1',
              rich_side='glock_light'),
        _tier('mp5 mp5 mini14 commando', 'mp5_dot commando_dot', ('glock', .8), (2, .9), ('m1', .3), 3, 'pasgt',
              'glock_laser', 'm67'),
        _tier('mp5 commando m4', 'm4_holo m4_acog', ('glock', 1), (3, 1), ('pasgt', .6), 3, 'kevlar', 'glock_laser',
              'm67', .15),
        _tier('ump m4 m4 g36', 'm4_acog g36_holo p90', ('glock', 1), (3, 1), ('kevlar', .8), 5, 'mich', 'usp_laser',
              'm67', .25),
        _tier('m4 g36 g36', 'g36_holo scar_acog', ('glock', 1), (5, 1), ('mich', 1), 5, 'titan', 'usp_laser', 'f1', .3),
    ),
    # bandits: whatever they could steal
    'bandits': (
        _tier('coach sterling uzi ithaca', 'akm_light', ('tt', .5), (1, .1), rich_vest=1, rich_side='m1911'),
        _tier('coach uzi sks ak47', 'akm_light', ('tt', .6), (1, .25), rich_vest=1, rich_side='m1911', grenade='rgd'),
        _tier('m870 uzi ak47 ak47', 'akmn_cobra akm_light', ('browning', .6), (1, .4), ('steel', .15), 2, 'm1', 'm1911', 'rgd'),
        _tier('akm akm fal m870p', 'akmn_cobra fal_laser', ('browning', .7), (2, .6), ('steel', .3), 3, 'm1', 'm9', 'f1'),
        _tier('akm ak103 fal', 'ak103_holo akmn_cobra', ('browning', .8), (2, .8), ('m1', .5), 3, 'pasgt', 'm9', 'f1'),
    ),
    # a militia: old rifles, few pistols, little armour
    'militia': (
        _tier('kar98 sks coach sterling', 'akm_light', ('pm', .3), (1, .1), rich_vest=1, rich_side='pm'),
        _tier('sks type56 type56 sterling', 'akm_light', ('pm', .4), (1, .2), ('steel', .2), 1, 'steel', 'tt', 'rgd'),
        _tier('type56 ak47 akm sks', 'akmn_cobra akm_light', ('tt', .4), (1, .4), ('steel', .4), 2, 'steel', 'browning', 'rgd'),
        _tier('akm akm ak47 fal', 'akmn_cobra', ('tt', .5), (2, .6), ('steel', .6), 2, 'm1', 'browning', 'f1'),
        _tier('akm ak103 fal', 'ak103_holo akmn_cobra', ('browning', .5), (2, .8), ('m1', .7), 3, 'pasgt', 'browning', 'f1'),
    ),
    # night watchmen and union men: pistols' and shotguns' world for a long time
    'watchmen': (
        _tier('ithaca coach m3 m870', 'm870_light', ('browning', .7), (1, .1), rich_vest=1),
        _tier('ithaca m870 m3 sks', 'm870_light mini14_dot', ('browning', .7), (1, .3), rich_vest=1, rich_side='m1911'),
        _tier('m870 mini14 uzi', 'mini14_dot', ('browning', .8), (1, .5), ('steel', .2), 2, 'm1', 'm1911'),
        _tier('m870p mini14 m16a1 uzi', 'mini14_acog m16a1_dot', ('browning', .8), (2, .7), ('steel', .3), 2, 'm1', 'm9'),
        _tier('m16a1 m16a2 mp5', 'm16a2_acog', ('m9', .8), (2, .9), ('m1', .5), 3, 'pasgt', 'm9', 'm67'),
    ),
    # doormen and a syndicate's gunmen: short guns that go under a coat, good pistols
    'doormen': (
        _tier('miniuzi uzi m870 m3', 'uzi_rich m870_light', ('m1911', 1), (1, .3), rich_vest=2, rich_side='glock_laser'),
        _tier('miniuzi uzi mp5 m870', 'mp5_dot', ('m1911', 1), (1, .5), rich_vest=2, rich_side='glock_laser'),
        _tier('mp5 mp5 uzi m870p', 'mp5_dot commando_dot', ('glock', 1), (2, .7), rich_vest=3, rich_side='glock_laser'),
        _tier('mp5 ump commando', 'commando_dot m4_holo', ('glock', 1), (3, .8), ('m1', .2), 3, 'pasgt', 'usp_laser', 'm67'),
        _tier('ump commando m4', 'm4_holo p90', ('glock', 1), (3, 1), ('pasgt', .4), 5, 'kevlar', 'usp_laser', 'm67'),
    ),
}
for _rows in TABLES.values():
    assert len(_rows) == len(LEVELS)

# what sizes the packer reckons with, in squares; loadout_check.py compares them with the item pictures
SIZES = collections.defaultdict(lambda: (1, 2))
SIZES.update({name: (1, 1) for name in (SHELLS, 'Ammo box (7.92x57)', 'Ammo box 7.62x39 Norinco', BANDAGE_KIT,
                                        'Offensive Hand Grenade M67', 'Rifle ammo clip (M14/10)',
                                        'Rifle ammo clip (Dragunov/10)')})
SIZES.update({GUNS[p]['spare']: (1, 1) for p in PISTOLS})
SIZES.update({name: (2, 2) for name in ('Machinegun box (MG3/50)', 'Machinegun box (RPD/100)',
                                        'Minimi mag (Minimi 5.56/100)', 'Ammo box (PKM 7.62/100)')})
# spare ammunition for the guns a post is given by its role; three boxes of a hundred are as many as a man can hold
ROLE_SPARES = collections.defaultdict(lambda: 5)
ROLE_SPARES.update({'machinegunner': 3})

Kit = collections.namedtuple('Kit', 'table rich role gun')  # rich: share of the men; gun: (weapon, magazine, scope)
Kit.__new__.__defaults__ = (0.0, None, None)


# --- building ----------------------------------------------------------------------------------------------------------

def _fittings(block):
    """(index of the count, [the tokens of each thing fitted]) of a weapon."""
    k = block.index('AddonsCount')
    out, i = [], k + 2
    for _ in range(int(block[k + 1])):
        depth, j = 0, i
        while True:
            if block[j] == 'SpecificData':
                depth += 1
            elif block[j] == 'Used':
                depth -= 1
                if not depth:
                    break
            j += 1
        out.append(block[i:j + 4])
        i = j + 4
    return k, out, i


def _named(fitting):
    return fitting[fitting.index('Name') + 1].strip('"')


class Maker:
    """Cuts items out of the player's own inventory files for the tables above."""

    def __init__(self, stock):
        self.stock, self.kept, self.usual = stock, {}, {}

    def ammunition(self, magazine):
        """The rounds the game puts in this magazine most often, so nobody gets armour-piercing ones by accident."""
        if magazine not in self.usual:
            count = collections.Counter(block[k - 1].strip('"') for block in self.stock.blocks.get(magazine, [])
                                        for k in range(2, len(block) - 1)
                                        if block[k] == 'SpecificData' and block[k + 1] == 'AmmoInfo')
            # names in other than Latin letters are spelt differently by some mods, and an unknown name stops the game
            good = [n for n, _ in count.most_common() if not n.lower().startswith('defect')
                    and 'faulty' not in n.lower() and n.isascii()]
            self.usual[magazine] = good[0] if good else None
        return self.usual[magazine]

    def _one_load(self, block, magazine):
        """Only one kind of round in the magazine, the usual one, and as many as it takes."""
        rounds, usual = self.stock.full.get(magazine), self.ammunition(magazine)
        k = block.index('BulletsCount')
        if block[k + 1] != '1':
            raise SystemExit('%s: every copy of it in the game is loaded with mixed rounds' % magazine)
        if usual:
            block[block.index('Name', k) + 1] = '"%s"' % usual
        if rounds:
            block[block.index('RoundsLeft', k) + 1] = str(rounds)

    def item(self, name):
        """A magazine, a box, armour, a grenade..."""
        if name not in self.kept:
            found = self.stock.blocks.get(name)
            if not found:
                raise SystemExit('the game has no inventory file holding %r to copy it from' % name)
            single = [b for b in found if 'BulletsCount' not in b or b[b.index('BulletsCount') + 1] == '1'
                      or 'AmmoInfo' not in b]
            block = list(min(single or found, key=len))
            if 'AmmoInfo' in block:
                self._one_load(block, name)
            self.kept[name] = block
        return inv.Item(list(self.kept[name])).at(0, 0)

    def gun(self, weapon, magazine, fitted=()):
        """A loaded gun with its own stock, and these things fitted to it."""
        key = (weapon, magazine, tuple(fitted))
        if key not in self.kept:
            found = [b for b in self.stock.blocks.get(weapon, []) if not magazine or inv._magazine(b) == magazine]
            found = [b for b in found if b[b.index('BulletsCount') + 1] == '1']
            if not found:
                raise SystemExit('the game never puts %r in %r' % (magazine, weapon))

            def parts(block):                       # the stock and the carrying handle are fitted parts too
                own = [f for f in _fittings(block)[1] if 'butt' in _named(f).lower()
                       or ('handle' in _named(f).lower() and not fitted)]
                return own
            block = list(max(found, key=lambda b: (len(parts(b)), -len(b))))
            own = parts(block)
            self._one_load(block, inv._magazine(block))
            k, _, end = _fittings(block)
            out = [str(len(own) + len(fitted))] + [t for f in own for t in f]
            for name in fitted:
                out += ['0', '0', '8', 'Name', '"%s"' % name, 'SpecificData', 'AddonInfo', 'Resource', '1',
                        'BulletsCount', '0', 'MasterBone', '-1', 'EndOfSpecificData', 'Used', '0', 'Prob', '1']
            block[k + 1:end] = out
            self.kept[key] = block
        return inv.Item(list(self.kept[key])).at(0, 0)


def chance(item, share):
    """The item with a chance of being there; the game rolls it for each man."""
    tokens = list(item.tokens)
    tokens[-1] = '%g' % share
    return inv.Item(tokens)


# where things go: (what holds it, its pocket, columns, rows), in the order they are filled
LEGS = [(None, inv.LEG_LEFT, 2, 2), (None, inv.LEG_RIGHT, 2, 2)]
CARRIER = [('VestNew', inv.VEST_MAIN, 3, 2), ('VestNew', inv.VEST_LEFT, 1, 2), ('VestNew', inv.VEST_RIGHT, 1, 2)]
CARRIER += [('VestNew', n, 1, 1) for n in inv.VEST_SMALL]
POUCH = [('Ammo Cartouche6', n, 1, 1) for n in inv.POUCH]
CLIP_POCKET = [('Basic Belt', inv.BELT_CLIP, 1, 2)]


class Pack:
    """The man's pockets.  add() puts a thing in the first place with room and never drops one: it stops instead."""

    def __init__(self, who):
        self.who, self.held, self.taken = who, collections.defaultdict(list), collections.defaultdict(set)

    def add(self, item, size, places):
        for holder, pocket, columns, rows in places:
            for y in range(rows - size[1] + 1):
                for x in range(columns - size[0] + 1):
                    squares = {(x + a, y + b) for a in range(size[0]) for b in range(size[1])}
                    if not squares & self.taken[holder, pocket]:
                        self.taken[holder, pocket] |= squares
                        self.held[holder, pocket].append(item.at(x, y))
                        return
        raise SystemExit('%s: no room left for %s' % (self.who, inv._name(item.tokens)))

    def worn(self, stock):
        out, inside = {}, collections.defaultdict(dict)
        for (holder, pocket), items in self.held.items():
            (inside[holder] if holder else out)[pocket] = items
        if 'Ammo Cartouche6' in inside:
            pins = {inv.BELT_POUCH: stock.container('Ammo Cartouche6', inside['Ammo Cartouche6'])}
        else:
            pins = None
        if inside.get('Basic Belt') or pins:
            out[inv.WAIST] = stock.container('Basic Belt', inside.get('Basic Belt'), pins)
        if 'VestNew' in inside:
            out[inv.VEST] = stock.container('VestNew', inside['VestNew'])
        return out


def soldier(maker, tier, gun, sidearm=None, vest=None, helmet=None, grenade=None, goggles=0, who='', bandage=BANDAGE):
    """What one man wears, for Stock.body: gun and sidearm are entries like those of GUNS."""
    pack, things = Pack(who), SIZES
    pack.held[None, inv.HANDS].append(maker.gun(gun['weapon'], gun['magazine'], gun['fitted']))
    size = things[gun['spare']] if gun['spares'] else None
    small = size == (1, 1)
    for _ in range(gun['spares']):
        pack.add(maker.item(gun['spare']), size, (POUCH if small else []) + LEGS + CARRIER)
    if sidearm:
        pack.held['Basic Belt', inv.BELT_HOLSTER].append(maker.gun(sidearm['weapon'], sidearm['magazine'],
                                                                   sidearm['fitted']))
        for _ in range(sidearm['spares']):
            pack.add(maker.item(sidearm['spare']), things[sidearm['spare']], CLIP_POCKET + POUCH)
    if vest:
        pack.held[None, inv.TORSO].append(maker.item(VESTS[vest]))
    if helmet:
        pack.held[None, inv.HEAD].append(maker.item(HELMETS[helmet]))
    if goggles:
        pack.held[None, inv.FACE].append(chance(maker.item(NIGHT_GOGGLES), goggles))
    if grenade:
        name = GRENADES[grenade]
        pack.add(chance(maker.item(name), GRENADE), things[name], POUCH + LEGS + CARRIER if things[name] == (1, 1)
                 else LEGS + CARRIER)
    if bandage:
        pack.add(chance(maker.item(BANDAGE_KIT), bandage), (1, 1), POUCH + LEGS + CARRIER)
    return pack.worn(maker.stock)


def spread(names, count):
    """count names, each as often as the next."""
    return [names[k % len(names)] for k in range(count)]


def shares(share, count, rng):
    """count answers, of which the share is yes, in a mixed order."""
    yes = int(round(share * count))
    out = [True] * yes + [False] * (count - yes)
    rng.shuffle(out)
    return out


def given(gun, role):
    """An entry like those of GUNS for the weapon that a post is given by its role."""
    weapon, magazine, scope = (tuple(gun) + (None, None))[:3]
    return _gun(weapon, magazine, ROLE_SPARES[role] if magazine else 0, *([scope] if scope else []))


def men(maker, kit, tier):
    """The LISTS men of one tier: [(is he rich, his pockets)]."""
    row = TABLES[kit.table][tier]
    rng = random.Random('%s %s %d' % (kit.table, kit.role, tier))
    rich = int(round(kit.rich * LISTS))
    if kit.rich and not rich:
        rich = 1
    plain = LISTS - rich
    names, best = row['guns'], row['rich']
    if kit.role == 'rifle':
        names = [n for n in names if n in LONG_GUNS] or ['mini14']
        reach = {GUNS[n]['weapon'] for n in LONG_GUNS} | {GUNS[n]['weapon'] for n in RICH_LONG_GUNS}
        best = [n for n in best if GUNS[n]['weapon'] in reach] or ['mini14_acog']
    guns = spread(names, plain)
    sides, vests, helmets = (shares(row[what][1], plain, rng) for what in ('sidearm', 'vest', 'helmet'))
    out = []
    for k in range(plain):
        gun = given(kit.gun, kit.role) if kit.gun else GUNS[guns[k]]
        out.append((False, soldier(maker, tier, gun, GUNS[row['sidearm'][0]] if sides[k] else None,
                                   row['vest'][0] if vests[k] else None, row['helmet'][0] if helmets[k] else None,
                                   row['grenade'], who='%s, tier %d, %s' % (kit.table, tier + 1, gun['weapon']))))
    for name in spread(best, rich):
        gun = given(kit.gun, kit.role) if kit.gun else GUNS[name]
        out.append((True, soldier(maker, tier, gun, GUNS[row['rich_side']], row['rich_vest'], row['rich_helmet'],
                                  row['grenade'], row['goggles'],
                                  who='%s, tier %d, rich, %s' % (kit.table, tier + 1, gun['weapon']))))
    return out


def name_of(kit):
    parts = ['MkKit', kit.table]
    if kit.role:
        parts.append(kit.role)
    if kit.gun:
        parts.append('%04x' % (zlib.crc32(repr(tuple(kit.gun)).encode('utf-8')) & 0xffff))
    return '%s_r%02d.inv' % ('_'.join(parts), int(round(kit.rich * LISTS)))


def file(stock, kit):
    """(file name, bytes) of the inventory file for a kit.  Made once for each stock."""
    made = stock.__dict__.setdefault('loadout_files', {})
    name = name_of(kit)
    if name not in made:
        if kit.table not in TABLES:
            raise SystemExit('no loadout %r; there are %s' % (kit.table, ', '.join(sorted(TABLES))))
        maker = stock.__dict__.setdefault('loadout_maker', None) or Maker(stock)
        stock.loadout_maker = maker
        levels = []
        for tier, (first, last) in enumerate(LEVELS):
            lists = [(stock.body(worn), 0) for _, worn in men(maker, kit, tier)]
            levels += [lists] * (last - first + 1)
        made[name] = stock.build_levels(levels)
    return name, made[name]


def with_spares(stock, weapon, magazine=None, spares=3):
    """{pocket: items} of a man with this very gun and spare magazines for it in his trouser pockets: for a story that
    names the gun.  A gun that is loaded round by round gets boxes of shells."""
    block = next((b for b in stock.blocks.get(weapon, []) if not magazine or inv._magazine(b) == magazine), None)
    if block is None:
        raise SystemExit('the game never puts %r in %r' % (magazine, weapon))
    maker = stock.__dict__.setdefault('loadout_maker', None) or Maker(stock)
    stock.loadout_maker = maker
    magazine = magazine or inv._magazine(block)
    gun = _gun(weapon, magazine, spares, spare=SHELLS if weapon.startswith('Shotgun') else None)
    return soldier(maker, None, gun, who=weapon, bandage=0)


def rich_wanted(count):
    if count < RICH_SMALLEST:
        return 0
    return [rich for least, rich in SQUAD_RICH if count >= least][-1]


def assign(posts, table):
    """{key: Kit} for the squads of a map.  posts: [(key, men, team, role, gun)]: a key is a character file, which
    `men` men share; posts of one team (None: each its own) are one squad.  Whole posts are made rich, smallest first,
    until the squad has its one or two; where a post is too big for that, its men get the chance instead."""
    teams = collections.defaultdict(list)
    for post in posts:
        teams[post[2] if post[2] is not None else ('own', post[0])].append(post)
    out = {}
    for squad in teams.values():
        left = rich_wanted(sum(p[1] for p in squad))
        plain = [p for p in squad if p[3] not in GIVEN_ROLES]             # their guns are worth finding as it is
        for key, count, _, role, gun in sorted(plain, key=lambda p: (p[1], str(p[0]))):
            if left <= 0:
                share = 0.0
            else:
                share = min(1.0, left / count)
                left -= count
            out[key] = Kit(table, share, role, None)
        for key, count, _, role, gun in squad:
            if key not in out:
                out[key] = Kit(table, 0.0, role, gun)
    return out
