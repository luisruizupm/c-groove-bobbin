# Doble clic para abrir la interfaz gráfica del generador de carretes.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from carrete.gui import main
main(sys.argv[1] if len(sys.argv) > 1 else None)
