import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import azp
a = azp.Azp(sys.argv[1])
sys.stdout.write(a.read(next(e for e in a.entries if e[0].upper() == sys.argv[2])).decode('cp1251', 'replace'))
