"""Print the text outputs of an executed notebook (handy for checking results in a terminal)."""
import sys
import nbformat

nb = nbformat.read(sys.argv[1], as_version=4)
for i, cell in enumerate(nb.cells):
    if cell.cell_type != "code":
        continue
    for out in cell.get("outputs", []):
        text = out.get("text") or out.get("data", {}).get("text/plain")
        if text:
            print(f"--- cell {i}")
            print(text if isinstance(text, str) else "".join(text))
        if out.get("output_type") == "error":
            print(f"--- cell {i} ERROR", out.get("ename"), out.get("evalue"))
