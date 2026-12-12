"""Execute the notebook cell by cell, saving after each cell, so a crash names its cell.
python run_cells.py [notebook] -> <notebook>_executed.ipynb and a progress line per cell."""
import sys, time, nbformat
from nbclient import NotebookClient
src = sys.argv[1] if len(sys.argv) > 1 else "paircars_walkthrough.ipynb"
out = src.replace(".ipynb", "_executed.ipynb")
nb = nbformat.read(src, as_version=4)
nbformat.validator.normalize(nb)
client = NotebookClient(nb, timeout=None, kernel_name="paircars_nb", allow_errors=False)
with client.setup_kernel():
    for i, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        t0 = time.time()
        first = cell.source.splitlines()[0][:70] if cell.source else ""
        try:
            client.execute_cell(cell, i)
        except Exception as e:
            nbformat.write(nb, out)
            print(f"cell {i} FAILED after {time.time() - t0:.0f} s: {first}\n{type(e).__name__}: {str(e)[-3000:]}", flush=True)
            sys.exit(1)
        nbformat.write(nb, out)
        print(f"cell {i} ok ({time.time() - t0:.0f} s): {first}", flush=True)
print("NB_RUN_OK")
