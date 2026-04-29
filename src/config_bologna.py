import os

CITY = "Bologna, Italy"

# risoluzione H3 controllabile da env: H3_RES=8 python ...
H3_RES = int(os.getenv("H3_RES", "9"))

# tag del run (così non sovrascrivi altri output)
RUN_TAG = os.getenv("RUN_TAG", f"bologna_res{H3_RES}_c10")

OUT_DIR = "data_processed"

def out(name: str) -> str:
    """Return output path inside data_processed with RUN_TAG prefix."""
    return f"{OUT_DIR}/{RUN_TAG}_{name}"
