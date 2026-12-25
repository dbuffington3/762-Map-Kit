"""Protect the saves while testing: entering a sector autosaves over an existing Auto slot.

usage: saves.py backup  <game dir> <new backup dir>
       saves.py restore <game dir> <backup dir>      puts back every backed-up save that changed
Restore never deletes: saves made since the backup are listed and left alone.
"""
import filecmp, os, shutil, sys


def main(action, game, folder):
    saves = os.path.join(game, 'Saves')
    if action == 'backup':
        shutil.copytree(saves, folder)                   # refuses an existing folder
        print('backed up to', folder)
    elif action == 'restore':
        names = [n for n in os.listdir(folder) if os.path.isfile(os.path.join(folder, n))]
        for name in names:
            kept, live = os.path.join(folder, name), os.path.join(saves, name)
            if not os.path.exists(live) or not filecmp.cmp(kept, live, shallow=False):
                shutil.copy2(kept, live)
                print('restored', name)
        new = [n for n in os.listdir(saves) if n not in names and os.path.isfile(os.path.join(saves, n))]
        print('new since the backup, left alone:', ', '.join(new) or 'none')
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:4])
