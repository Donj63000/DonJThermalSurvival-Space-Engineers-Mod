"""Depuis tools/iss, régénérer les plans hors ligne avec Python et Poppler."""
import shutil
import subprocess
from pathlib import Path
import os

if __name__ == '__main__':
    os.chdir(Path(__file__).resolve().parent)
    from layout import OUT, export
    from checks import network
    network()
    export()
    # Les modules de mise en page dessinent et ferment le document dans l’ordre des planches.
    import finish
    import atlas
    from bundle import package
    for page, size, name in [(1,1680,'ISS-apercu'), (11,1440,'ISS-reseau')]:
        subprocess.run(['pdftoppm', '-f',str(page),'-l',str(page),'-singlefile',
                        '-scale-to',str(size),'-png',str(OUT/'ISS-plan-A3.pdf'),str(OUT/name)],check=True)
    shutil.copyfile('guide.md', OUT/'ISS-guide.md')
    package()
